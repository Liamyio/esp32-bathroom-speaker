#!/usr/bin/python3
# 丝印整理：小阻容不印位号；插座标正负极；背面写板名
import sys, pcbnew
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
SMALL = ('R_0402', 'C_0402', 'R_0603', 'C_0603', 'L_0603', 'LED_0603', 'C_0805')
for fp in b.GetFootprints():
    ref = fp.Reference()
    name = fp.GetFPID().GetLibItemName().wx_str() if hasattr(fp.GetFPID().GetLibItemName(), 'wx_str') else str(fp.GetFPID().GetLibItemName())
    if fp.GetReference().startswith('H') or any(name.startswith(s) for s in SMALL) or fp.GetReference() in ('JP1', 'Q1', 'Q2', 'Q3', 'D1', 'U4'):
        ref.SetVisible(False)
    else:
        ref.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); ref.SetTextThickness(MM(0.12))
    fp.Value().SetVisible(False)
# 位号放到合适的位置
POS = {'U1': (87.75, 103.0), 'U2': (103.0, 101.2), 'U3': (111.4, 104.3), 'U5': (114.5, 96.6),
       'J1': (127.6, 106.4), 'J2': (117.5, 91.5), 'J3': (108.0, 91.5), 'J4': (118.2, 109.5),
       'J5': (72.3, 103.2), 'J6': (71.0, 87.9)}
for fp in b.GetFootprints():
    r = fp.GetReference()
    if r in POS:
        fp.Reference().SetPosition(pcbnew.VECTOR2I(MM(POS[r][0]), MM(POS[r][1])))
        fp.Reference().SetTextAngleDegrees(0)
def text(s, x, y, size=0.8, layer=pcbnew.F_SilkS, mirror=False, angle=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(max(0.12, size * 0.15)))
    t.SetLayer(layer); t.SetMirrored(mirror); t.SetTextAngleDegrees(angle); b.Add(t)
text('BAT', 116.5, 89.0); text('+', 117.5, 95.2, 1.0); text('-', 115.5, 95.2, 1.0)
text('SPK', 107.0, 89.0); text('+', 108.0, 95.2, 1.0); text('-', 106.0, 95.2, 1.0)
text('SW', 114.6, 111.3, 0.8)
text('+', 72.5, 105.2, 1.0); text('-', 72.5, 107.74, 1.0); text('POGO', 71.0, 109.6, 0.6)
text('BOOT', 100.0, 89.7, 0.5)
text('USB', 129.3, 106.6, 0.7)
# 背面
BS = pcbnew.B_SilkS
text('BathSpeaker v1.0', 100, 103.5, 1.2, BS, True)
text('2026-11', 100, 105.5, 0.9, BS, True)
text('JLCJLCJLCJLC', 112, 108.6, 0.8, BS, True)
for k, s in enumerate(['3V3', 'GND', 'IO16', 'IO17', 'IO18', 'IO19']):
    text(s, 73.4 - 0.0, 88.85 + 2.54 * k, 0.7, BS, True)
text('VBUS', 73.6, 105.2, 0.7, BS, True); text('GND', 73.6, 107.74, 0.7, BS, True)
text('ANTENNA KEEP OUT', 86.5, 111.5, 0.8, BS, True)
b.Save(sys.argv[2])
