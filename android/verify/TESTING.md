# R6 0.4.0 验收记录

发布 APK 与旧版证书一致，签名 v1、v2、v3 通过，压缩包完整性和 zipalign 通过。解包的 assets/index.html 与源码构建产物逐字节相同。校验和见 APK-RESULTS.txt。

| 范围 | 结果与证据 |
| --- | --- |
| 表盘、计划、恢复、迁移 | UI-RESULTS.txt，73 项 |
| 手动确认、状态、超时、重试防护 | BRIDGE-RESULTS.txt，55 项 |
| 用户截图、触控、弹窗、键盘、同源升级、对比度和布局 | MOBILE-RESULTS.txt，80 项 |
| 回环服务和控制器参考定时 | RELAY-RESULTS.txt 13 项，BOARD-RESULTS.txt 9 项 |
| 跨语言冲突对照 | CONFLICT-RESULTS.txt，5 组，包含正反顺序 31 个具名用例、固定随机种子 10,000 对日期时段、44,090 组温度条件、旧冲突库和板端恢复 |
| 两条端到端链路 | E2E-RESULTS.txt 手动确认和设备回执，PLAN-E2E-RESULTS.txt 计划保存和设备确认 |

旧版与新版测试使用 Chromium 的同源存储，载入各自实际 APK 中的 HTML。模拟器件只用于测试。浏览器发出受信触控事件，另用 Chromium 强制焦点伪类复现 Android WebView 上看到的样式。320×568、352×762、360×720、390×844、430×932 和横屏 844×390 均检查过。5 套配色的 35 个代表性文字和背景组合最低 4.56:1。此结果不覆盖全部背景像素、系统高对比度设置、TalkBack 或真机大字号。

## 复跑

从源码根目录执行。需要 Python 3.10+、Playwright、Chromium、Node.js 18+ 和系统中文字体。BROWSER 指向本机 Chromium 可执行文件，APK 和 OLD 指向交付的新版和旧版 APK。缺少 OLD 时可去掉旧包参数，会跳过 3 项旧页面实测，截图数据构造和重启测试仍会执行。

```sh
python3 tools/bundle.py --check
python3 verify/v04_test.py app/src/main/assets/index.html --browser "$BROWSER"
python3 verify/bridge_test.py app/src/main/assets/index.html --browser "$BROWSER"
python3 verify/mobile_test.py "$APK" --browser "$BROWSER" --old-apk "$OLD" --screens screenshots
python3 verify/conflict_test.py
(cd relay && python3 -m unittest -v)
(cd controller && python3 -m unittest -v)
python3 verify/loopback_e2e.py "$BROWSER"
python3 verify/plan_sync_e2e.py "$BROWSER"
python3 verify/preview.py "$APK" "$BROWSER" previews
```

## 实机待验

没有在 Android 真机或 Android 模拟器安装，没有接真实服务器、R6 或空调。需在测试手机上直接覆盖 0.3.0，复核旧数据和系统下拉控件、手势、屏幕旋转、字号及读屏。联调前核对真实空调铭牌与编码协议，验证控制器时间、掉电、断网、暂停、修订回执与红外发射。没有可靠时钟或红外配置时应禁止发射。
