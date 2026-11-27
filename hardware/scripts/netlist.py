# 浴室蓝牙音响 主板 v1 —— 网表（原理图和 PCB 都从这里生成）
# 每个元件: ref, value, footprint, lcsc, {焊盘号: 网络名}, 说明, 原理图分块
# 网络名约定: GND, VBUS(5V 输入), BAT+(电池), VSYS(电源选择后), VSW(开关后), 3V3

FP = {
    'R': 'Resistor_SMD:R_0402_1005Metric',
    'R0603': 'Resistor_SMD:R_0603_1608Metric',
    'C0402': 'Capacitor_SMD:C_0402_1005Metric',
    'C': 'Capacitor_SMD:C_0603_1608Metric',
    'C0805': 'Capacitor_SMD:C_0805_2012Metric',
    'LED': 'LED_SMD:LED_0603_1608Metric',
    'FB': 'Inductor_SMD:L_0603_1608Metric',
    'SOT23': 'Package_TO_SOT_SMD:SOT-23',
    'SOT23-5': 'Package_TO_SOT_SMD:SOT-23-5',
}

LCSC0402 = {'10k': 'C25744', '100k': 'C25741', '1k': 'C11702', '5.1k': 'C25905', '200k': 'C25764',
            '470k': 'C25790', '33R': 'C25105', '100nF': 'C1525', '1uF': 'C52923', '22pF': 'C1555'}
LCSC = {
    '10k': 'C25804', '100k': 'C25803', '1k': 'C21190', '5.1k': 'C23186', '2.4k': 'C22940',
    '200k': 'C25811', '470k': 'C23178', '33R': 'C23140',
    '100nF': 'C14663', '1uF': 'C15849', '10uF': 'C19702', '22uF': 'C45783', '22pF': 'C1653',
}

parts = []

def P(ref, value, fp, pins, lcsc=None, block='', note='', dnp=False, hand=False, sym=None):
    parts.append(dict(ref=ref, value=value, fp=fp, pins=pins, lcsc=lcsc, block=block,
                      note=note, dnp=dnp, hand=hand, sym=sym))

def R(ref, val, a, b, block, note='', dnp=False):
    if val in LCSC0402:
        P(ref, val, FP['R'], {'1': a, '2': b}, LCSC0402[val], block, note, dnp, sym='Device:R')
    else:
        P(ref, val, FP['R0603'], {'1': a, '2': b}, LCSC[val], block, note, dnp, sym='Device:R')

def C(ref, val, a, b, block, note='', dnp=False, fp=None):
    if fp is None and val in LCSC0402:
        P(ref, val, FP['C0402'], {'1': a, '2': b}, LCSC0402[val], block, note, dnp, sym='Device:C')
        return
    P(ref, val, fp or (FP['C0805'] if val == '22uF' else FP['C']), {'1': a, '2': b}, LCSC[val], block, note, dnp,
      sym='Device:C')

# ---------------- 1. USB-C 与 USB 转串口 ----------------
B = 'USB'
usb = {}
for p in ['A1', 'A12', 'B1', 'B12', 'S1']: usb[p] = 'GND'
for p in ['A4', 'A9', 'B4', 'B9']: usb[p] = 'VBUS'
usb.update({'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM',
            'A8': None, 'B8': None})
P('J1', 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', usb, 'C165948', B,
  '开发用：下载程序 + 充电', sym='Connector:USB_C_Receptacle_USB2.0')
R('R3', '5.1k', 'CC1', 'GND', B, 'CC 下拉，告诉充电器“我要 5V”')
R('R4', '5.1k', 'CC2', 'GND', B)
P('U5', 'CH340C', 'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm',
  {'1': 'GND', '2': 'U0RXD', '3': 'U0TXD', '4': '3V3', '5': 'USB_DP', '6': 'USB_DM', '7': None, '8': None,
   '9': None, '10': None, '11': None, '12': None, '13': 'DTR', '14': 'RTS', '15': None, '16': '3V3'},
  'C84681', B, '3.3V 供电（V3 接 VCC），TXD 才是 3.3V 电平', sym='Interface_USB:CH340C')
C('C12', '100nF', '3V3', 'GND', B)
# 自动下载：DTR/RTS → EN/IO0
P('Q2', 'S8050', FP['SOT23'], {'1': 'QB_EN', '2': 'RTS', '3': 'EN'}, 'C2146', B, sym='Device:Q_NPN_BEC')
P('Q3', 'S8050', FP['SOT23'], {'1': 'QB_IO0', '2': 'DTR', '3': 'IO0'}, 'C2146', B, sym='Device:Q_NPN_BEC')
R('R17', '10k', 'DTR', 'QB_EN', B)
R('R18', '10k', 'RTS', 'QB_IO0', B)

# ---------------- 2. 充电（TP4056）----------------
B = 'CHG'
P('J5', 'POGO', 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', {'1': 'VBUS', '2': 'GND'},
  None, B, '磁吸充电座（红=1 VBUS，黑=2 GND），手焊线', hand=True, sym='Connector_Generic:Conn_01x02')
P('U3', 'TP4056', 'Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm',
  {'1': 'GND', '2': 'PROG', '3': 'GND', '4': 'VBUS', '5': 'BAT+', '6': None, '7': 'CHRG', '8': 'VBUS',
   '9': 'GND'}, 'C16581', B, 'TEMP 接地=不测温；CE 接 VBUS=常开', sym='custom:TP4056')
R('R5', '2.4k', 'PROG', 'GND', B, '充电电流 1200/2.4k ≈ 500mA')
C('C2', '10uF', 'VBUS', 'GND', B)
C('C3', '10uF', 'BAT+', 'GND', B)
R('R6', '1k', 'VBUS', 'LEDR_A', B, '红灯限流')
P('D3', 'RED', FP['LED'], {'1': 'CHRG', '2': 'LEDR_A'}, 'C2286', B, '充电中亮，充满灭', sym='Device:LED')
P('J2', 'BAT', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', {'1': 'BAT+', '2': 'GND'}, None, B,
  'PH2.0 卧式，手焊。插之前用万用表确认电池插头红线对 +', hand=True, sym='Connector_Generic:Conn_01x02')

# ---------------- 3. 电源切换 + 开关 + 3.3V ----------------
B = 'PWR'
P('D1', 'B5819W', 'Diode_SMD:D_SOD-123', {'1': 'VSYS', '2': 'VBUS'}, 'C8598', B, '有 5V 时由 5V 供电',
  sym='Device:D_Schottky')
P('Q1', 'AO3401A', FP['SOT23'], {'1': 'VBUS', '2': 'VSYS', '3': 'BAT+'}, 'C15127', B,
  '无 5V 时导通，电池供电；有 5V 时关断', sym='Transistor_FET:AO3401A')
P('J4', 'SW', 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', {'1': 'VSYS', '2': 'VSW'},
  None, B, '电源按钮（自锁），手焊线', hand=True, sym='Connector_Generic:Conn_01x02')
P('U4', 'ME6211C33', FP['SOT23-5'], {'1': 'VSW', '2': 'GND', '3': 'VSW', '4': None, '5': '3V3'}, 'C82942', B,
  '3.3V LDO，500mA', sym='custom:ME6211')
C('C4', '10uF', 'VSW', 'GND', B)
C('C5', '10uF', '3V3', 'GND', B)

# ---------------- 4. ESP32 ----------------
B = 'MCU'
esp = {str(i): None for i in range(1, 40)}
esp.update({'1': 'GND', '15': 'GND', '38': 'GND', '39': 'GND', '2': '3V3', '3': 'EN',
            '5': 'VBUS_ADC', '7': 'VBAT_ADC', '10': 'LRC_ESP', '11': 'BCLK_ESP', '12': 'DIN_ESP',
            '25': 'IO0', '26': 'LED_B', '27': 'IO16', '28': 'IO17', '30': 'IO18', '31': 'IO19',
            '33': 'AMP_EN', '34': 'U0RXD', '35': 'U0TXD'})
P('U1', 'ESP32-WROOM-32E-N4', 'RF_Module:ESP32-WROOM-32D', esp, 'C701341', B,
  '天线朝板边，天线下方禁铜', sym='RF_Module:ESP32-WROOM-32E')
C('C7', '22uF', '3V3', 'GND', B, '模块电源大电容')
C('C8', '100nF', '3V3', 'GND', B)
R('R1', '10k', '3V3', 'EN', B)
C('C1', '1uF', 'EN', 'GND', B, 'EN 上电延时')
R('R2', '10k', '3V3', 'IO0', B)
P('JP1', 'BOOT', 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', {'1': 'IO0', '2': 'GND'}, None, B,
  '备用：自动下载失灵时，用镊子短接这两个焊盘再上电', hand=True, sym='Jumper:SolderJumper_2_Open')
R('R7', '1k', 'LED_B', 'LEDB_A', B)
P('D2', 'WHITE', FP['LED'], {'1': 'GND', '2': 'LEDB_A'}, 'C2290', B, '状态灯 GPIO4（原蓝灯 C72041 停产，11-14 改基础库白灯）', sym='Device:LED')
# 电压检测
R('R9', '100k', 'VSW', 'VBAT_ADC', B, '电池电压/2 → GPIO35（接在开关后：关机时不漏电）')
R('R10', '100k', 'VBAT_ADC', 'GND', B)
C('C14', '100nF', 'VBAT_ADC', 'GND', B)
R('R11', '100k', 'VBUS', 'VBUS_ADC', B, '有 5V 时 GPIO39 约 3.3V；R11+R12 同时负责拔掉 5V 后把 Q1 栅极拉低')
R('R12', '200k', 'VBUS_ADC', 'GND', B)
P('J6', 'EXP', 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical',
  {'1': '3V3', '2': 'GND', '3': 'IO16', '4': 'IO17', '5': 'IO18', '6': 'IO19'}, None, B,
  '扩展焊盘，以后飞线用（不焊排针）', hand=True, sym='Connector_Generic:Conn_01x06')

# ---------------- 5. 功放 ----------------
B = 'AMP'
R('R14', '33R', 'BCLK_ESP', 'BCLK', B, 'I2S 串联电阻，靠 ESP32 放')
R('R15', '33R', 'LRC_ESP', 'LRC', B)
R('R16', '33R', 'DIN_ESP', 'DIN', B)
C('C15', '22pF', 'BCLK', 'GND', B, '预留，先不贴', dnp=True)
C('C16', '22pF', 'LRC', 'GND', B, '预留，先不贴', dnp=True)
C('C17', '22pF', 'DIN', 'GND', B, '预留，先不贴', dnp=True)
R('R13', '470k', 'AMP_EN', 'SD_MODE', B, 'GPIO21 高=左右混合单声道，低=关断')
P('U2', 'MAX98357A', 'Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm',
  {'1': 'DIN', '2': None, '3': 'GND', '4': 'SD_MODE', '5': None, '6': None, '7': 'VSW', '8': 'VSW',
   '9': 'OUTP', '10': 'OUTN', '11': 'GND', '12': None, '13': None, '14': 'LRC', '15': 'GND', '16': 'BCLK',
   '17': 'GND'}, 'C910544', B, 'GAIN 悬空 = 9dB', sym='Audio:MAX98357A')
C('C9', '22uF', 'VSW', 'GND', B, '功放电源，贴近 VDD')
C('C10', '100nF', 'VSW', 'GND', B)
P('FB1', '600R@100M', FP['FB'], {'1': 'OUTP', '2': 'SPK_P'}, 'C1002', B, '喇叭线防辐射', sym='Device:FerriteBead')
P('FB2', '600R@100M', FP['FB'], {'1': 'OUTN', '2': 'SPK_N'}, 'C1002', B, sym='Device:FerriteBead')
P('J3', 'SPK', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', {'1': 'SPK_P', '2': 'SPK_N'}, None, B,
  '喇叭 PH2.0，手焊', hand=True, sym='Connector_Generic:Conn_01x02')

def nets():
    s = set()
    for p in parts:
        for n in p['pins'].values():
            if n: s.add(n)
    return sorted(s)

if __name__ == '__main__':
    print(len(parts), 'parts;', len(nets()), 'nets')
    for n in nets():
        m = [f"{p['ref']}.{k}" for p in parts for k, v in p['pins'].items() if v == n]
        print(f'{n:10s}', ' '.join(m))
