# 浴室蓝牙音响 固件 v1

## 功能
- 蓝牙名 `BathSpeaker`，手机直接配对，A2DP 播放音乐
- 音量用手机音量键控制（AVRCP 绝对音量），关机后记住上次音量
- 蓝色灯：配对中快闪；已连接常亮；已连接但电量低时慢闪；关机不亮
- 播放停止 3 秒后自动关闭功放，省电
- 电池低于 3.45V 提醒（慢闪），低于 3.3V 闪 3 下后关机，充电后按电源键重开

## 第一次编译和烧录（不需要会写 ESP32）
1. 安装 [VS Code](https://code.visualstudio.com/)，在扩展里搜索并安装 **PlatformIO IDE**。
2. VS Code 里选「文件 → 打开文件夹」，打开这个 `firmware` 文件夹。PlatformIO 会自动下载编译工具和两个库（第一次要几分钟）。
3. 用 USB 线连上 ESP32 开发板，点底部状态栏的 **→（Upload）**。
4. 点底部的 **插头图标（Serial Monitor）** 能看到日志，比如 `蓝牙已启动: BathSpeaker`。

如果编译报错，把报错文字整段发给我。

## PCB 做好之前：用开发板在桌面上试
需要：ESP32 开发板（经典 ESP32，例如 ESP32-DevKitC / NodeMCU-32S，**不要买 S3/C3**）、MAX98357A 模块、一个 4Ω 或 8Ω 小喇叭。

| MAX98357A 模块 | ESP32 开发板 |
|---|---|
| VIN | 5V（或 VIN） |
| GND | GND |
| BCLK | GPIO26 |
| LRC | GPIO25 |
| DIN | **GPIO27**（不要用 22：紧挨天线，会干扰蓝牙） |
| SD | 先悬空（模块自带上拉，默认左右声道混合输出；直接接 GPIO 会变成只有左声道） |
| GAIN | 悬空 |

- LED：**GPIO4** → 1kΩ → LED 正极，LED 负极 → GND（不接也能用）
- **GPIO39 接 GND**（开发板上没有充电检测电路，悬空会乱跳）
- **GPIO35 也接 GND**（悬空时会读到杂散电压，2026-11-11 实测读成 1216mV，被当成电池没电而关机；接地后读 0，程序识别成"没装电池"）
- 烧录前先拔掉杜邦线；这块板子必须用 `upload_flags = --no-stub`
- 5V 脚旁边的 CMD/SD2/SD3（另一侧 CLK/SD0/SD1）连着 flash，千万别插线

## 以后要加的（v2）
- Wi-Fi OTA：外壳密封后不用拆螺丝就能更新固件
- BLE 控制：网页/App 调音量上限、EQ、灯光开关

## 面包板实测记录（2026-11-11，已通过）
- iPhone、MacBook、Windows、小米平板播放和调音量均正常；指示灯（GPIO4）和功放自动关断（GPIO21→SD）尚未接线验证。
- **I2S 数据脚必须用 GPIO27，不能用 GPIO22**：22 紧挨模块天线，传音乐时高速翻转会干扰蓝牙接收，iPhone/Mac 上表现为每秒丢约 20% 数据、声音哒哒卡顿；音量为 0 或暂停时正常。
- `src/JitterSink.h`：带缓冲的接收器，修掉了库里 `BluetoothA2DPSinkQueued` 欠载后不重新预存的 bug；带入流统计（正常每秒约 176400 字节）。日志平时安静，只有发生欠载才打印一行。
- 每次重新烧录后配对信息和保存的音量会丢，iPhone 上要先"忽略此设备"再重新配对；普通重启不会丢。
- 打开串口监视器会让板子重启一次，属正常。烧录必须 `--no-stub`。
- GPIO35、GPIO39 接 GND（悬空会读到杂散电压）。5V 脚旁边的 CMD/SD2/SD3、另一侧 CLK/SD0/SD1 连着 flash，不要插线。
- 已知无害报错：开机 `[E] esp32-hal-adc: Pin is not configured as analog channel`，第 5 课重构时修。
- 备份 `src/*.bak-1111*`、`platformio.ini.bak-1111`，日志 `firmware/logs/`。
