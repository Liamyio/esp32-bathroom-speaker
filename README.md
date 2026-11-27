# ESP32 浴室防水蓝牙音箱 · BathSpeaker

一台为浴室环境设计的防溅水壁挂蓝牙音箱：锂电池供电、磁吸充电、整机只有一个电源按键。
从需求、选型、原理图、PCB、手工焊接、固件到外壳密封，完整走了一遍产品级小硬件的开发流程，17 天做出可用样机，总成本控制在 300 元以内。

A splash-proof, battery-powered Bluetooth speaker for the bathroom — ESP32 A2DP sink → I2S → MAX98357A Class-D amp → IP67 speaker, in a sealed 3D-printed enclosure. Designed, hand-soldered, debugged and assembled end to end.

## 系统架构

```
手机 ──A2DP (SBC)──▶ ESP32-WROOM-32E ──I2S──▶ MAX98357A ──▶ 4Ω 3W IP67 喇叭
                       │
电源： USB-C / 磁吸 5V ─┬─ TP4056 充电 ─▶ 103450 2000mAh 锂电池
                       └─ B5819W 肖特基 ┐
              电池 ──── AO3401 P-MOS ┴─▶ VSYS ─▶ 电源开关 ─▶ ME6211 LDO ─▶ 3V3
```

- 功放使能脚经 470kΩ 接 SD_MODE（约 0.58V = 左右声道混音单声道），ESP32 复位期间功放默认关断，上电无爆音
- 充电电路位于电源开关之前：关机也能充电，也可边充边放
- 电池电压经 100k/100k 分压采样；固件 3.45V 低电提醒、3.3V 深度睡眠保护

## 关键参数

| 项 | 值 |
|---|---|
| 主控 | ESP32-WROOM-32E（经典蓝牙 A2DP） |
| 功放 | MAX98357A（I2S 输入 D 类） |
| 喇叭 | 4Ω 3W IP67 |
| 电池 | 103450 2000mAh，TP4056 约 500mA 充电 |
| PCB | 62×26mm，2 层，安装孔距 48×20 |
| 外壳 | Ø80×120mm 半圆柱，尼龙 3D 打印，2×2mm 硅胶条密封（约 IPX4） |
| 蓝牙名 | `BathSpeaker` |

## 固件（`firmware/`）

Arduino-ESP32 + PlatformIO（平台与库版本均已在 `platformio.ini` 中固定，保证可复现构建）。

- A2DP 音频接收 → I2S 输出（44.1kHz / 16bit），AVRCP 绝对音量，音量掉电记忆（NVS，2 秒防抖后写入）
- 蓝牙回调只置 `volatile` 标志，主循环 20ms 轮询处理耗时操作，蓝牙任务永不阻塞
- 播放停止 3 秒后自动关断功放；电量每 5 秒采样 16 次取平均
- **JitterSink**：修复 ESP32-A2DP 库环形缓冲区的一个缺陷——欠载后不再重新进入预存状态，抖动缓冲退化为"来多少播多少"。做法是继承其队列版 Sink、只重写消费者任务：欠载时回到预存状态，用信号量等生产者重新填到 60% 再播。库源码零改动，升级不受影响
- 烧录注意：esptool 5.x 必须加 `--no-stub`（已写入 `platformio.ini`）；重新烧录后手机需"忽略此设备"再配对

## 两个排错案例（详见项目总结）

1. **I2S 数据线干扰蓝牙天线**：iPhone/MacBook 播放断续、音量调节延迟十几秒，Windows/平板正常。自制入流统计把现象量化（入流只有正常的约 80%、每秒约 3 次 285ms 中断、每秒约 2.8 次欠载），再用五轮单变量对照实验逐一证伪五个猜想，最终定位为 DIN 原用的 GPIO22 紧挨 WROOM 天线、高速翻转的真实音频数据干扰了蓝牙接收；换到 GPIO27 后 103 秒满额入流、零欠载。结论沉淀为 PCB 规则：GPIO22/23 禁用高速信号、天线双层净空、I2S 线在 ESP32 侧预留 33Ω 串联阻尼。
2. **首板 ESP32 无响应**：逐级排查到 EN 对地只有 0.78Ω——焊锡钻到模组底部把 EN 拉死在复位状态；立板热风配合烙铁拖出锡后修复。

完整复盘（现象、实验、数据、结论）见 [`docs/project-retrospective.md`](docs/project-retrospective.md)。

## 硬件（`hardware/`）

- `kicad/`：KiCad 7 工程（原理图 + PCB v1.1）
- `gerber/`：v1.1 生产文件；`jlc/`：嘉立创 BOM 与坐标文件
- `scripts/`：**原理图与 PCB 都由 Python 脚本从单一网表源（`netlist.py`）生成**——一处修改，原理图、布局、布线（Freerouting）、DRC、BOM、坐标、装配图、采购清单全部一致再生
- `docs/`：下单前核对清单、v1 验证与 v2 清单、设计审查记要、全手焊采购清单、焊接顺序与上电测试、整板测试与装壳收尾

打样选择：SMT 贴片报价 266–500 元超预算，最终 5 片空板（约 20 元）+ 元件零买（约 154 元）+ 无钢网全手工焊接（QFN 功放热风、0402 锡膏热风、模组烙铁）。

## 外壳（`enclosure/`）

OpenSCAD 参数化模型（`speaker.scad`）：全部尺寸变量化，按实物测量迭代。前腔与主腔完全隔离，前腔底面约 20° 外倾 + 排水孔，泡水也能排干；密封槽按硅胶条约 20% 压缩率设计；配合一律留间隙、不用过盈（热熔铜螺母除外）。STL 可由 OpenSCAD 直接导出（前壳、后板两个导出配置在源文件内）。

## 文档（`docs/`）

| 文件 | 内容 |
|---|---|
| `project-retrospective.md` | 项目总结：架构、时间线、全部排错案例、方法论 |
| `project-overview.md` | 项目总览与状态记录 |
| `decision-log.md` | 逐日决定记录：每个决定和依据 |
| `firmware-design.md` | 固件设计思路 |

## 状态

v1.0 已完成（2026-11）：整机功能正常，iPhone / MacBook / Windows / 小米平板均实测可播。v2 改进清单（测试点、电池直焊、固件事件队列重构、Wi-Fi OTA 等）见项目总结第 11 节。
