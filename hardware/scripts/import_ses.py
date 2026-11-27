#!/usr/bin/python3
# 读 Freerouting 的 .ses，把走线和过孔加回 KiCad 板子
import sys, re, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
s = open(sys.argv[2]).read()
s = s[s.index('(network_out'):]
def P(x, y): return pcbnew.VECTOR2I(int(float(x) * 100), int(-float(y) * 100))   # 0.1um -> nm
LAY = {'F.Cu': pcbnew.F_Cu, 'B.Cu': pcbnew.B_Cu}
nt = vt = 0
for m in re.finditer(r'\(net\s+("?)(.*?)\1\s*\n(.*?)(?=\n    \(net |\n  \)\n)', s, re.S):
    name, body = m.group(2), m.group(3)
    net = b.FindNet(name)
    for w in re.finditer(r'\(path (\S+) (\d+)((?:\s+-?\d+)+)\s*\)', body):
        lay, width = w.group(1), int(w.group(2)) * 100
        c = w.group(3).split()
        pts = [P(c[i], c[i + 1]) for i in range(0, len(c), 2)]
        for a, bb in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(a); t.SetEnd(bb); t.SetWidth(width)
            t.SetLayer(LAY[lay]); t.SetNet(net); b.Add(t); nt += 1
    for v in re.finditer(r'\(via\s+"?([^"\s]+)"?\s+(-?\d+)\s+(-?\d+)', body):
        vi = pcbnew.PCB_VIA(b); vi.SetPosition(P(v.group(2), v.group(3)))
        vi.SetWidth(pcbnew.FromMM(0.6)); vi.SetDrill(pcbnew.FromMM(0.3)); vi.SetNet(net)
        vi.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(vi); vt += 1
print('tracks', nt, 'vias', vt)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[3])
