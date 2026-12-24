"""Check the exported KiCad XML partition against a pin-by-pin circuit intent.
Usage: python verify.py [R6.xml]. Only Python standard library required.
"""
import sys, xml.etree.ElementTree as et
from collections import defaultdict
x=et.parse(sys.argv[1] if len(sys.argv)>1 else 'R6.xml')
nets=defaultdict(set); count=0
def add(r,seq):
 global count
 for i,n in enumerate(seq.split(),1):
  p=f'{r}.{i}'
  nets[p if n=='-' else n].add(p)
 count+=1
for i,s in enumerate([
 'G VBUS CC_3V3 - -',
 'cc1 cc2 G detect - - INHIBIT CC_B - G G CC_3V3',
 'VBUS VBUS VBUS allow G ct - VBUS ADP ADP G',
 'vina G raw raw raw l2 l2 l1 l1 SYS SYS RUN_3V3 G - G',
 'V3V3 CHIP_EN BAT_SENSE MISO clk data LCD_CS_N boot G IR_TX RX0 TX0 LCD_DC ir_in BL_PWM TP_CS_N SCL SDA G',
 'SDA G - SCL V3V3 - G G G',
 'INHIBIT CC_B G CC_3A CC_3V3',
 'IR_RX G irv','VDPM G G ADP ISET drv PG_N CHG_N CHG_OFF - PACK PACK SYS SYS ILIM G G sw bst pmidi ADP usb pmidu CHG_OFF G',
 'RUN_3V3 G sense ref ref SYS','PG_N CHG_N LCD_RST_N G MEAS_EN SCL SDA V3V3','MEAS_EN div mid CHIP_EN TX_LINK TX0 G RX0 RX_LINK CHIP_EN BAT_SENSE mid CHIP_EN V3V3','G CHIP_EN V3V3'],1):add('U'+str(i),s)
for n,pins in [('VBUS','A4 B4 A9 B9'),('G','A1 A12 B1 B12 SH'),('cc1','A5'),('cc2','B5')]:
 nets[n].update('J1.'+p for p in pins.split())
nets['dp'].update(['J1.A6','J1.B6']);nets['dn'].update(['J1.A7','J1.B7'])
for k in ['J1.A8','J1.B8']:nets[k].add(k)
count+=1
for i in (39,40,41):add('C'+str(i),'V3V3 G')
add('C42','SYS G')
add('TP9','CHG_OFF'); add('TP10','G'); add('TP11','ADP')
add('J2','PACK G')
add('C43','V3V3 G');add('C44','V3V3 G');add('C45','slew G')
add('TP12','raw');add('U14','raw raw raw gate14 G slew - raw V3V3 V3V3 G')
add('R39','raw gate14');add('R40','gate14 G');add('J3','G txout rxin')
add('J4','V3V3 G LCD_CS_N LCD_RST_N LCD_DC MOSI SCLK BL_PWM - SCLK TP_CS_N MOSI MISO -')
for i,n in enumerate('VBUS CC_3V3 CC_3V3 VBUS SYS PACK SYS SYS vina raw raw V3V3 V3V3 V3V3 CHIP_EN V3V3 ct V3V3 V3V3 V3V3 V3V3 irv ADP skip CC_3V3 usb pmidi pmidu drv skip SYS VDPM SYS V3V3 div V3V3 V3V3 V3V3'.split(),1):
 if n!='skip':add(f'C{i}',n+' G')
add('C30','bst sw')
for i,s in enumerate(['VBUS detect','CC_3V3 INHIBIT','ILIM G','allow G','CC_3V3 CC_B','clk SCLK','data MOSI','ir_in IR_RX','V3V3 CHIP_EN','V3V3 boot','V3V3 TP_CS_N','V3V3 LCD_CS_N','TX_LINK txout','RX_LINK rxin','V3V3 SDA','V3V3 SCL','V3V3 LCD_RST_N','BL_PWM G','V3V3 anode','IR_TX gate','gate G','V3V3 irv','ADP CHG_OFF','V3V3 led','ISET G','CHG_OFF G','ILIM trim','ADP VDPM','VDPM G','SYS sense','sense G','sense RUN_3V3','MEAS_EN G','PACK div','div G','V3V3 PG_N','V3V3 CHG_N','RX0 V3V3'],1):add(f'R{i}',s)
for r,s in dict(D1='G cc1',D2='G cc2',D3='G VBUS',D4='cathode anode',Q2='INHIBIT CC_3V3 allow',Q1='gate G cathode',L1='l1 l2',SW1='G CHIP_EN',SW2='G boot',TP1='VBUS',TP2='SYS',TP3='PACK',TP4='V3V3',TP5='BL_PWM',TP6='LCD_RST_N',D5='CHG_N led',Q3='CC_3A G trim',L2='sw SYS',TP7='PACK',TP8='div').items():add(r,s)
actual={e.get('name'):set(p.get('ref')+'.'+p.get('pin') for p in e) for e in x.findall('nets/net')}
assert len(x.findall('components/comp'))==count
assert len(nets)==len(actual)
for key,g in nets.items():
 if g not in actual.values():raise ValueError((key,g))
 if len(g)==1:assert next(k for k,v in actual.items() if v==g).startswith('unconnected-')
 if len(g)>1 and key.isupper() and key!="BL":assert actual['GND' if key=='G' else key]==g
vals={c.get('ref'):c.findtext('value') for c in x.findall('components/comp')}
targets={'R15':'2.2k 1%','R16':'2.2k 1%','C17':'1n 25V','C37':'47u','C38':'100n','C34':'100n','C15':'1n','U13':'TLV803EA30 / DBZ','R38':'47k','R1':'887k 1%','R3':'205R 1%','R4':'10k','C5':'47u','L1':'1.5uH','R19':'39R 1% 0.5W','C9':'100n','R25':'365R 0.1%','U9':'BQ24165 / RGE','U10':'TLV3012B / DBV','U3':'TPS22953 / DQC','U7':'SN74LVC1G02 / DBV','U11':'TCA9536 / DGK','U12':'TMUX1511 / PW','R26':'0R','R27':'226R 1%','R28':'27.4k 0.1%','R29':'10k 0.1%','R30':'499k 0.1%','R31':'316k 0.1%','R32':'2.87M 0.1%','R33':'2.2k','R34':'47k 0.1%','R35':'47k 0.1%','C35':'100n','L2':'2.2uH','J2':'1S2P / 5Ah','R23':'4.7k','C10':'22u','C11':'22u','C12':'47u','C30':'10n 25V','C31':'47u'}
targets.update({'J1':'USB4105-GF-A-120', **{'C'+str(i):'47u' for i in (39,40,41,42)}})
targets.update({'C43':'47u','C44':'47u','C45':'10n 50V','U14':'TPS22953 / DQC','R39':'140k','R40':'47k'})
for r,value in targets.items():assert vals[r]==value,(r,value)
assert [c.get('ref') for c in x.findall('components/comp') if c.find("property[@name='dnp']") is not None]==[]
nc=sum(len(g)==1 for g in nets.values())
print('PASS:',count,'parts,',sum(map(len,nets.values())),'pins,',len(nets)-nc,'connected nets,',nc,'individual no-connects. All pin groups match. ',len(targets),'value checks + R26 fitted passed.')





