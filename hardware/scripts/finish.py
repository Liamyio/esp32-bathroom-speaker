#!/usr/bin/python3
# 布线后处理：手工补线 + 地过孔缝合 + 重新铺铜
import sys, pcbnew, math
sys.path.insert(0, '/home/user/pcb')
from placement import KEEPOUTS, MODULE_KEEPOUT
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))

def track(pts, net, w=0.2, layer=pcbnew.F_Cu):
    n = b.FindNet(net)
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(n); b.Add(t)

# USB-C 的两个 D- 焊盘(A7/B7)在插座内侧（插座塑料底座下方）短接
j1 = b.FindFootprintByReference('J1')
P = {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in j1.Pads()}
xa, ya = P['A7']; xb, yb = P['B7']
track([(xa + 0.55, ya), (xa + 1.2, ya), (xa + 1.2, yb), (xb + 0.55, yb)], 'USB_DM')

# 两个 GND 过孔孔距太近：删掉其中一个（铺铜仍然把它们连起来）
vv = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
rm = set()
for i, a in enumerate(vv):
    for c in vv[i + 1:]:
        if a.GetNetname() == c.GetNetname() and a not in rm and c not in rm:
            if math.hypot(pcbnew.ToMM(a.GetPosition().x - c.GetPosition().x), pcbnew.ToMM(a.GetPosition().y - c.GetPosition().y)) < 0.85:
                rm.add(c)
for c in rm: b.Remove(c)
print('removed close vias', len(rm))

# 地过孔缝合
filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())
gz = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == 'GND']
fpoly = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in gz}
def inside_all(x, y, r):
    for lay, poly in fpoly.items():
        for k in range(12):
            a = k * math.pi / 6
            if not poly.Contains(V(x + r * math.cos(a), y + r * math.sin(a))):
                return False
        if not poly.Contains(V(x, y)): return False
    return True
def in_rect(x, y, R, m=0.6):
    x0, y0, x1, y1 = R
    return x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m
holes = [(76, 90), (124, 90), (76, 110), (124, 110)]
gnd = b.FindNet('GND'); placed = []
existing = [(pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
step = float(sys.argv[3]) if len(sys.argv) > 3 else 1.6
y = 87.8
while y < 113:
    x = 69.8
    while x < 131:
        ok = inside_all(x, y, 0.3 + 0.25)
        ok = ok and not any(in_rect(x, y, R) for R in KEEPOUTS) and not in_rect(x, y, MODULE_KEEPOUT)
        ok = ok and all(math.hypot(x - hx, y - hy) > 2.0 for hx, hy in holes)
        ok = ok and all(math.hypot(x - px, y - py) > step * 0.9 for px, py in placed)
        ok = ok and all(math.hypot(x - ex, y - ey) > 1.0 for ex, ey in existing)
        if ok:
            v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
            v.SetNet(gnd); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v); placed.append((x, y))
        x += 0.4
    y += 0.4
print('stitch vias', len(placed))
# 第二步：对顶层每个“孤岛”单独找位置打过孔
filler.Fill(b.Zones())
fz = [z for z in gz if z.GetLayer() == pcbnew.F_Cu][0]
bz = [z for z in gz if z.GetLayer() == pcbnew.B_Cu][0]
fp_ = fz.GetFilledPolysList(pcbnew.F_Cu); bp_ = bz.GetFilledPolysList(pcbnew.B_Cu)
extra = 0; fail = []
for i in range(fp_.OutlineCount()):
    ol = fp_.Outline(i); bb = ol.BBox()
    has = any(ol.PointInside(V(px, py)) for px, py in placed)
    if has: continue
    bx0, by0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
    bw, bh = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
    if bw < 0.8 and bh < 0.8: continue
    done = False
    yy = by0
    while yy <= by0 + bh and not done:
        xx = bx0
        while xx <= bx0 + bw and not done:
            pts = [(xx, yy)] + [(xx + 0.55 * math.cos(k * math.pi / 6), yy + 0.55 * math.sin(k * math.pi / 6)) for k in range(12)]
            if all(ol.PointInside(V(*q)) for q in pts) and all(bp_.Contains(V(*q)) for q in pts) \
               and not in_rect(xx, yy, MODULE_KEEPOUT, 0.3) and not any(in_rect(xx, yy, R, 0.3) for R in KEEPOUTS) \
               and all(math.hypot(xx - ex, yy - ey) > 0.95 for ex, ey in existing + placed):
                v = pcbnew.PCB_VIA(b); v.SetPosition(V(xx, yy)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
                v.SetNet(gnd); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v); placed.append((xx, yy)); extra += 1; done = True
            xx += 0.1
        yy += 0.1
    if not done: fail.append((round(bx0, 2), round(by0, 2), round(bw, 2), round(bh, 2)))
print('island vias', extra, 'no room:', fail)
filler.Fill(b.Zones())
b.Save(sys.argv[2])
