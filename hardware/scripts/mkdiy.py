#!/usr/bin/python3
# 全手焊用：采购清单 + 带元件值的装配图
import sys, csv, collections
sys.path.insert(0, '/home/user/pcb')
import pcbnew
from netlist import parts
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle
from matplotlib import font_manager
OUT = '/home/user/pcb/out/'
T = pcbnew.ToMM
pk = {p['ref']: p for p in parts}
import re
nk = lambda s: (re.match(r'[A-Z]+', s).group(), int(re.search(r'\d+', s).group()))

# ---------- 采购清单 ----------
NAME = {'J1': 'USB-C 母座 16P 卧贴', 'U5': 'CH340C USB转串口 SOP-16', 'U3': 'TP4056 充电芯片 ESOP-8', 'U4': 'ME6211C33 3.3V 稳压 SOT-23-5',
        'U1': 'ESP32-WROOM-32E-N4 模块', 'U2': 'MAX98357A 功放 TQFN-16', 'Q1': 'AO3401A P-MOS SOT-23', 'Q2': 'S8050 三极管 SOT-23',
        'D1': 'B5819W 肖特基 SOD-123', 'D2': '0603 白灯 KT-0603W', 'D3': '0603 红灯 KT-0603R', 'FB1': '0603 磁珠 600Ω@100MHz'}
def buy_qty(fp, n, ref):
    if ref == 'U1': return n * 2, '贵，不多买'
    if ref == 'U2': return n * 2 + 2, '热风枪焊，容易失败，多备 2 颗'
    if fp.startswith(('R_', 'C_0402')): return max(20, n * 2 * 3), '很小容易弹飞；商城可能要按 50 或 100 颗起买'
    if fp.startswith(('C_', 'L_', 'LED')): return max(10, n * 2 * 2), ''
    return n * 2 + 2, ''
g = collections.OrderedDict()
for p in parts:
    if p['hand']: continue
    g.setdefault((p['value'], p['fp'].split(':')[1], p['lcsc']), []).append(p['ref'])
rows = []
for (v, fp, l), refs in g.items():
    refs = sorted(refs, key=nk); dnp = pk[refs[0]]['dnp']
    q, note = buy_qty(fp, len(refs), refs[0])
    if dnp: q, note = 0, '预留位，先不焊，可以不买'
    desc = NAME.get(refs[0]) or f"{v} {fp.split('_')[1] if '_' in fp else fp} {'电阻' if fp.startswith('R_') else '电容'}"
    rows.append([desc, v, fp, l, ' '.join(refs), len(refs), len(refs) * 2, q, note])
rows.sort(key=lambda r: nk(r[4].split()[0]))
HAND = [['PH2.0 2P 卧式直插座（S2B-PH-K 或兼容）', 'BAT / SPK', '', '', 'J2 J3', 2, 4, 5, '搜“PH2.0 2P 弯针 直插”。手上已有就不用买'],
        ['导线（按钮、磁吸座用）', '', '', '', 'J4 J5', 2, 4, 0, '直接把线焊到焊盘上，不需要买座子'],
        ['2.54 排针 1x6（可选）', 'EXP', '', '', 'J6', 1, 2, 0, '扩展焊盘，暂时不焊'],
        ['焊锡膏（有铅 Sn63Pb37 或中温无铅）', '', '', '', '', '', '', 1, '实验室有就不用买'],
        ['助焊剂（免洗，笔或针筒）', '', '', '', '', '', '', 1, '实验室有就不用买']]
with open(OUT + '采购清单_全手焊.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['元件', '值', '封装', '立创商城编号', '位号', '每板用量', '两块板用量', '建议购买量', '备注'])
    w.writerows(rows); w.writerows(HAND)
print(len(rows), 'lines')

# ---------- 装配图 ----------
fm = font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
b = pcbnew.LoadBoard(OUT + 'speaker_v1_1.kicad_pcb')
PAL = ['#e6194b', '#3cb44b', '#4363d8', '#f58231', '#911eb4', '#008080', '#9a6324', '#f032e6', '#808000', '#000075', '#469990', '#800000', '#bfa100']
vals = []
for p in parts:
    fp = p['fp'].split(':')[1]
    if fp.startswith(('R_', 'C_', 'L_')) and not p['dnp']:
        k = (p['value'], fp.split('_')[1])
        if k not in vals: vals.append(k)
col = {k: PAL[i % len(PAL)] for i, k in enumerate(vals)}
fig = plt.figure(figsize=(23.4, 16.5))   # A2 横向
ax = fig.add_axes([0.02, 0.36, 0.96, 0.60]); ax.set_aspect('equal')
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        ax.plot([T(d.GetStart().x), T(d.GetEnd().x)], [T(d.GetStart().y), T(d.GetEnd().y)], 'k-', lw=1.5)
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref.startswith('H'):
        ax.add_patch(Circle((T(fp.GetPosition().x), T(fp.GetPosition().y)), 1.1, fc='white', ec='k')); continue
    p = pk[ref]; name = p['fp'].split(':')[1]
    xs, ys = [], []
    for pad in fp.Pads():
        bb = pad.GetBoundingBox(); x0, y0, w, h = T(bb.GetX()), T(bb.GetY()), T(bb.GetWidth()), T(bb.GetHeight())
        one = pad.GetNumber() in ('1', 'A1')
        ax.add_patch(Rectangle((x0, y0), w, h, fc='#222222' if one else '#c8c8c8', ec='none', zorder=2))
        xs += [x0, x0 + w]; ys += [y0, y0 + h]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    small = name.startswith(('R_', 'C_', 'L_'))
    if p['dnp']:
        ax.add_patch(Rectangle((min(xs), min(ys)), max(xs) - min(xs), max(ys) - min(ys), fc='none', ec='#999999', ls='--', lw=0.8, zorder=3))
        ax.text(cx, cy, ref + '\n不焊', ha='center', va='center', fontsize=4.2, color='#777777', fontproperties=fm, zorder=5)
    elif small:
        c = col[(p['value'], name.split('_')[1])]
        ax.add_patch(Rectangle((min(xs) - 0.05, min(ys) - 0.05), max(xs) - min(xs) + 0.1, max(ys) - min(ys) + 0.1, fc=c, ec='none', alpha=0.55, zorder=3))
        ax.text(cx, cy, f"{ref}\n{p['value'].replace('@100M','')}", ha='center', va='center', fontsize=4.6 if '0402' in name else 5.5, color='black', fontweight='bold', zorder=5, linespacing=0.9)
    else:
        ax.add_patch(Rectangle((min(xs), min(ys)), max(xs) - min(xs), max(ys) - min(ys), fc='none', ec='#333333', lw=0.8, zorder=3))
        big = ref in ('U1', 'U5', 'U3', 'J1', 'J2', 'J3', 'J6')
        ax.text(cx, cy, f"{ref}\n{p['value']}", ha='center', va='center', fontsize=9 if big else 5, color='#0033aa', fontweight='bold', zorder=5, fontproperties=fm,
                bbox=dict(fc='white', ec='none', alpha=0.75, pad=0.3))
ax.set_xlim(67.5, 132.5); ax.set_ylim(114.5, 85.5); ax.axis('off')
ax.set_title('BathSpeaker v1.1 装配图（元件面，放大约 9 倍）   黑色焊盘 = 1 脚   同一种颜色 = 同一个值', fontproperties=fm, fontsize=17)
# 图例和注意事项
ax2 = fig.add_axes([0.02, 0.02, 0.96, 0.32]); ax2.axis('off'); ax2.set_xlim(0, 100); ax2.set_ylim(0, 32)
ax2.text(0, 30.5, '阻容值对照（括号里是数量和位号）', fontproperties=fm, fontsize=14, fontweight='bold')
for i, k in enumerate(vals):
    refs = sorted([p['ref'] for p in parts if p['value'] == k[0] and p['fp'].split(':')[1].split('_')[1] == k[1] and not p['dnp']], key=nk)
    y = 28 - i * 2.05
    ax2.add_patch(Rectangle((0, y - 0.6), 2.2, 1.3, fc=col[k], alpha=0.55, ec='none'))
    ax2.text(3, y, f"{k[0]}  {k[1]}  （{len(refs)} 颗：{' '.join(refs)}）", fontproperties=fm, fontsize=11, va='center')
notes = ['有方向的元件（放之前逐个确认）：',
         '· U1 ESP32：天线朝板子下边（有两个缺口的那条边），天线会伸出板边一点',
         '· U2 MAX98357A：芯片上的圆点对准黑色焊盘（1 脚）那个角',
         '· U3 TP4056、U5 CH340C、U4 ME6211：圆点或缺口对准黑色焊盘',
         '· D1 B5819W：有横线的一端（负极）对准黑色焊盘',
         '· D2 白灯、D3 红灯：负极对准黑色焊盘。用万用表二极管档点亮它，黑表笔那端就是负极',
         '· Q1、Q2、Q3：三个脚，放不反',
         '· J1 USB-C：插口朝板子右边缘外面',
         '· 电阻、电容、磁珠没有方向',
         '',
         'C15、C16、C17（虚线框）是预留位，不要焊。',
         'JP1 是两个焊盘的跳线，保持断开，不要用锡连上。',
         '0402 的电阻上没有印字或印得很小，电容完全没有字：一次只拆一种料的包装，焊完再拆下一种。']
for i, s in enumerate(notes):
    ax2.text(52, 30.5 - i * 2.2, s, fontproperties=fm, fontsize=12 if i else 14, fontweight='bold' if i == 0 else 'normal', va='center')
fig.savefig(OUT + '装配图_v1.1.pdf'); fig.savefig(OUT + '装配图_v1.1.png', dpi=110)
