#!/usr/bin/python3
# A4 横版装配图：第 1 页整板，第 2、3 页左右两半放大
import sys, re
sys.path.insert(0, '/home/user/pcb')
import pcbnew
from netlist import parts
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib import font_manager
from matplotlib.backends.backend_pdf import PdfPages
OUT = '/home/user/pcb/out/'
T = pcbnew.ToMM
pk = {p['ref']: p for p in parts}
nk = lambda s: (re.match(r'[A-Z]+', s).group(), int(re.search(r'\d+', s).group()))
fm = font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
fmb = font_manager.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
b = pcbnew.LoadBoard(OUT + 'speaker_v1_1.kicad_pcb')
PAL = ['#e6194b', '#3cb44b', '#4363d8', '#f58231', '#911eb4', '#00a0a0', '#9a6324', '#f032e6', '#a0a000', '#5050c0', '#469990', '#c04040', '#bfa100']
vals = []
for p in parts:
    fp = p['fp'].split(':')[1]
    if fp.startswith(('R_', 'C_', 'L_')) and not p['dnp']:
        k = (p['value'], fp.split('_')[1])
        if k not in vals: vals.append(k)
col = {k: PAL[i % len(PAL)] for i, k in enumerate(vals)}
A4 = (11.69, 8.27)

def board(ax, fs_small, fs_big, show_val):
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            ax.plot([T(d.GetStart().x), T(d.GetEnd().x)], [T(d.GetStart().y), T(d.GetEnd().y)], 'k-', lw=2)
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith('H'):
            ax.add_patch(Circle((T(fp.GetPosition().x), T(fp.GetPosition().y)), 1.1, fc='white', ec='k', lw=1.2)); continue
        p = pk[ref]; name = p['fp'].split(':')[1]
        xs, ys = [], []
        for pad in fp.Pads():
            bb = pad.GetBoundingBox(); x0, y0, w, h = T(bb.GetX()), T(bb.GetY()), T(bb.GetWidth()), T(bb.GetHeight())
            one = pad.GetNumber() in ('1', 'A1')
            ax.add_patch(Rectangle((x0, y0), w, h, fc='#111111' if one else '#c0c0c0', ec='none', zorder=2))
            xs += [x0, x0 + w]; ys += [y0, y0 + h]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        small = name.startswith(('R_', 'C_', 'L_'))
        if p['dnp']:
            ax.add_patch(Rectangle((min(xs), min(ys)), max(xs) - min(xs), max(ys) - min(ys), fc='none', ec='#888', ls='--', lw=1, zorder=3))
            ax.text(cx, cy, ref + ('\n不焊' if show_val else ''), ha='center', va='center', fontsize=fs_small * 0.85, color='#777', fontproperties=fm, zorder=5, linespacing=0.9, clip_on=True)
        elif small:
            c = col[(p['value'], name.split('_')[1])]
            ax.add_patch(Rectangle((min(xs) - 0.05, min(ys) - 0.05), max(xs) - min(xs) + 0.1, max(ys) - min(ys) + 0.1, fc=c, ec='none', alpha=0.5, zorder=3))
            txt = f"{ref}\n{p['value'].replace('@100M','')}" if show_val else ref
            ax.text(cx, cy, txt, ha='center', va='center', fontsize=fs_small, color='black', zorder=5, linespacing=0.85, fontproperties=fmb, clip_on=True)
        else:
            ax.add_patch(Rectangle((min(xs), min(ys)), max(xs) - min(xs), max(ys) - min(ys), fc='none', ec='#333', lw=1, zorder=3))
            big = ref in ('U1', 'U5', 'U3', 'J1', 'J2', 'J3', 'J6')
            txt = f"{ref}\n{p['value']}" if (show_val or big) else ref
            ax.text(cx, cy, txt, ha='center', va='center', fontsize=fs_big if big else fs_small, color='#0033aa', zorder=5, fontproperties=fmb,
                    bbox=dict(fc='white', ec='none', alpha=0.8, pad=0.2), linespacing=0.9, clip_on=True)
    ax.set_aspect('equal'); ax.axis('off')

def legend(ax, fs):
    ax.axis('off'); ax.set_xlim(0, 100); ax.set_ylim(0, 10)
    n = len(vals); per = (n + 2) // 3
    for i, k in enumerate(vals):
        refs = sorted([p['ref'] for p in parts if p['value'] == k[0] and p['fp'].split(':')[1].split('_')[1] == k[1] and not p['dnp']], key=nk)
        x = (i // per) * 33; y = 9.3 - (i % per) * (9.3 / per)
        ax.add_patch(Rectangle((x, y - 0.35), 1.6, 0.7, fc=col[k], alpha=0.5, ec='none'))
        ax.text(x + 2, y, f"{k[0]} {k[1]}：{' '.join(refs)}", fontproperties=fm, fontsize=fs, va='center')

with PdfPages(OUT + '装配图_A4横版_v1.1.pdf') as pdf:
    # 第 1 页 整板
    fig = plt.figure(figsize=A4)
    fig.text(0.03, 0.955, 'BathSpeaker v1.1 装配图 · 第 1 页 整板（元件面，约 4 倍）', fontproperties=fmb, fontsize=13)
    fig.text(0.03, 0.925, '黑色焊盘 = 1 脚（芯片圆点、二极管和 LED 的负极对准它）   同一种颜色 = 同一个值   虚线框 = 不焊   上边 = 电池侧，下边 = 天线侧，右边 = USB-C',
             fontproperties=fm, fontsize=8)
    ax = fig.add_axes([0.02, 0.24, 0.96, 0.67]); board(ax, 6.5, 11, False)
    ax.set_xlim(67.5, 132.5); ax.set_ylim(114.5, 85.5)
    fig.text(0.03, 0.215, '方向：U1 天线朝下边 · U2/U3/U4/U5 圆点对黑焊盘 · D1 横线端对黑焊盘 · D2/D3 负极(绿点)对黑焊盘 · J1 插口朝右外 · JP1 保持断开 · C15–C17 不焊', fontproperties=fmb, fontsize=8.5, color='#b00000')
    legend(fig.add_axes([0.03, 0.01, 0.94, 0.19]), 7.5)
    pdf.savefig(fig); fig.savefig(OUT + '装配图_A4_p1.png', dpi=120); plt.close(fig)
    # 第 2、3 页 半板放大
    for pg, (x0, x1, nm) in enumerate([(67.5, 112, '左半边（ESP32 和功放）'), (95, 132.5, '右半边（USB-C、充电、串口）')], 2):
        fig = plt.figure(figsize=A4)
        fig.text(0.03, 0.955, f'BathSpeaker v1.1 装配图 · 第 {pg} 页 {nm}，约 6 倍（和第 1 页有重叠）', fontproperties=fmb, fontsize=13)
        fig.text(0.03, 0.925, '黑色焊盘 = 1 脚   同一种颜色 = 同一个值   虚线框 = 不焊', fontproperties=fm, fontsize=8)
        ax = fig.add_axes([0.01, 0.02, 0.98, 0.89]); board(ax, 9, 14, True)
        ax.set_xlim(x0, x1); ax.set_ylim(114.5, 85.5)
        pdf.savefig(fig); fig.savefig(OUT + f'装配图_A4_p{pg}.png', dpi=120); plt.close(fig)
print('ok')
