import pcbnew
MM = pcbnew.FromMM
b = pcbnew.LoadBoard('/home/user/pcb/out/speaker_v1_1.kicad_pcb')
def line(x0,y0,x1,y1,w=0.2):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Cmts_User)
    s.SetWidth(MM(w)); s.SetStart(pcbnew.VECTOR2I(MM(x0),MM(y0))); s.SetEnd(pcbnew.VECTOR2I(MM(x1),MM(y1))); b.Add(s)
def text(t,x,y,h=1.5):
    s = pcbnew.PCB_TEXT(b); s.SetText(t); s.SetLayer(pcbnew.Cmts_User)
    s.SetPosition(pcbnew.VECTOR2I(MM(x),MM(y))); s.SetTextSize(pcbnew.VECTOR2I(MM(h),MM(h))); s.SetTextThickness(MM(h*0.15))
    s.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT); b.Add(s)
# 50 mm 比例尺
y = 122
line(69, y, 119, y)
for i in range(0, 51, 10): line(69+i, y-1, 69+i, y+1)
text('50 mm scale bar: measure with a ruler, must be exactly 50 mm', 69, y+3, 1.4)
# 外框尺寸
text('Board v1.1  62 x 26 mm, holes M2 (48 x 20 mm)', 69, 80, 1.4)
text('View from COMPONENT side.  Battery side = top,  case bottom = bottom', 69, 82.5, 1.4)
text('Button side (right)  /  Pogo side (left).  ESP32 antenna overhangs bottom edge 0.75 mm', 69, 85, 1.2)
# 前壳底部两个 M3 螺母柱（直径 8）的位置，供比对
for cx in (67.5, 132.5):
    c = pcbnew.PCB_SHAPE(b); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetLayer(pcbnew.Cmts_User); c.SetWidth(MM(0.15))
    c.SetCenter(pcbnew.VECTOR2I(MM(cx), MM(115.5))); c.SetEnd(pcbnew.VECTOR2I(MM(cx + 4), MM(115.5))); b.Add(c)
text('M3 boss', 134, 119, 1.0)
b.Save('/tmp/print.kicad_pcb')
