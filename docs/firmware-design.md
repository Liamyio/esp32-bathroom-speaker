# 固件设计思路（对照 STM32 讲）

2026-11-07

对应代码：`firmware/src/main.cpp`（约 150 行）。建议边看这份文档边对着代码读。

## 1. 先回答：ESP32 真的没有 while(1) 吗？

**有，只是它被包在一个 FreeRTOS 任务里。**

你说的“深度绑定 FreeRTOS”是对的。STM32 可以裸机跑，也可以在 CubeMX 里勾上 FreeRTOS；ESP32 的官方框架 ESP-IDF 上电后**一定**先把 FreeRTOS 跑起来，因为 Wi-Fi 和蓝牙协议栈本身就是一组 FreeRTOS 任务，离了调度器就没法工作。

启动顺序大致是：

1. ROM 引导 → 二级 bootloader → 初始化 FreeRTOS（双核 SMP）。
2. ESP-IDF 创建一个叫 `main` 的任务，在里面调用 `app_main()`。你可以把 `app_main()` 当成 STM32 的 `main()`，只不过调度器已经在跑了。
3. **Arduino 框架**在 `app_main()` 里又创建了一个 `loopTask`（优先级 1，跑在核 1，栈 8KB），它的内容就是：

```
setup();
for (;;) {
    loop();
}
```

所以 Arduino 的 `loop()` 就是你熟悉的 `while(1)` 循环体，只不过它是一个普通优先级的任务，会被蓝牙等更高优先级的任务抢占。

一个重要区别：`delay(20)` 底层是 `vTaskDelay()`，会**让出 CPU** 给其它任务；而 STM32 的 `HAL_Delay()` 是死等。反过来，如果你在 `loop()` 里写了一个不带 delay 的死循环，低优先级的空闲任务就跑不到，看门狗会复位。

你用过的 ESP32-S3 也是同一套 ESP-IDF + FreeRTOS，这里学到的东西在 S3 上一样适用。两者在这个项目里唯一的关键区别就是：S3 没有经典蓝牙。

## 2. STM32 概念对照表

| 你在 STM32 里熟悉的 | 这个固件里对应的 |
|---|---|
| `main()` + `while(1)` | `setup()` + `loop()`，跑在 `loopTask` 任务里 |
| 中断服务函数 / HAL 回调（如 `HAL_UART_RxCpltCallback`） | 蓝牙库的回调：`onConnection`、`onAudioState`、`onVolume` |
| 中断优先级 | 任务优先级（蓝牙任务比 loopTask 高得多） |
| `HAL_GetTick()` | `millis()` |
| `HAL_Delay()`（死等） | `delay()` = `vTaskDelay()`（让出 CPU） |
| `HAL_GPIO_WritePin()` | `digitalWrite()` |
| ADC + 自己算电压 | `analogReadMilliVolts()`，内部用芯片出厂校准值直接给出 mV |
| SAI / I2S + DMA 双缓冲 | `I2SStream`，底层一样是 I2S + DMA |
| 引脚复用要查表（AF 号） | GPIO 矩阵，I2S 几乎可以映射到任意引脚 |
| 模拟 EEPROM / 写 Flash | NVS（`Preferences` 库），带磨损均衡的键值存储 |
| Standby 模式 | 深度睡眠 `esp_deep_sleep_start()` |

### 补充：CubeMX 里的 CMSIS-RTOS v2 和 ESP-IDF 的原生 FreeRTOS

只学过、没用过完全不影响。这个固件本身**没有自己创建任何任务**，只用到了“有个任务在跑 loop、delay 会让出 CPU、回调在别的任务里”这几个概念。第 6 节的第 4 题才会真正让你写任务，正好拿来练手。

CubeMX 生成的 `osThreadNew()` 这一套是 **CMSIS-RTOS v2**，它是 ARM 定义的一层通用封装，底下跑的就是 FreeRTOS。ESP-IDF 没有这层封装，直接用 FreeRTOS 原生接口，所以只是换个名字，概念完全一样：

| CMSIS-RTOS v2（CubeMX） | ESP-IDF 原生 FreeRTOS | 说明 |
|---|---|---|
| `osThreadNew(func, arg, &attr)` | `xTaskCreatePinnedToCore(func, "name", stack, arg, prio, &handle, core)` | ESP32 双核，多了一个“跑在哪个核”的参数；**栈大小单位是字节**，而原版 FreeRTOS 是字（4 字节） |
| `osDelay(ms)` | `vTaskDelay(pdMS_TO_TICKS(ms))` | Arduino 的 `delay()` 就是它 |
| `osKernelGetTickCount()` | `xTaskGetTickCount()` / `millis()` | |
| `osMessageQueueNew` / `Put` / `Get` | `xQueueCreate` / `xQueueSend` / `xQueueReceive` | 任务间传数据 |
| `osMutexNew` / `Acquire` / `Release` | `xSemaphoreCreateMutex` / `xSemaphoreTake` / `xSemaphoreGive` | |
| `osEventFlagsSet` / `Wait` | `xEventGroupSetBits` / `xEventGroupWaitBits` | 蓝牙库内部大量用这个 |
| `osPriorityNormal` 等枚举 | 数字优先级 0–24，数字越大越高 | loopTask 是 1，蓝牙任务在 19–23 左右 |
| `osKernelStart()` | 不用调，启动时已经跑起来了 | |

一个小坑：任务函数末尾不能直接 `return`，要么写成死循环，要么在结尾调 `vTaskDelete(NULL)`，这和 CMSIS 的 `osThreadExit()` 是一回事。

## 3. 两个“世界”：蓝牙任务和 loop 任务

这是整个程序最重要的一点。运行时大致有这些任务：

- **蓝牙控制器和协议栈（Bluedroid）**：主要在核 0，优先级高。负责配对、收音频包、把 SBC 压缩音频解码成 PCM。
- **音频数据通路**：解码好的 PCM（44.1kHz、16 位、立体声）由库在蓝牙任务里直接写进 `I2SStream`，再由 DMA 推给 MAX98357A。**这条路径完全不经过 loop()**，所以 loop 里做什么都不会让音乐卡顿（只要不长时间关中断）。
- **loopTask**：核 1，优先级 1。只管“慢事”：指示灯、功放开关、电池检测、保存音量。

信号链总览：

```
手机 ─(蓝牙 A2DP, SBC)→ Bluedroid 解码 → PCM → I2SStream → DMA
   → MAX98357A（SD_MODE 设为左右混合）→ 喇叭
手机音量键 ─(AVRCP 绝对音量)→ 库内部对 PCM 数字缩放 + onVolume 回调
```

### 回调里为什么只改一个标志？

看代码里的三个回调，都只有一两行：

```
void onConnection(esp_a2d_connection_state_t state, void*) {
  g_connected = (state == ESP_A2D_CONNECTION_STATE_CONNECTED);
}
```

这和你在 STM32 里写中断的习惯完全一样：**中断里只置标志，主循环里处理**。原因也一样：回调跑在蓝牙任务里，在里面做耗时的事（写 Flash、打很多日志、delay）会拖慢协议栈，轻则音频断续，重则断连。

这些标志变量都加了 `volatile`，因为它们被两个任务（甚至两个核）访问，不加的话编译器可能把它们缓存在寄存器里。`bool` 和对齐的 `int` 在 ESP32 上读写是原子的，所以这样用安全。如果以后要传更复杂的数据（比如一个结构体），就该用 FreeRTOS 的队列（`xQueueSend`）或互斥锁，和 STM32 + FreeRTOS 的写法一样。

## 4. 顺着 main.cpp 走一遍

### ① 引脚和参数（文件开头）

所有引脚和阈值都写成 `constexpr` 常量，和硬件方案里的 GPIO 表一一对应。以后 PCB 改引脚，只改这里。

### ② 全局对象

```
I2SStream i2s;
BluetoothA2DPSink a2dp(i2s);
Preferences prefs;
```

`a2dp` 把 `i2s` 当成输出，意思是“解码出来的声音往这里写”。想把输出换成别的（比如先过一个均衡器再进 I2S），只需换这个对象。

### ③ setup()：上电初始化，只跑一次

1. GPIO 初始化：功放使能和 LED 先拉低，避免上电爆音和乱闪。
2. **开机电量检查**：电池已经低于 3.3V 且没在充电，就直接关机。`mv > 1000` 是为了在开发板上（没接电池，引脚读到 0）不误触发。
3. 从 NVS 读出上次的音量。
4. 配置 I2S：引脚 26/25/22，44.1kHz，16 位，双声道。
5. 注册三个回调，打开自动重连，`a2dp.start("BathSpeaker")` 启动蓝牙协议栈。**从这一行开始，蓝牙任务就在后台跑起来了。**

### ④ loop()：每 20ms 跑一遍的轮询状态机

里面四件事，都用 `millis()` 做**非阻塞计时**（和你在 STM32 里用 `HAL_GetTick()` 做软件定时器是一个套路）：

1. **功放开关**：正在播放就打开；停止后先记下时间，过 3 秒还没恢复再关。延时是为了切歌时不反复开关产生哔哔声。
2. **保存音量**：音量变化后等 2 秒不再变了才写入 NVS。这是“去抖”：按住音量键时会连续来很多次回调，每次都写 Flash 会磨损。
3. **电池检测**：每 5 秒采样 16 次取平均，乘 2（分压比）。低于 3.45V 标记低电，低于 3.3V 关机。
4. **指示灯**：不用定时器中断，而是根据当前时间“算”出灯该亮还是灭：`(now / 100) % 2 == 0` 就是 100ms 亮、100ms 灭的快闪。好处是不用维护任何状态变量。

最后 `delay(20)` 让出 CPU。

### ⑤ 低电关机

`shutdownLowBattery()` 关功放、闪 3 下灯、停掉蓝牙，然后进入深度睡眠，而且**不设唤醒源**。效果就是软件关机，电流降到十几微安，只有关掉电源按钮再打开（重新上电）才会重启。类似 STM32 的 Standby 但不开 WKUP 引脚。

## 5. 为什么这样设计

- **蓝牙和音频全交给库**：这部分最复杂，也最容易出错，用成熟的 ESP32-A2DP 库。我们自己只写“产品逻辑”。
- **只用一个 loop 轮询，没有自己开任务**：四件小事都不耗时、对实时性要求低，放在一个循环里最简单，也不用考虑任务间同步。等功能多了（比如加 BLE 控制、OTA），再拆成多个任务。
- **CPU 降到 160MHz**（在 `platformio.ini` 里）：蓝牙音频解码用不满 240MHz，降频省电。
- **分区选 `min_spiffs.csv`**：留了两个 1.9MB 的应用分区，以后做 OTA 时不用改分区表。

## 6. 练习：你自己动手改

开发板到了以后，按从易到难的顺序做。每一题写完把代码或报错发我，我帮你看。

1. **串口打印电池电压**：在电池检测那一段加一行 `Serial.printf`，在串口监视器里看。熟悉编译、烧录、看日志的流程。
2. **改指示灯**：把低电时的慢闪改成“亮两下、灭一秒”的双闪。提示：还是用 `now` 取余数来算。
3. **未连接自动关机**：开机后 10 分钟一直没人连，就进入深度睡眠。提示：记下“最后一次连接的时间”，在 loop 里比较。
4. **用 FreeRTOS 写一个任务**：把指示灯逻辑搬到一个独立的任务里，用 `xTaskCreatePinnedToCore()` 创建，用 `vTaskDelay()` 控制节奏。这一题是专门让你体会 ESP32 的任务模型的，和 STM32 + FreeRTOS 的 `osThreadNew()` 很像。

## 7. 任务到底是什么？从“从上往下”走到“多条从上往下”

### 一句话理解

**一个任务 = 一段普通的、从上往下跑的代码 + 它自己的一块栈。** 你熟悉的“从上往下、最后进 while(1)”的思路完全没错，只是 ESP32 上同时有**好几条**这样的流，由调度器在它们之间切换。每条流自己看自己，还是从上往下跑，只是会被“无形地暂停”一下。

### 先从你熟悉的 STM32 裸机说起

其实裸机里你已经有两条“流”了：

1. **主循环**：main 从上往下，最后卡在 while(1)。
2. **中断**：硬件事件来了，CPU 自动把当前寄存器压栈、跳去执行 ISR、再弹栈回到主循环刚才那一行。

问题是：中断只能“插进来、做完、回去”，不能在中间停下来等一个东西；主循环想“等 20ms”，只能 HAL_Delay 死等，整个 CPU 都被占着。

**RTOS 做的事情就是把“中断压栈——恢复”这个机制推广一下**：中断返回时，不一定回到被打断的那条流，而是可以回到**另一条**流上次停下的地方。

### 切换是怎么发生的

- 每个任务有一个**任务控制块（TCB）**，记着它的栈指针、优先级、状态；还有一块**独立的栈**（loopTask 是 8KB）。
- 一个硬件定时器每 1ms 产生一次 **tick 中断**（就是 STM32 上 FreeRTOS 用的 SysTick）。在这个中断里，调度器看一眼：现在“就绪”的任务里谁优先级最高？
- 如果要换人：把当前任务的寄存器压到**它自己的栈**上，把栈指针存进它的 TCB；再从下一个任务的 TCB 取出它的栈指针、弹出寄存器。中断一返回，CPU 就接着跑另一个任务上次停下的那一行了。
- 除了 tick，**事件**也会触发切换：比如蓝牙硬件收到一个包，中断里唤醒蓝牙任务，它优先级高，立刻就抢到 CPU。

每个任务始终处在四种状态之一：

| 状态 | 意思 | 例子 |
|---|---|---|
| 运行 Running | 正在占用某个核 | loopTask 正在算指示灯 |
| 就绪 Ready | 想跑，在排队 | 被蓝牙任务抢占时的 loopTask |
| 阻塞 Blocked | 在等时间或等事件，**不占 CPU** | loopTask 执行 `delay(20)` 之后；蓝牙任务等下一个音频包 |
| 挂起 Suspended | 被人为暂停 | 本固件没用到 |

所有任务都阻塞时，调度器跑一个优先级最低的**空闲任务（IDLE）**，它负责喂看门狗，也可以让芯片进入省电状态。这就是“死循环不带 delay 会触发看门狗”的原因：IDLE 永远轮不到。

### 把我们的固件从上电开始过一遍

**第一段：和 STM32 一样的“从上往下”。** 上电后 ROM → bootloader → `start_cpu0()`，初始化时钟、内存、外设。这部分就是一条普通的顺序代码，相当于 STM32 的 `SystemInit()` 到 `main()` 里 while 之前的部分。最后它创建第一个任务 `main`，然后启动调度器。**启动调度器这个函数永远不返回**，和你在 CubeMX 里见过的 `osKernelStart()` 一样。

**第二段：变成多条流。**

```
[main 任务]   app_main() → 创建 loopTask → app_main 返回，main 任务自己删除

[loopTask]    setup() {
                  ... GPIO、ADC、NVS、I2S 初始化 ...
                  a2dp.start()  ← 这一行里又创建了好几个蓝牙任务
              }
              for (;;) {          ← 这就是你要找的 while(1)，字面意思上存在
                  loop();         ← 算一下灯、功放、电池，几十微秒
                                     然后 delay(20) → 阻塞 20ms
              }

[蓝牙任务们]   大部分时间阻塞，等硬件通知；
              收到音频包 → 解码 → 写 I2S → 又去等；
              连接状态变了 → 调用我们的 onConnection() → 又去等

[IDLE 任务]    谁都不跑的时候跑它
```

loopTask 的源码（Arduino 框架里）本质上就是这样一个普通函数：

```
void loopTask(void *pvParameters) {
    setup();
    for (;;) {
        loop();
    }
}
```

然后在启动时用 `xTaskCreatePinnedToCore(loopTask, "loopTask", 8192, NULL, 1, &handle, 1)` 把它变成一个任务：给它分配 8KB 栈、优先级 1、放在核 1 上。**任何一个普通函数，只要传给 xTaskCreate，就变成了一个可以和别人轮流跑的独立流。** 这就是“任务”的全部秘密。

### 换一个角度去想

不要问“程序现在跑到哪一行了”，而是问“**每个任务**各自跑到哪一行了”。读代码时先分清楚一个函数**跑在哪个任务里**：

- `setup()`、`loop()`、`updateLed()`、`readVbatMv()`：loopTask。
- `onConnection()`、`onAudioState()`、`onVolume()`：蓝牙任务（它们虽然写在我们的文件里，却是被别人调用的）。
- 两边共享的 `g_connected` 这些变量，就是两条流之间传话的地方。

### 小实验：亲眼看到“两个世界”

开发板到了以后，在 `loop()` 里和 `onConnection()` 里各加一行：

```
Serial.printf("我在任务 %s，核 %d\n", pcTaskGetName(NULL), xPortGetCoreID());
```

烧录后用手机连一下蓝牙，你会看到 loop 里打的是 `loopTask` 和核 1，而回调里打的是另一个蓝牙任务的名字和核 0。（loop 里那句会每 20ms 刷一次，看完记得删掉。）这是理解任务最直观的一步。

## 8. GPIO 矩阵：外设信号是怎么“接”到引脚上的

### STM32 的做法：固定的复用表

STM32 每个引脚只有一张固定的复用表（AF0–AF15）。比如 USART1_TX 只能出现在 PA9 或 PB6，你在 `GPIOx_AFR` 里选一个 AF 号，本质上是在这张小表里挑。画板子前必须先查表。

### ESP32 的做法：两条路

ESP32 的外设信号有好几百个（I2S、UART、SPI、PWM、各种输入输出），引脚只有 34 个。它提供两条连接方式：

1. **IO_MUX（直连）**：每个引脚也有几个固定的“专属功能”，和 STM32 的 AF 一样，延迟最小。只有高速信号才必须走这条路，比如外挂 Flash 的 SPI、以太网、SDIO。
2. **GPIO 矩阵（交叉开关）**：可以想象成一个巨大的“插线板”，一边是所有外设信号，一边是所有引脚，中间任意两点都能连。
   - **输出方向**：每个引脚有一个寄存器 `GPIO_FUNCn_OUT_SEL_CFG`，往里写一个“信号编号”，这个引脚就输出该信号。例如把 26 号引脚的寄存器写成 `I2S0O_BCK_OUT_IDX`，26 号脚就成了 I2S 的 BCLK。
   - **输入方向**：反过来，每个外设输入信号有一个寄存器 `GPIO_FUNCm_IN_SEL_CFG`，往里写引脚号，就决定这个信号从哪个脚读进来。
   - 代价是多了几纳秒的延迟，所以信号频率一般限制在 40–80MHz 以内。I2S 的 BCLK 只有 1.4MHz，完全没问题。

我们的代码里 `cfg.pin_bck = 26;`，驱动内部做的就是上面那次写寄存器（ESP-IDF 里的函数叫 `esp_rom_gpio_connect_out_signal()`）。所以 ESP32 画板子时，数字信号的引脚**基本可以按走线方便来选**。

### 但不是所有东西都能随便换

- **模拟功能是固定的**：ADC、DAC、触摸不走矩阵。ADC1 只在 GPIO32–39；ADC2 和 Wi-Fi 冲突，开 Wi-Fi 时用不了。所以电池电压放在 **GPIO35（ADC1）**。
- **34–39 是“只能输入”的脚**：不能输出，也没有内部上下拉。正好拿来接电池分压（35）和充电检测（39）。
- **6–11 接着模组内部的 Flash**，绝对不能用。
- **启动配置脚（strapping）**：0、2、5、12、15 上电瞬间的电平决定启动模式，外部电路不能把它们拉到错误的电平。所以 LED 放在 27 而不是 2，功放使能放在 21。

## 9. Arduino 库：怎么调用，调用后怎么工作

### 库就是一堆源码，没有魔法

`platformio.ini` 里写了 `lib_deps`，PlatformIO 会把库的源码下载到 `firmware/.pio/libdeps/bathspeaker/` 下面，**和你的 main.cpp 一起编译、一起链接**进同一个固件。这和你在 Keil 或 CubeIDE 里把一个 `.c/.h` 文件夹加进工程完全一样，只是下载和加路径自动化了。没有动态加载，也没有后台服务。

`#include "BluetoothA2DPSink.h"` 就是普通的包含头文件。

### 层次结构：和 STM32 的 HAL → 寄存器一样

```
你的 main.cpp
   ↓ 调用
第三方库：ESP32-A2DP、AudioTools（C++ 类，把复杂流程封装成几个方法）
   ↓ 调用
Arduino 核心（arduino-esp32）：digitalWrite、millis、Preferences……
   ↓ 调用
ESP-IDF 驱动：gpio_set_level、i2s_channel_write、esp_a2d_* ……
   ↓ 读写
寄存器 / 蓝牙控制器（乐鑫提供的闭源二进制库）
```

举一个最短的例子：`digitalWrite(27, HIGH)` → `gpio_set_level(27, 1)` → 往 `GPIO_OUT_W1TS_REG` 写 `1 << 27`。这和 `HAL_GPIO_WritePin()` 最后写 `BSRR` 寄存器是一模一样的套路。

### 以 a2dp.start("BathSpeaker") 为例，调用后发生了什么

1. 初始化 NVS（蓝牙要用它存配对信息）。
2. 初始化并启动**蓝牙控制器**（`esp_bt_controller_init/enable`）：这一步创建了控制器任务，跑在核 0。
3. 初始化并启动**Bluedroid 协议栈**（`esp_bluedroid_init/enable`）：又创建了几个协议栈任务。
4. 把**库自己的几个静态函数**注册给 ESP-IDF，作为 GAP、A2DP、AVRCP 的回调和音频数据回调。
5. 设置设备名为 BathSpeaker，打开“可被发现、可被连接”。
6. 函数**返回**，`setup()` 接着往下走。

之后的工作全在蓝牙任务里发生：

- 手机连上来 → ESP-IDF 在蓝牙任务里调用**库的**内部回调 → 库再调用**你注册的** `onConnection()`。这就是一个二级的函数指针调用，和 `HAL_UART_RegisterCallback()` 是同一种设计。
- 音频包到了 → ESP-IDF 调用库的数据回调，把 PCM 交给库 → 库按音量缩放后调用 `i2s.write()` → AudioTools 调用 ESP-IDF 的 I2S 驱动 → 数据进 DMA 缓冲区。缓冲区满了，`write` 会阻塞，等 DMA 腾出空间。**音频的节奏就是这样由 I2S 硬件时钟“拉”着走的。**

### 想看库到底干了什么

在 VS Code 里对 `a2dp.start` 按 **F12（跳转到定义）**，就能一路跳进库的源码，再跳进 Arduino 核心，直到 ESP-IDF 的函数。建议你哪天有空真的跳一遍，比看任何文档都清楚。

## 10. 双核：为什么会“互相干扰”，以及怎么避免

### 先搞清楚双核在干什么

ESP32 有两个核：**核 0（PRO_CPU）和核 1（APP_CPU）**，共享同一块内存和所有外设，跑的是一份“对称多处理”（SMP）的 FreeRTOS。默认分工是：

- 核 0：Wi-Fi、蓝牙协议栈。
- 核 1：Arduino 的 loopTask。
- 用 `xTaskCreate()`（不带 Pinned）创建的任务，**两个核都可能去跑它**，甚至这一次在核 0、下一次在核 1。

和单核 STM32 最大的区别是：单核上两段代码只会“交替”执行；双核上它们会**真正同时**执行。很多在 STM32 上没问题的写法，到这里就出事了。

### 常见的几种坑（你之前遇到的多半是其中之一）

1. **数据竞争**：两个任务同时对同一个变量做“读—改—写”，比如 `count++`、改一个结构体、拼一个 `String`。单核上只有被抢占时才出问题，双核上随时可能出问题。**`volatile` 解决不了这个问题**，它只保证每次都去内存里读，不保证读改写是一个整体。
   办法：用 FreeRTOS **队列**传数据（首选），或用**互斥锁**保护，或用 `std::atomic`，或者设计成“一个变量只有一个任务写”。
2. **关中断不管用了**：STM32 上 `__disable_irq()` 就能保护临界区。ESP32 上关中断**只对本核有效**，另一个核照跑不误。要用自旋锁：

```
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
portENTER_CRITICAL(&mux);
// 临界区
portEXIT_CRITICAL(&mux);
```

3. **外设被两个任务同时用**：比如两个任务都往同一个 I2C、SPI 或串口发数据，波形或输出就会被搅乱。办法：一个外设只交给一个任务管，别的任务通过队列把请求发给它；或者用互斥锁。
4. **写 Flash 时另一个核崩溃**：写 NVS 或 OTA 时会暂时关掉 Flash 缓存。如果这时另一个核上有中断要执行放在 Flash 里的代码，就会崩溃（报错里会出现 `Cache disabled but cached memory region accessed`）。办法：中断函数加 `IRAM_ATTR` 放进内存。
5. **饿死别人**：在核 0 上写一个不让出 CPU 的循环，会饿死蓝牙协议栈和核 0 的空闲任务，结果是蓝牙断连或看门狗复位。
6. **串口输出交错**：两个核同时 `printf`，日志会混在一起，看起来像“功能异常”，其实只是打印乱了。

### 实用习惯

- 重要的任务**明确指定核**：用 `xTaskCreatePinnedToCore()`，自己的活放核 1，核 0 留给无线。
- **任务之间用队列通信**，尽量不共享全局变量。
- 查问题时，先在可疑的地方打印 `xPortGetCoreID()` 和 `pcTaskGetName(NULL)`，搞清楚到底是谁在什么核上跑。

### 回到我们的固件：它是怎么避开这些坑的，以及一个真实的小漏洞

- 功放、LED、NVS、ADC 都**只由 loopTask 操作**，没有两个任务抢同一个外设。
- 回调里只写单个 `bool` 或 `int`，ESP32 上对齐的 32 位读写是原子的，不会读到“一半新一半旧”的值。
- **但 `g_volDirty` 其实有一个小竞争**：蓝牙任务把它设成 true，loopTask 读到 true 后再设成 false。如果蓝牙任务恰好在 loop“读完、还没写 false”的那一瞬间又设了一次 true，这一次通知就丢了，结果是**某次音量偶尔没被保存**。后果很轻，但这正是第 1 种坑的真实例子。

**练习 5**：修好这个竞争。提示：可以用 `std::atomic<bool>` 的 `exchange(false)` 一步完成“读并清零”；或者干脆不用标志，让 loop 每次比较“当前音量”和“上次保存的音量”是否不同（这样只有蓝牙任务写 `g_volume`，单写者就没有竞争）。

## 11. 同一个程序的三种写法：CubeMX + FreeRTOS、ESP-IDF、Arduino

### 最关键的一句话

**你学过的 CubeMX + FreeRTOS 工程，和 ESP-IDF、Arduino 是同一个结构，只是“隐藏了多少”不同。** 先回忆一下 CubeMX 生成的 FreeRTOS 工程长什么样，然后对照着看就很清楚了。

### 第一种：STM32 CubeMX + FreeRTOS（你学过的）

```c
int main(void) {
    HAL_Init();                 // ① 硬件初始化
    SystemClock_Config();
    MX_GPIO_Init();
    MX_USART1_UART_Init();

    osKernelInitialize();
    defaultTaskHandle = osThreadNew(StartDefaultTask, NULL, &attr);  // ② 创建一个任务
    osKernelStart();            // ③ 启动调度器，永远不返回

    while (1) { }               // 永远执行不到这里
}

void StartDefaultTask(void *argument) {
    int n = 0;                  // ④ 任务开头：只跑一次的初始化
    for (;;) {                  // ⑤ 任务的死循环
        HAL_GPIO_TogglePin(GPIOA, GPIO_PIN_5);
        printf("n=%d\n", n++);
        osDelay(500);
    }
}
```

注意：用了 FreeRTOS 以后，`main()` 里的 while(1) 其实**永远执行不到**，真正干活的是 `StartDefaultTask` 里的 for(;;)。

### 第二种：ESP-IDF

```c
void app_main(void) {
    gpio_reset_pin(27);                       // ④ 初始化
    gpio_set_direction(27, GPIO_MODE_OUTPUT);
    int n = 0;
    while (1) {                               // ⑤ 死循环
        gpio_set_level(27, n % 2);
        printf("n=%d\n", n++);
        vTaskDelay(pdMS_TO_TICKS(500));
    }
}
```

**`app_main` 是什么**：ESP-IDF 工程里你写的入口函数。真正的 `main()` 被 ESP-IDF 的启动代码自己用掉了，里面做的就是上面 CubeMX 例子里的 ①②③：初始化硬件、创建一个叫 `main` 的任务、启动调度器。然后在这个 `main` 任务里调用你的 `app_main()`。

所以 **`app_main()` 就相当于 CubeMX 里的 `StartDefaultTask()`**：它已经是一个任务了，不是裸机的 main。它可以像上面这样自己死循环；也可以只负责创建几个任务，然后直接 return（return 后 main 任务被删除，别的任务照常跑）。

### 第三种：Arduino

```cpp
int n = 0;
void setup() {                 // ④ 初始化
    pinMode(27, OUTPUT);
    Serial.begin(115200);
}
void loop() {                  // ⑤ 死循环的“循环体”
    digitalWrite(27, n % 2);
    Serial.printf("n=%d\n", n++);
    delay(500);
}
```

Arduino 框架里有一段你看不到的代码（简化后）：

```cpp
void loopTask(void *) {
    setup();
    for (;;) { loop(); }
}

extern "C" void app_main() {   // 就是 ESP-IDF 的那个 app_main
    initArduino();
    xTaskCreatePinnedToCore(loopTask, "loopTask", 8192, NULL, 1, NULL, 1);
}
```

也就是说，**Arduino 就是一个“替你写好了 app_main 的 ESP-IDF 程序”**。它的 app_main 只干一件事：创建 loopTask，然后返回。loopTask 先调用你的 `setup()`，再不停调用你的 `loop()`。

### 对照表：三种写法每一步在哪里

| 步骤 | CubeMX + FreeRTOS | ESP-IDF | Arduino |
|---|---|---|---|
| ① 硬件和时钟初始化 | `main()` 里，你能看到 | 启动代码里，看不到 | 启动代码里，看不到 |
| ② 创建第一个任务 | `osThreadNew(StartDefaultTask)` | 启动代码创建 `main` 任务 | 框架的 app_main 创建 `loopTask` |
| ③ 启动调度器 | `osKernelStart()` | 启动代码里，看不到 | 启动代码里，看不到 |
| ④ 你的初始化代码 | `StartDefaultTask` 开头 | `app_main()` 开头 | `setup()` |
| ⑤ 你的死循环 | `StartDefaultTask` 的 for(;;) | `app_main()` 里的 while(1) | `loop()`（外面的 for(;;) 在框架里） |
| 延时 | `osDelay()` | `vTaskDelay()` | `delay()`（内部就是 vTaskDelay） |
| 再加一个任务 | `osThreadNew()` | `xTaskCreatePinnedToCore()` | `xTaskCreatePinnedToCore()` |
| 系统自带的任务 | IDLE、定时器服务 | IDLE×2、esp_timer、ipc×2 | 同 ESP-IDF |

从左到右，**看得见的部分越来越少，但运行逻辑完全一样**：初始化 → 创建任务 → 启动调度器 → 你的代码在某个任务里跑。

### 和裸机思维的关系

- 裸机：只有**一条流**（main 的 while(1)）+ 中断。
- 用了 RTOS（无论 STM32 还是 ESP32）：有**多条流**（任务）+ 中断。中断在 ESP32 上照样存在，用法和 STM32 一样。
- ESP32 只是**没有给你“不用 RTOS”的选项**，因为它的 Wi-Fi 和蓝牙离不开调度器。

所以理解 ESP32 运行逻辑的诀窍是：**把它当成一个已经帮你生成好 `main()` 的 CubeMX FreeRTOS 工程**。你写的 `app_main()` 或 `setup()/loop()`，就是在往 `StartDefaultTask` 里填代码。
