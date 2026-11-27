// JitterSink.h —— 带"抖动缓冲"的蓝牙音频接收器
//
// 为什么需要它:
//   蓝牙数据到达的节奏不是完全均匀的 (无线重传、手机调度都会让数据偶尔晚到几十毫秒),
//   功放那边却是匀速消耗数据 (每秒 44100 个采样点)。
//   如果收到一点就播一点, 数据晚到的那一下没东西可播, 声音就会断一下。
//   办法: 中间放一个缓冲区 (环形缓冲区), 先攒够一小段再开始播, 晚到时靠存货顶着。
//
// 注意 (2026-11-11 的教训): 这个缓冲区并不是当天卡顿问题的解药。
//   当天 iPhone/Mac 播放卡顿的真正原因是 I2S 数据脚用了 GPIO22, 它紧挨模块天线,
//   高速翻转时干扰了蓝牙接收, 数据是"没到"而不是"晚到", 缓冲再大也不够播。
//   把数据脚换到 GPIO27 后问题消失。缓冲区保留下来, 是为了应付正常的小抖动。
//
// 库里已有 BluetoothA2DPSinkQueued 做这件事: 蓝牙任务把数据写进缓冲区 (生产者),
//   另一个任务 (I2S 任务) 从缓冲区取数据送给功放 (消费者)。
//   但它有个 bug: 缓冲区第一次被取空 (欠载) 之后, 不会重新"先攒再播",
//   而是来一点播一点, 缓冲区从此形同虚设。
//
// 这个类继承 BluetoothA2DPSinkQueued, 只重写"消费者任务"这一个函数, 把 bug 修掉:
//   欠载后回到"攒数据"状态, 等生产者说"攒够了"再继续播。
#pragma once
#include "BluetoothA2DPSinkQueued.h"

class JitterSink : public BluetoothA2DPSinkQueued {
 public:
  JitterSink(audio_tools::AudioStream& output) : BluetoothA2DPSinkQueued(output) {
    set_i2s_stack_size(4096);
  }

  // 统计: 一共发生过多少次欠载 (缓冲区被取空)。主循环里可以打印出来观察。
  uint32_t underruns() const { return m_underruns; }

  // 诊断用 (可保留): 取出并清零"入流"统计 (解码后的 PCM 数据)。
  // 44100Hz x 16bit x 2声道, 正常应为每秒 176400 字节。
  void take_stats(uint32_t& bytes, uint32_t& pkts, uint32_t& max_gap) {
    bytes = m_bytes_in; pkts = m_pkts_in; max_gap = m_max_gap_ms;
    m_bytes_in = 0; m_pkts_in = 0; m_max_gap_ms = 0;
  }

 protected:
  volatile uint32_t m_underruns = 0;
  // 诊断用 (可保留): 收到的字节数、包数、两包之间最大间隔、上一包时间
  volatile uint32_t m_bytes_in = 0, m_pkts_in = 0, m_max_gap_ms = 0, m_last_in_ms = 0;

  // 生产者入口 (蓝牙任务调用): 先记账, 再交给父类写进缓冲区
  size_t write_audio(const uint8_t* data, size_t size) override {
    uint32_t t = millis();
    if (m_last_in_ms != 0 && t - m_last_in_ms > m_max_gap_ms) m_max_gap_ms = t - m_last_in_ms;
    m_last_in_ms = t; m_bytes_in += size; m_pkts_in++;
    return BluetoothA2DPSinkQueued::write_audio(data, size);
  }

  // 消费者任务: 库在手机连接时创建这个任务, 断开时删除。
  void i2s_task_handler(void* arg) override {
    for (;;) {
      // ① 攒数据阶段: 睡在信号量上, 不消耗数据。
      //    生产者 (write_audio, 父类实现) 发现存量达到预存线时,
      //    会把状态改成 PROCESSING 并 give 信号量, 把我们叫醒。
      if (ringbuffer_mode == RINGBUFFER_MODE_PREFETCHING) {
        xSemaphoreTake(s_i2s_write_semaphore, portMAX_DELAY);
      }

      // ② 从缓冲区取一块数据, 最多等 i2s_ticks 毫秒。
      size_t item_size = 0;
      uint8_t* data = (uint8_t*)xRingbufferReceiveUpTo(
          s_ringbuf_i2s, &item_size, pdMS_TO_TICKS(i2s_ticks), i2s_write_size_upto);

      // ③ 没取到 = 欠载。原版在这里只改了状态, 却继续来一点播一点;
      //    我们改完状态后回到 ①, 真正停下来等缓冲区重新攒够。
      if (item_size == 0) {
        if (ringbuffer_mode != RINGBUFFER_MODE_PREFETCHING) {
          m_underruns++;
          xSemaphoreTake(s_i2s_write_semaphore, 0);  // 清掉可能残留的旧信号, 防止 ① 被误唤醒
          ringbuffer_mode = RINGBUFFER_MODE_PREFETCHING;
        }
        continue;
      }

      // ④ 送给功放。这里会阻塞到功放那边腾出空位, 所以播放速度由功放的时钟决定。
      if (is_i2s_active && is_output) {
        i2s_write_data(data, item_size);
      } else {
        vTaskDelay(pdMS_TO_TICKS(5));  // 输出没开: 慢慢丢弃, 别空转占满 CPU
      }
      vRingbufferReturnItem(s_ringbuf_i2s, (void*)data);
    }
  }
};
