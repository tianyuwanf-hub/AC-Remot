# AC-Remot | R6 空调遥控器

面向宿舍使用的墙贴式空调遥控系统：ESP32-C3 控制板通过 Wi-Fi 接收指令，确认设置后向空调发射红外；安卓 App 提供遥控、定时和自动温控。项目目前为设计与软件联调阶段。

## 目录

| 路径 | 内容 |
| --- | --- |
| [hardware/AC-Remote-R6](hardware/AC-Remote-R6/) | R6 KiCad 10 原理图工程、符号库、网络表、器件审查、仿真输入输出及脚本 |
| [android](android/) | 安卓 0.6.0 源码、UI、HTTPS 中转服务、控制器参考实现及验收记录 |
| [enclosure](enclosure/) | A1 mini 黑色 PLA 试装外壳，OpenSCAD 源码、STL、试片、说明 |
| [docs](docs/) | R6 原理图 PDF、BOM Excel、审查 PDF |
| [releases](releases/) | 已有 0.6.0 APK |
| [legacy](legacy/) | 本地保存的 R0、R4、R5 历史设计资料 |
| [source-archives](source-archives/) | 原始 R6、安卓源码和外壳压缩包 |

## 当前状态

- [R6 原理图说明](hardware/AC-Remote-R6/README.txt)：候选设计，暂无正式 PCB 布局、Gerber、SMT 生产文件或 ESP32 固件工程。不能把原理图等同于已完成 PCBA；充电规格、器件、实际电池保护和装配仍需实测确认，不能直接投板或给未核准电池充电。
- [安卓 0.6.0 说明](android/README-CN.md)：独立模式记忆、旋钮、按键、计划冲突检测、温控规则及动画已完成原型；联调使用模拟服务，未部署公网、未刷写实体 R6，未验证实际空调、屏幕及安卓真机。
- 外壳为试装 STL/SCAD（当前已有资料中无 STEP），需待实际 PCB、屏幕和电池尺寸冻结后重新核对。
- 旧版本仅用于历史追溯，最新版为 R6 与 App 0.6.0。

## 使用与复查

- KiCad 打开 `hardware/AC-Remote-R6/AC-Remote-R6.kicad_pro`，先看其中 README 与审查报告。
- 安卓构建、联调、签名及验收按 [安卓 README](android/README-CN.md) 执行，需自行提供签名材料和服务配置。
- 外壳按 [打印说明](enclosure/README-zh.txt) 检查，实物装配前先验证尺寸。

本仓库未包含签名私钥、访问令牌或本地账号配置。第三方参考资料、库和组件遵循各自许可；未额外授予第三方重新许可。原有文件保留，不将设计候选或软件模拟结果宣称为实机验收。

