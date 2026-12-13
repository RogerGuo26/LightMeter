# LightMeter PIC18F57Q43 固件

在 MPLAB X 打开 [LightMeter.X 工程目录](LightMeter.X/)。目标器件为 **PIC18F57Q43**，使用 XC8 3.10 和 PIC18F-Q DFP 1.30.487。

## 烧录与操作

1. 在 MPLAB X IDE 或 IPE 选择 PIC18F57Q43，通过 **J1 ICSP** 接现有编程器。J1 从 1 脚起依次为 **MCLR/VPP、VDD/VBAT、GND、PGD、PGC、NC**。按板上 1 脚方向插接。使用编程器供电时取下纽扣电池，并将目标供电设为约 **3.0 V**。[Microchip ICSP 引脚](https://onlinedocs.microchip.com/oxy/GUID-7244BD9E-076E-48B8-9A62-5A6E99D30130-en-US-10/GUID-15D784A6-E9F1-447F-9091-D1C09FD074C4.html)
2. 在 IPE 加载 [生产 HEX](LightMeter.X/dist/default/production/LightMeter.X.production.hex) 后执行 Program 和 Verify。使用 IDE 时也可执行 Make and Program Device。
3. 上电后按一下电源键唤醒。左旋钮选光圈，右旋钮选 ISO。转动时显示设定值，ISO 值上方带短横。约 1 秒后恢复显示推荐快门。显示 `125` 表示 **1/125 s**，`2s` 表示 **2 秒**。再次按电源键或闲置 30 秒，进入休眠。初始设置为 **f/5.6、ISO 100**，休眠保留本次设置。

`LO` 表示曝光需要超过 30 秒，`HI` 表示需要快于 1/8000 秒或传感器过量程，`ERR` 表示传感器通信或校验失败。采样时点阵短暂熄灭。

## 测光校准

OPT4001DTSR 使用 I²C 地址 0x44，固件读取内置 ADC 的尾数和指数，校验 CRC，再换算为 lux。快门计算以 `t = 250 × N² / (lux × ISO × LIGHT_CAL_GAIN)` 为起点，按曝光档位取最近的整档快门。当前校准增益为 **1.0**。装壳后用同一场景、相同 ISO 和光圈对照参考反射式测光表，按 **当前增益 ×（本机未取整曝光时间 ÷ 参考曝光时间）** 更新 [meter.h](LightMeter.X/meter.h) 的 `LIGHT_CAL_GAIN`。快门取整前的曝光时间可由上式和传感器原始 lux 算出。开孔和光路会影响校准结果。[TI OPT4001 数据手册](https://www.ti.com/lit/ds/symlink/opt4001.pdf)

固件的 GPIO 和休眠逻辑在 [main.c](LightMeter.X/main.c)。重新生成 MCC 文件时需保留 8 MHz 时钟、内部振荡器配置、Timer0 中断入口和 I²C 超时清理。旋钮方向可在 `AP_DIRECTION` 和 `ISO_DIRECTION` 中反转。
