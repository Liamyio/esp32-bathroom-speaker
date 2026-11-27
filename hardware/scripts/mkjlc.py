# 生成嘉立创 BOM / CPL 和手焊清单
import csv, sys
sys.path.insert(0, '/home/user/pcb')
from netlist import parts
OUT = '/home/user/pcb/out/'
pk = {p['ref']: p for p in parts}
# KiCad -> 嘉立创 角度修正（常见经验值，下单预览里必须再核对）
FIX = {'SOT-23': 180}  # 只修最确定的一类；IC 方向在嘉立创预览里逐个核对
CHECK = {'U1', 'J1', 'D1', 'D2', 'D3', 'U2', 'U3', 'U4', 'U5', 'Q1', 'Q2', 'Q3'}
rows = []
for r in csv.DictReader(open(OUT + 'pos.csv')):
    ref = r['Ref']; p = pk[ref]
    if p['dnp'] or p['hand']:
        continue
    rot = float(r['Rot'])
    for k, v in FIX.items():
        if r['Package'].startswith(k):
            rot += v
    rows.append([ref, f"{float(r['PosX']):.3f}mm", f"{float(r['PosY']):.3f}mm", 'Top', f"{rot % 360:.0f}"])
with open(OUT + 'CPL_嘉立创坐标.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation']); w.writerows(rows)
placed = {r[0] for r in rows}
groups = {}
for p in parts:
    if p['ref'] not in placed: continue
    key = (p['value'], p['fp'].split(':')[1], p['lcsc'])
    groups.setdefault(key, []).append(p['ref'])
def nk(s):
    import re; m = re.match(r'([A-Z]+)(\d+)', s); return (m.group(1), int(m.group(2)))
with open(OUT + 'BOM_嘉立创.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC'])
    for (v, fp, l), refs in sorted(groups.items(), key=lambda kv: nk(sorted(kv[1], key=nk)[0])):
        w.writerow([v, ','.join(sorted(refs, key=nk)), fp, l or ''])
with open(OUT + '手焊和不贴清单.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['位号', '值', '封装', '立创编号', '处理方式', '说明'])
    for p in sorted(parts, key=lambda p: nk(p['ref'])):
        if p['dnp']: w.writerow([p['ref'], p['value'], p['fp'].split(':')[1], p['lcsc'] or '', '不贴（预留）', p['note']])
        elif p['hand'] or p['ref'] not in placed: w.writerow([p['ref'], p['value'], p['fp'].split(':')[1], p['lcsc'] or '', '自己手焊', p['note']])
print(len(rows), 'placed;', len(groups), 'BOM lines')
for r in rows:
    if r[0] in CHECK: print(r)
