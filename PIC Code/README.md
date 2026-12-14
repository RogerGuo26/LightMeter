# LightMeter PIC18F57Q43 试验固件

**尚未用样机校准，不能保证照片曝光准确。** 本分支的 [HEX](LightMeter.X/dist/default/production/LightMeter.X.production.hex) 由 XC8 3.10 免费版和 PIC18F-Q DFP 1.30.487 编译。MPLAB 目录名 production 只表示编译配置。原始版本可在主分支查看。

## 烧录和使用

1. 使用 MPLAB X 打开 [LightMeter.X](LightMeter.X/) 或用 IPE 选择 PIC18F57Q43。J1 的 1 至 6 脚依次为 MCLR/VPP、VBAT、GND、PGD、PGC、NC。接外部电源或编程器之前必须取下 CR2450N。只用一路约 3.0 V 供电，绝对不能给 U2 施加 5 V。烧录后执行 Verify。
2. 短按开机连续采样。左旋钮选光圈，右旋钮选 ISO，上方短横表示 ISO。约 1 秒后回到快门页面。初始 f/5.6、ISO 100。显示 `125` 代表 1/125 秒，`2` 代表 1/2 秒，`2s` 代表 2 秒。采样时屏幕会短暂熄灭。再次按键或闲置 30 秒休眠，设置保留到断电。
3. **测光孔与屏幕在同一面。** 开机时长按至出现 `---` 再松开，立即移开手指，让开孔对准场景约一秒。松手后延时约 0.6 秒测一次。底部短横表示读数已锁定，可转回查看或调整光圈和 ISO。需要重新测量时先关机再开机。屏幕朝自己时不能连续测到前方景物。
4. `LO` 表示小于暂定的 0.070 lux 传感器下限或需超过 30 秒，`HI` 表示过载或需快于 1/8000 秒。`ERR` 表示识别、总线、超时、重复计数或校验失败。锁定模式也会锁定错误提示，不能把它当作上一次读数。

## 校准和维护

OPT4001DTSR 位于相机上，测到的是经过开孔后到达感光面的照度。程序以开孔几何推算场景亮度，再计算曝光。当前 `LIGHT_CAL_GAIN=1.0f` 是待测初值，不能照搬旧公式的增益。参见[校准规程](../docs/CALIBRATION_PROTOCOL.md)及[复现步骤](../docs/VERIFICATION_REPORT.md)。带 `-DMETER_DIAGNOSTICS` 的单独编译版本可在 MPLAB 读取 `meter_sample`，无需增设串口。

重新生成 MCC 时核对 8 MHz 时钟、配置位、RC3/RC4、Timer0 中断入口，以及 i2c1.c 中的超时清理、长度和指针保护。首次试装核对旋钮方向，必要时在 main.c 改 AP_DIRECTION 或 ISO_DIRECTION。
