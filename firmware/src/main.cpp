// 浴室蓝牙音响 固件 v1
// 功能: 蓝牙音频接收(A2DP) -> I2S -> MAX98357A; 手机音量键控制音量(AVRCP);
//       状态灯; 功放按需开关; 电池电压监测与低电保护; 记住上次音量。
#include <Arduino.h>
#include <Preferences.h>
#include "esp_sleep.h"
#include "AudioTools.h"
#include "BluetoothA2DPSink.h"
#include "JitterSink.h"

// ---------------- 引脚 (与硬件方案一致) ----------------
constexpr int PIN_I2S_BCLK = 26;   // I2S 时钟
constexpr int PIN_I2S_LRC  = 25;   // I2S 左右声道选择 (LRC=WS)
constexpr int PIN_I2S_DIN  = 27;   // I2S 数据输入. 原为 22; GPIO22/23 紧挨模块天线, 高速翻转会干扰蓝牙接收 (2026-11-11 实测), 高速信号不要走这两个脚
constexpr int PIN_AMP_EN   = 21;   // 经 470k 接 MAX98357A SD_MODE: 高=工作(单声道混音), 低=关断
constexpr int PIN_LED      = 4;    // 蓝色状态灯, 高电平亮. 原为 27, 让给 I2S 数据
constexpr int PIN_VBAT     = 35;   // 电池电压 1/2 分压
constexpr int PIN_VBUS     = 39;   // 充电器插入检测 (VBUS 分压)

// ---------------- 参数 ----------------
const char*    BT_NAME            = "BathSpeaker";
constexpr int  DEFAULT_VOLUME     = 70;     // 0..127, 首次开机音量
constexpr uint32_t AMP_OFF_DELAY_MS = 3000; // 停止播放多久后关功放
constexpr int  VBAT_LOW_MV        = 3450;   // 低电提醒
constexpr int  VBAT_CUTOFF_MV     = 3300;   // 低电关机
constexpr uint32_t VBAT_PERIOD_MS = 5000;   

I2SStream i2s;
JitterSink a2dp(i2s);
Preferences prefs;

volatile bool g_connected = false;
volatile bool g_playing   = false;
volatile int  g_volume    = DEFAULT_VOLUME;
volatile bool g_volDirty  = false;
uint32_t g_stopAt = 0;
bool g_lowBat = false;
bool g_ampOn  = false;

void setAmp(bool on) { g_ampOn = on; digitalWrite(PIN_AMP_EN, on ? HIGH : LOW); }

// ---------------- 回调 (在蓝牙任务里执行, 只改标志) ----------------
void onConnection(esp_a2d_connection_state_t state, void*) {
  g_connected = (state == ESP_A2D_CONNECTION_STATE_CONNECTED);
}
void onAudioState(esp_a2d_audio_state_t state, void*) {
  g_playing = (state == ESP_A2D_AUDIO_STATE_STARTED);
}
void onVolume(int v) {
  g_volume = v;
  g_volDirty = true;
}

// ---------------- 电池 ----------------
int readVbatMv() {
  uint32_t sum = 0;
  for (int i = 0; i < 16; i++) sum += analogReadMilliVolts(PIN_VBAT);
  return (sum / 16) * 2;   // 100k/100k 分压
}
bool charging() { return digitalRead(PIN_VBUS) == HIGH; }

void shutdownLowBattery() {
  Serial.println("电量过低, 关机. 充电后重新按电源键开机");
  setAmp(false);
  for (int i = 0; i < 3; i++) { digitalWrite(PIN_LED, HIGH); delay(150); digitalWrite(PIN_LED, LOW); delay(150); }
  a2dp.end(true);
  esp_deep_sleep_start();   // 不设唤醒源, 只能断电重开
}

// ---------------- 指示灯 ----------------
// 未连接(配对中): 快闪 100ms/100ms; 已连接: 常亮; 已连接且低电: 慢闪 1s/1s
void updateLed(uint32_t now) {
  bool on;
  if (!g_connected)      on = (now / 100) % 2 == 0;
  else if (g_lowBat)     on = (now / 1000) % 2 == 0;
  else                   on = true;
  digitalWrite(PIN_LED, on ? HIGH : LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_AMP_EN, OUTPUT); digitalWrite(PIN_AMP_EN, LOW);
  pinMode(PIN_LED, OUTPUT);    digitalWrite(PIN_LED, LOW);
  pinMode(PIN_VBUS, INPUT);
  analogSetPinAttenuation(PIN_VBAT, ADC_11db);

  int mv = readVbatMv();
  Serial.printf("启动, 电池 %d mV\n", mv);
  if (mv > 1000 && mv < VBAT_CUTOFF_MV && !charging()) shutdownLowBattery();

  prefs.begin("spk", false);
  g_volume = prefs.getInt("vol", DEFAULT_VOLUME);

  auto cfg = i2s.defaultConfig(TX_MODE);
  cfg.pin_bck  = PIN_I2S_BCLK;
  cfg.pin_ws   = PIN_I2S_LRC;
  cfg.pin_data = PIN_I2S_DIN;
  cfg.sample_rate = 44100;
  cfg.bits_per_sample = 16;
  cfg.channels = 2;
  i2s.begin(cfg);

  a2dp.set_on_connection_state_changed(onConnection);
  a2dp.set_on_audio_state_changed(onAudioState);
  a2dp.set_on_volumechange(onVolume);
  a2dp.set_auto_reconnect(true);
  a2dp.set_i2s_ringbuffer_size(48 * 1024);        // 约 0.27 秒的存量
  a2dp.set_i2s_ringbuffer_prefetch_percent(60);   // 攒到 60% (约 0.16 秒) 再开始播
  a2dp.start(BT_NAME);
  a2dp.set_volume(g_volume);
  Serial.printf("蓝牙已启动: %s, 音量 %d\n", BT_NAME, (int)g_volume);
}

void loop() {
  uint32_t now = millis();

  // 功放: 播放时打开, 停止后延时关闭省电
  if (g_playing) {
    if (!g_ampOn) setAmp(true);
    g_stopAt = 0;
  } else if (g_ampOn) {
    if (g_stopAt == 0) g_stopAt = now;
    if (now - g_stopAt > AMP_OFF_DELAY_MS) setAmp(false);
  }

  // 音量变化: 延时写入 NVS, 避免频繁擦写
  static uint32_t volChangedAt = 0;
  if (g_volDirty) { g_volDirty = false; volChangedAt = now; }
  if (volChangedAt && now - volChangedAt > 2000) {
    prefs.putInt("vol", g_volume);
    volChangedAt = 0;
  }

  // 电池
  static uint32_t lastBat = 0;
  if (now - lastBat > VBAT_PERIOD_MS) {
    lastBat = now;
    int mv = readVbatMv();
    bool chg = charging();
    g_lowBat = !chg && mv < VBAT_LOW_MV;
    if (!chg && mv > 1000 && mv < VBAT_CUTOFF_MV) shutdownLowBattery();
  }

  // 诊断: 每秒取一次入流统计; 只有欠载次数变了才打印, 正常播放时日志保持安静
  static uint32_t lastStatAt = 0, lastUr = 0;
  if (now - lastStatAt >= 1000) {
    lastStatAt = now;
    uint32_t bytes, pkts, gap;
    a2dp.take_stats(bytes, pkts, gap);
    uint32_t ur = a2dp.underruns();
    if (ur != lastUr) {
      lastUr = ur;
      Serial.printf("[%lu] 欠载累计 %lu, 入流 %lu 字节/秒, 最大间隔 %lu ms, 内存 %lu\n", (unsigned long)now, (unsigned long)ur, (unsigned long)bytes, (unsigned long)gap, (unsigned long)ESP.getFreeHeap());
    }
  }

  updateLed(now);
  delay(20);
}
