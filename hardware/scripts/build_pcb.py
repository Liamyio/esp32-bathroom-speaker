#!/usr/bin/python3
# 生成 PCB：摆件 + 板框 + 网络 + 禁布区。布线交给 Freerouting，之后 finish_pcb.py 铺铜/DRC/出文件
import sys, pcbnew
sys.path.insert(0, '/home/user/pcb')
from netlist import parts, nets
from placement import PLACE, OUTLINE, HOLES, KEEPOUTS, BOTTOM, MODULE_KEEPOUT

FPDIR = '/usr/share/kicad/footprints'
MM = pcbnew.FromMM

board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)

# 网络
netobj = {}
for n in nets():
    ni = pcbnew.NETINFO_ITEM(board, n)
    board.Add(ni)
    netobj[n] = ni

POWER = ['GND', 'VBUS', 'BAT+', 'VSYS', 'VSW', '3V3', 'OUTP', 'OUTN', 'SPK_P', 'SPK_N']

def load_fp(libname):
    lib, name = libname.split(':')
    fp = pcbnew.FootprintLoad(f'{FPDIR}/{lib}.pretty', name)
    if fp is None:
        raise SystemExit('missing footprint ' + libname)
    return fp

for p in parts:
    fp = load_fp(p['fp'])
    fp.SetReference(p['ref'])
    fp.SetValue(p['value'])
    if p['lcsc']:
        fp.SetProperty('LCSC', p['lcsc'])
    board.Add(fp)
    x, y, rot = PLACE[p['ref']]
    if p['ref'] in BOTTOM:
        fp.Flip(fp.GetPosition(), False)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        num = pad.GetNumber()
        if num == '':
            continue
        if num not in p['pins']:
            raise SystemExit(f"{p['ref']} pad {num} not in netlist")
        n = p['pins'][num]
        if n:
            pad.SetNet(netobj[n])
    if p['dnp']:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    if p['hand']:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    # 模块自带的大禁布区（按“天线伸出板外”设计）不适合本板，换成自己画的
    if p['ref'] == 'U1':
        for z in list(fp.Zones()):
            fp.Remove(z)
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.F_SilkS, pcbnew.Dwgs_User, pcbnew.Cmts_User) and g.GetClass() != 'PCB_TEXT' and g.GetClass() != 'FP_TEXT':
                fp.Remove(g)
        # 新的外框：模块本体 18x25.5
        for lay, w in ((pcbnew.F_CrtYd, 0.05), (pcbnew.F_SilkS, 0.12)):
            r = pcbnew.FP_SHAPE(fp)
            r.SetShape(pcbnew.SHAPE_T_RECT)
            r.SetLayer(lay); r.SetWidth(MM(w))
            m = 0.25 if lay == pcbnew.F_CrtYd else 0.1
            r.SetStart0(pcbnew.VECTOR2I(MM(-9.0 - m), MM(-15.75 - m)))
            r.SetEnd0(pcbnew.VECTOR2I(MM(9.0 + m), MM(9.75 + m)))
            fp.Add(r)
        fp.SetPosition(fp.GetPosition())

# 板框（多边形）
pts = OUTLINE
for i in range(len(pts)):
    a, b = pts[i], pts[(i + 1) % len(pts)]
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(MM(0.1))
    seg.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
    seg.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    board.Add(seg)

# 固定孔
for i, (x, y) in enumerate(HOLES):
    fp = load_fp('MountingHole:MountingHole_2.2mm_M2')
    fp.SetReference(f'H{i+1}')
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    board.Add(fp)

# 禁布区（天线）
for (x0, y0, x1, y1) in KEEPOUTS:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        ol.Append(MM(x), MM(y))
    z.SetZoneName('ANTENNA_KEEPOUT')
    board.Add(z)

x0, y0, x1, y1 = MODULE_KEEPOUT
z = pcbnew.ZONE(board)
z.SetIsRuleArea(True)
z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(False)
z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
z.SetLayer(pcbnew.F_Cu)
ol = z.Outline(); ol.NewOutline()
for (x, y) in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
    ol.Append(MM(x), MM(y))
z.SetZoneName('MODULE_BELLY')
board.Add(z)

out = sys.argv[1] if len(sys.argv) > 1 else '/home/user/pcb/out/speaker.kicad_pcb'
board.Save(out)
print('saved', out)
