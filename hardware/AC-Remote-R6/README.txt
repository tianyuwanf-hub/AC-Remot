宿舍空调遥控器 R6 | 原理图候选，未批准投板、实包试充或墙贴运行
解压后用 KiCad 10 打开 AC-Remote-R6.kicad_pro。双击首页下方图页进入分图。
需要标准 KiCad 10 符号库、封装库和 Noto Sans CJK SC。Remote.kicad_sym 为自绘符号，页内也有缓存。
先读 R6-Review-CN.pdf 和 R6-BOM-CN.xlsx。主板 J1 为 USB-C，屏板 J1 按 MSP2402 手册短接使用 3.3 V。
R26 为生产候选必装，R25 为 365 Ω。限经核实 4.20 V 1S2P 电芯配对、独立温控统一保护、两线、约 5 Ah 成品包。
首测空电池口和双向模拟器。不能接未核准电池。未完成全部生产封装。没有 PCB、固件或下单文件。
云端实跑 Linux amd64，Python 3.12.16，KiCad CLI 10.0.8，ngspice 44.2。用户电脑无需安装。
在独立解压副本执行，禁用 Python -O。会覆盖同名结果。命令假定工作目录不含空格。
kicad-cli sch erc -o verify-erc.txt AC-Remote-R6.kicad_sch
kicad-cli sch export netlist --format kicadxml -o R6.xml AC-Remote-R6.kicad_sch
python verify.py R6.xml
python geometry.py
python energy.py R6.xml
python review_parts.py
python review6.py /usr/share/kicad/footprints
上述计算只用标准库。review6.py 需 KiCad 10 标准封装文件，参数可替换为对应路径。

ngspice 用户态解包示例，需匹配的 Debian amd64 动态库和 XSPICE 模块
curl -fL 'https://deb.debian.org/debian/pool/main/n/ngspice/ngspice_44.2+ds-1_amd64.deb' -o ngspice.deb
echo '4d76721dd91416055b1088cfc58626d4db47b91afda7c73258c0968ba6e4d24e  ngspice.deb' | sha256sum -c -
dpkg-deb -x ngspice.deb tools
mkdir -p clean
echo 'set num_threads=1' >clean/spinit
export SPICE_SCRIPTS="$PWD/clean"
python run_spice.py tools/usr/bin/ngspice
27 个行为模型保存于 spice/。spice_summary.csv 为计算步长测量，时间为秒。transient.csv 是另一个无关断的积分。
USB 源、开关、电池、U9、U14 均为等效或外部激励，不能据此声称认证、验证稳定或整包可用。

TPS63021 厂家模型，依据 TI 使用条款自行从原站取得。原模型保留于云端，不随本包重新分发。
curl -fL 'https://www.ti.com/lit/mo/slim141a/slim141a.zip' -o slim141a.zip
python vendor_run.py tools/usr/bin/ngspice
脚本核验归档 SHA256 73c9f6635342d9c874af4b0448433258f7500b12c0845d52308d3ef60e30e895
及原库 SHA256 1e1d7803adbe2813fac71ee434ceaa4bcd319ec436d6a5e25b9f93414c8081a0，若厂商换版需复核。
ref.cir 对应原始导入，原库文件名 orig.lib。原始错误见 import.txt。trial.cir 使用独立兼容副本。
vendor_run.py 原库只读。第 66 行仅去一次重复 PARAMS:，加载 XSPICE .cm 和 ngbehavior=psa。
先试 trial，再运行其余窗口。vendor_summary.csv 用全步长 meas。vendor/ 内每例有 .cir、.csv、.log。
原始 .dat 不随包，脚本重建。若重跑或改参数请使用新解压目录，已有 .dat 且日志完成时复用缓存。
源电流取 -i(Vsrc)。stage_* 的 340 µs 前只看 RAW，后级由隔离跟随器初始化，不用它计算启动浪涌。
fig21–23 为另建参考测试台，分别按 2.4 V、4.2 V 和 3.0/3.7 V 激励，参考电容按标称。图题以激励行为准。
启动时间从 t=0 计。模型没有复现实际整板寄生、电芯化学、分级开关环路或温度。波形图只作趋势展示。
R6.xml、audit.txt、geometry.txt、erc.txt 和 footprints.csv 供核对。timer.csv 的 ok 仅表示简化时长及电流筛选通过。
parts_review.csv 为审查门槛，精确候选型号见工作簿。R6-Ask-CN.txt 仅为用户可自行复制的询问，未联系商家。
