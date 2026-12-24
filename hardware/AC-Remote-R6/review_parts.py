"""Build the R6 engineering review list. Package families are constraints, not production footprints."""
import csv,xml.etree.ElementTree as E
x=E.parse("R6.xml")
u={
1:("DBV-5","1 GND / 2 IN / 3 OUT / 4,5 NC。C2 有效 ≥1 µF，复核准确后缀。"),
2:("RWB-12","1/2 CC、3 PORT 低、4 VBUS_DET、5 开、6 开、7/8 OUT、9 开、10/11 地、12 电源。无外加 Rd。"),
3:("DQC-10 + EP","1/2 输入、3 BIAS、4 EN、5 GND、6 CT、7 PG 空、8 SNS 接输入、9/10 OUT、EP 地。严禁换 22954。"),
4:("DSJ-14 + EP","1 VINA 仅旁路、2 GND、3 FB、4/5 出、6/7 与 8/9 接电感、10/11 入、12 EN、13 低、14 空、EP 为 PGND。"),
5:("WROOM-02 板载天线","1 供电、2 EN、3 ADC、4–8 SPI/启动、9/19 地、10 IR、11/12 UART、13 DC、14 IR_RX、15 BL、16 触摸片选、17/18 I²C。"),
6:("DFN-8 + 中心垫","1 SDA、2 地、3 空、4 SCL、5 电源、6 空、7/8 地。中心垫接地，禁堵孔。"),
7:("DBV-5","1/2 输入、3 地、4 输出、5 电源。NOR 只在 OUT1/2 均低时为高。"),
8:("Vishay 引线型","正视方向按厂家图核 1 OUT、2 GND、3 VS。检查红外窗口。"),
9:("RGE-24 + EP","1 VDPM、2/3 低、4 ADP、5 ISET、6 DRV、7/8 状态、9/24 CE 同步、10 NC、11/12 BAT、13/14 SYS、15 ILIM、16/17 PGND、18 SW、19 BOOT、20 PMIDI、21 IN、22 USB 旁路、23 PMIDU、EP 地。"),
10:("DBV-6","1 推挽输出、2 地、3 分压正端、4/5 负端与 REF、6 SYS。必须为 B 版。"),
11:("DGK-8","1/2 PG/CHG、3 LCD_RST、4 地、5 MEAS、6/7 SCL/SDA、8 电源。地址 0x41。"),
12:("PW TSSOP-14","1/4/10/13 SEL、2/3 和 12/11 串联 ADC、5/6 TX、9/8 RX、7 地、14 供电。禁用短脚版替换。"),
13:("DBZ-3","标准脚序 1 GND、2 RESET、3 VDD。禁止 R 或 V 引脚变体。")}
u[14]=u[3]
def spec(r,v):
 t=r.rstrip('0123456789');n=int(r[len(t):])
 if t=='U':return u[n]
 if t=='C':
  if n in [5,31,42]:return ("1210 起评，10 V X7R","三只在 4.37 V、温度和寿命末期合计 ≥54 µF，含 C7/C8 目标 ≥67 µF。")
  if n in [12,37,39,40,41,43,44]:return ("1210 起评，10 V X7R","七只在 3.55 V、温度和寿命末期合计 ≥157.5 µF，取实际料号曲线。")
  if n in [27,28]:return ("1206 起评，16 V X7R","两支 PMID 各自 ≥4.7 µF 有效。")
  if n in [17,30,32,45]:return ("0603，25 V C0G","CT、BOOT 或 VDPM，偏差 ≤5%。")
  if n in [10,11]:return ('1210 16 V X7R','U4 本地 2 × 22 µF，单只有效 ≥11 µF。')
  if n==20:return ("1206 起评，10 V X7R","IR 本地有效 ≥10 µF。")
  if n in [7,8,13,18]:return ("1206 起评，10 V X7R","单只有效 ≥6.5 µF，电源与本地总量另核。")
  if n in [2,6,23,26,29]:return ("0805 起评，16 V X7R","每只在实际直流偏压后 ≥1 µF。")
  if n in [1,4]:return ("0805 起评，16 V X7R","J1 直挂合计上限 10 µF，注意正公差。")
  return ("0603，16 V X7R","贴脚短回路。复核偏压、温度、容差及老化。")
 if t=='R':
  if n==19:return ("2010 起评 ≥0.5 W","连续故障上界 0.336 W，环境降额后仍须覆盖。")
  if n==26:return ("0603，首批装","0 Ω 充电许可。先验证模拟器，不得先接实包。")
  return ("0603，≥0.1 W / ≥16 V","高阻节点防漏电。"+("25 ppm/K 或更优，R25 含温漂与老化总偏差 ≤0.5%。" if '0.1%' in v else "无特别标注用 1%，限流电阻复核全温偏差。"))
 if t=='Q':return ("SOT-23","G/S/D=1/2/3，验证 2.5 V 栅驱动、极性、漏电和体二极管。")
 if t=='L':return ("屏蔽功率电感，按热态曲线定尺寸",["","L≥1.05 µH，Isat≥6 A，温升额定≥2.5 A，DCR目标≤30 mΩ。","XGL6030-222MEC，3 A 热态 L≥1.76 µH，Isat≥6.5 A，温升额定≥3 A，DCR目标≤25 mΩ。"][n])
 if t=='J':return ("机械图待核",["","GCT USB4105-GF-A-120，同极 DP、DN 各自合并。","两线键控单口，≥3 A 目标，复核压接、极性及回路电阻。","三针 3.3 V、GND/TXO/RXI，不出电源。","MSP2402 14P，核间距方向、J1、背光和实物 SKU。"][n])
 if t=='D':return ("确认厂家焊盘" if n<4 else ("5 mm 引线" if n==4 else "0603 红灯"),"双向 ESD 贴 J1，板级防护待测。" if n<4 else "核对阴阳极、热降额和光窗。")
 if t=='TP':return ("测试焊盘","非装配件，预留探针空间。")
 if t=='SW':return ("常开瞬时按键","核内部短接对与外壳高度。")
 raise ValueError(r)
with open('parts_review.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['图页','位号','原理图数值','装配状态','封装及额定值审查基准','复核要求'])
 for c in x.findall('components/comp'):
  r=c.get('ref');v=c.findtext('value')
  w.writerow([c.find("property[@name='Sheetfile']").get("value"),r,v,'实装' if r=='R26' else '测试点' if r.startswith('TP') else '候选',*spec(r,v)])

