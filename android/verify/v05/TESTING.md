# R6 App 0.5.0：验收与限制

0.5.0 仅更新遥控草稿的模式记忆与页面交互，沿用 0.4.0 的生产未部署状态。手机端待发状态和真实空调状态不同，只有用户按「确认发送」才会提交手动命令。定时和温控规则仍各自保存，板端参考程序、红外协议和服务器路径未改。

## 复跑

SDK 构建步骤见项目根目录的 README-CN.md。使用 Python、Playwright、Chromium 和 Node.js，下面命令在源码根目录运行。BROWSER 指向 Chromium 可执行文件，OLD 指向上一版 0.4.0 APK，APK 指向本版本已构建 APK。

- 大小屏、真实浏览器触控、模式记忆与电源：`python3 verify/v05_test.py "$APK" --browser "$BROWSER" --old-apk "$OLD"`。
- 原功能：`python3 verify/v04_test.py app/src/main/assets/index.html --browser "$BROWSER"`，`python3 verify/bridge_v05_test.py app/src/main/assets/index.html --browser "$BROWSER"`。
- 回环与判定：`python3 verify/loopback_e2e.py "$BROWSER"`，`python3 verify/plan_sync_e2e.py "$BROWSER"`，`python3 -B verify/conflict_test.py`，并在 relay、controller 下分别跑 `python3 -B -m unittest -v`。

测试使用模拟设备／浏览器执行环境，不代表已经在安卓真机安装过、连接过 R6 实板或实际控制空调。0.4.0 既有参考结果独立留存，0.5.0 以本目录的证据为准。
