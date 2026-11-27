#!/usr/bin/python3
# v1.1：把下角两个缺口扩大（上 1mm、内 0.5mm），给前壳 M3 螺母柱留约 2mm
import pcbnew
MM=pcbnew.FromMM; T=pcbnew.ToMM
b=pcbnew.LoadBoard('/home/user/pcb/out/speaker_v1.kicad_pcb')
def mp(p):
    x,y=round(T(p.x),3),round(T(p.y),3)
    if y==110.5: y=109.5
    if x==127: x=126.5
    if x==73: x=73.5
    return pcbnew.VECTOR2I(MM(x),MM(y))
ne=0
for d in b.GetDrawings():
    if d.GetLayer()==pcbnew.Edge_Cuts:
        d.SetStart(mp(d.GetStart())); d.SetEnd(mp(d.GetEnd())); ne+=1
    elif d.GetClass()=='PCB_TEXT' and 'v1.0' in d.GetText(): d.SetText(d.GetText().replace('v1.0','v1.1')); print('ver text')
print('edges',ne)
rm=[]
for t in b.Tracks():
    p=t.GetPosition() if t.GetClass()=='PCB_VIA' else t.GetStart()
    x,y=T(p.x),T(p.y)
    if y>108.85 and (x<73.95 or x>126.05): rm.append(t); print('remove',t.GetClass(),t.GetNetname(),x,y)
for t in rm: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save('/home/user/pcb/out/speaker_v1_1.kicad_pcb')
