#!/usr/bin/env python3
# 从 netlist.py 生成 KiCad 7 原理图（网络标号式：每个引脚引出一小段线 + 网络名）
import re, sys, uuid, math
sys.path.insert(0, '/home/user/pcb')
from netlist import parts

SYMDIR = '/usr/share/kicad/symbols'
G = 2.54
FONT_CN = '(font (face "Noto Sans CJK SC") (size 2 2))'

def U(): return str(uuid.uuid4())

def extract_block(s, start):
    depth = 0; i = start; instr = False
    while True:
        c = s[i]
        if instr:
            if c == '\\': i += 1
            elif c == '"': instr = False
        else:
            if c == '"': instr = True
            elif c == '(': depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0: return s[start:i + 1]
        i += 1

_libcache = {}
def lib_symbol(libid):
    lib, name = libid.split(':')
    if lib == 'custom':
        return CUSTOM[name]
    if lib not in _libcache:
        _libcache[lib] = open(f'{SYMDIR}/{lib}.kicad_sym').read()
    s = _libcache[lib]
    i = s.find(f'(symbol "{name}"')
    blk = extract_block(s, i)
    if '(extends' in blk[:200]:
        raise SystemExit('extends not supported: ' + libid)
    return blk.replace(f'(symbol "{name}"', f'(symbol "{libid}"', 1)

def pin_list(blk):
    out = []
    for m in re.finditer(r'\(pin (\w+) \w+\s+\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)\s*\(length ([-\d.]+)\)(?:\s*hide)?\s*\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S):
        out.append(dict(type=m.group(1), x=float(m.group(2)), y=float(m.group(3)), ang=int(float(m.group(4))),
                        length=float(m.group(5)), name=m.group(6), num=m.group(7)))
    return out

def custom_sym(name, w, h, left, right, bottom, top=()):
    # left/right: [(num,name,type)] from top; bottom: list
    pins = []
    y0 = h / 2 - G
    for i, (n, nm, t) in enumerate(left):
        pins.append((t, -w / 2 - G, y0 - i * G, 0, nm, n))
    for i, (n, nm, t) in enumerate(right):
        pins.append((t, w / 2 + G, y0 - i * G, 180, nm, n))
    for i, (n, nm, t) in enumerate(bottom):
        x = (i - (len(bottom) - 1) / 2) * G
        pins.append((t, x, -h / 2 - G, 90, nm, n))
    ps = ''.join(f'\n      (pin {t} line (at {x:g} {y:g} {a}) (length 2.54) (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{n}" (effects (font (size 1.27 1.27)))))'
                 for (t, x, y, a, nm, n) in pins)
    return f'''(symbol "custom:{name}" (pin_names (offset 1.016)) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 {h/2+1.27:g} 0) (effects (font (size 1.27 1.27))))
    (property "Value" "{name}" (at 0 {-h/2-5.08:g} 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
    (symbol "{name}_0_1" (rectangle (start {-w/2:g} {h/2:g}) (end {w/2:g} {-h/2:g}) (stroke (width 0.254) (type default)) (fill (type background))))
    (symbol "{name}_1_1"{ps}))'''

CUSTOM = {
    'TP4056': custom_sym('TP4056', 15.24, 12.7,
                         [('4', 'VCC', 'power_in'), ('8', 'CE', 'input'), ('2', 'PROG', 'passive'), ('1', 'TEMP', 'input')],
                         [('5', 'BAT', 'power_out'), ('7', '~{CHRG}', 'open_collector'), ('6', '~{STDBY}', 'open_collector')],
                         [('3', 'GND', 'power_in'), ('9', 'EP', 'passive')]),
    'ME6211': custom_sym('ME6211', 12.7, 7.62,
                         [('1', 'VIN', 'power_in'), ('3', 'CE', 'input')],
                         [('5', 'VOUT', 'power_out'), ('4', 'NC', 'no_connect')],
                         [('2', 'GND', 'power_in')]),
}

SYMMAP = {'Transistor_FET:AO3401A': 'Device:Q_PMOS_GSD',
          'Connector:USB_C_Receptacle_USB2.0': 'Connector:USB_C_Receptacle_USB2.0_16P'}

BLOCKS = [
    ('MCU', '④ 主控 ESP32-WROOM-32E', 'I2S：BCLK=IO26  LRC=IO25  DIN=IO27（不用 IO22/23，太靠近天线）\nLED=IO4  功放使能=IO21  电池电压=IO35  有无5V=IO39'),
    ('AMP', '⑤ 功放 MAX98357A', 'I2S 线在 ESP32 一侧串 33Ω；功放一侧预留 22pF 对地（先不贴）\nSD_MODE 经 470k 接 IO21：高=左右混合单声道，低=关断；GAIN 悬空=9dB'),
    ('USB', '① USB-C 与 USB 转串口（CH340C + 自动下载）', 'CH340C 用 3.3V 供电（V3 接 VCC），TXD 输出才是 3.3V 电平\nQ2/Q3 交叉接法：电脑用 DTR/RTS 自动拉 EN/IO0 进入下载'),
    ('CHG', '② 充电 TP4056（约 500mA）', 'R5=2.4k → 充电电流 1200/2.4k ≈ 500mA（磁吸座最大 1A）\n红灯：充电中亮，充满灭；不接 5V 不亮'),
    ('PWR', '③ 电源选择 + 开关 + 3.3V', '有 5V：经 D1 供电，Q1 关断；没 5V：Q1 导通，电池供电\n开关在充电电路之后：关机也能充电'),
]

def make():
    root = U()
    libs = {}
    insts = []   # (part, libid)
    for p in parts:
        lid = SYMMAP.get(p['sym'], p['sym'])
        if lid not in libs:
            libs[lid] = lib_symbol(lid)
        insts.append((p, lid))
    # PWR_FLAG
    libs['power:PWR_FLAG'] = lib_symbol('power:PWR_FLAG')

    out_items = []
    BW = 185.42
    def layout(bkey, title, note, ox, oy):
        items = []
        bparts = [(p, lid) for (p, lid) in insts if p['block'] == bkey]
        cx = ox + 5.08; cy = oy + 12.7; rowh = 0
        for (p, lid) in bparts:
            pins = pin_list(libs[lid])
            xs = [q['x'] for q in pins]; ys = [q['y'] for q in pins]
            def lab(side):
                L = [len(p['pins'].get(q['num']) or '') for q in pins if
                     (side == 'L' and q['ang'] == 0) or (side == 'R' and q['ang'] == 180)]
                return (max(L) * 1.1 + 6) if L else 3
            lw, rw = lab('L'), lab('R')
            minx, maxx = min(xs), max(xs); miny, maxy = min(ys), max(ys)
            vtop = max([len(p['pins'].get(q['num']) or '') for q in pins if q['ang'] == 270] or [0])
            vbot = max([len(p['pins'].get(q['num']) or '') for q in pins if q['ang'] == 90] or [0])
            tsp = (vtop * 1.1 + 4) if vtop else 4
            bsp = (vbot * 1.1 + 4) if vbot else 4
            w = (maxx - minx) + lw + rw + 8
            h = (maxy - miny) + tsp + bsp + 6
            if cx + w > ox + BW and cx > ox + 6:
                cx = ox + 5.08; cy += rowh; rowh = 0
            sx = round((cx + lw - minx) / 1.27) * 1.27
            sy = round((cy + maxy + tsp) / 1.27) * 1.27
            place_symbol(items, root, p, lid, pins, sx, sy)
            cx += w; rowh = max(rowh, h)
        nl = len(note.split('\n'))
        bh = cy + rowh - oy + 6 + nl * 4.5
        items.append(f'(rectangle (start {ox:.2f} {oy:.2f}) (end {ox+BW:.2f} {oy+bh:.2f}) (stroke (width 0.3) (type dash) (color 0 0 194 1)) (fill (type none)) (uuid {U()}))')
        items.append(f'(text "{title}" (at {ox+2:.2f} {oy+7:.2f} 0) (effects (font (face "Noto Sans CJK SC") (size 3 3) bold) (justify left bottom)) (uuid {U()}))')
        for k, line in enumerate(note.split('\n')):
            items.append(f'(text "{line}" (at {ox+2:.2f} {oy+bh-3-(nl-1-k)*4.5:.2f} 0) (effects {FONT_CN} (justify left bottom)) (uuid {U()}))')
        return items, bh
    H = {k: layout(k, t, n, 0, 0)[1] for (k, t, n) in BLOCKS}
    cols = [['MCU', 'USB'], ['AMP', 'CHG', 'PWR']]
    tallest = max(sum(H[k] + 5.08 for k in c) for c in cols)
    global PAPER
    PAPER = 'A3' if tallest < 255 else 'A2'
    for ci, c in enumerate(cols):
        oy = 12.7
        for k in c:
            t, n = [(t, n) for (kk, t, n) in BLOCKS if kk == k][0]
            ox = 12.7 + ci * (BW + 7.62)
            its, bh = layout(k, t, n, ox, oy)
            out_items += its
            oy = round((oy + bh + 5.08) / 1.27) * 1.27
    global FLAGY
    FLAGY = oy
    # PWR_FLAG
    libs['power:PWR_FLAG'] = lib_symbol('power:PWR_FLAG')

    # PWR_FLAG
    flg = 1
    fx = 12.7 + BW + 7.62 + 5.08
    for net in ['GND', 'VBUS', 'BAT+', 'VSYS', 'VSW']:
        x, y = fx, FLAGY + 5.08
        ref = f'#FLG0{flg}'; flg += 1
        out_items.append(sym_text(root, 'power:PWR_FLAG', ref, 'PWR_FLAG', x, y, ['1'], extra=''))
        out_items.append(f'(text "PWR_FLAG：告诉 ERC 这些网络有电源来源" (at {12.7 + BW + 7.62:.2f} {FLAGY + 1.27:.2f} 0) (effects (font (face "Noto Sans CJK SC") (size 1.6 1.6)) (justify left bottom)) (uuid {U()}))') if net == 'GND' else None
        out_items.append(wire(x, y, x, y + G))
        out_items.append(label(net, x, y + G, 270))
        fx += 15.24
    return root, libs, out_items

def wire(x1, y1, x2, y2):
    return f'(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid {U()}))'

def label(net, x, y, ang):
    just = {0: 'left bottom', 180: 'right bottom', 90: 'left bottom', 270: 'right bottom'}[ang]
    return f'(label "{net}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {U()}))'

def sym_text(root, lid, ref, val, x, y, pinnums, extra='', props=()):
    ps = ''.join(f'\n    (pin "{n}" (uuid {U()}))' for n in pinnums)
    hidden = ref.startswith('#')
    pr = ''.join(f'\n    (property "{k}" "{v}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide))' for k, v in props)
    return f'''(symbol (lib_id "{lid}") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom {'no' if hidden else 'yes'}) (on_board {'no' if hidden else 'yes'}) {extra}(uuid {U()})
    (property "Reference" "{ref}" (at {x+3:.2f} {y-6:.2f} 0) (effects (font (size 1.27 1.27)){' hide' if hidden else ''}))
    (property "Value" "{val}" (at {x+3:.2f} {y+6:.2f} 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.27 1.27)) hide)){pr}{ps}
    (instances (project "speaker" (path "/{root}" (reference "{ref}") (unit 1)))))'''

def place_symbol(items, root, p, lid, pins, sx, sy):
    props = [('Footprint_', p['fp'])]
    if p['lcsc']: props.append(('LCSC', p['lcsc']))
    if p['note']: props.append(('说明', p['note']))
    dnp = '(dnp yes) ' if p['dnp'] else ''
    # 文本位置：值放在元件右下方
    xs = [q['x'] for q in pins]; ys = [q['y'] for q in pins]
    txt = sym_text(root, lid, p['ref'], p['value'], sx, sy, sorted({q['num'] for q in pins}), extra=dnp, props=props)
    txt = txt.replace('(property "Footprint_"', '(property "Footprint"', 1).replace(
        f'(property "Footprint" "" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n', '', 1)
    # 引用/值位置：放在符号外框右上方
    top = sy - max(ys) - 1.5
    txt = re.sub(r'\(property "Reference" "([^"]*)" \(at [-\d.]+ [-\d.]+ 0\)',
                 lambda m: f'(property "Reference" "{m.group(1)}" (at {sx + max(xs) + 1.5:.2f} {top:.2f} 0)', txt, count=1)
    txt = re.sub(r'\(property "Value" "([^"]*)" \(at [-\d.]+ [-\d.]+ 0\)',
                 lambda m: f'(property "Value" "{m.group(1)}" (at {sx + max(xs) + 1.5:.2f} {top + 2.2:.2f} 0)', txt, count=1)
    items.append(txt)
    done = set()
    for q in pins:
        px, py = sx + q['x'], sy - q['y']
        key = (round(px, 2), round(py, 2))
        net = p['pins'].get(q['num'])
        if key in done: continue
        done.add(key)
        if q['type'] == 'no_connect' or net is None:
            if net is None:
                items.append(f'(no_connect (at {px:.2f} {py:.2f}) (uuid {U()}))')
            continue
        d = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[q['ang']]
        ex, ey = px + d[0] * G, py + d[1] * G
        items.append(wire(px, py, ex, ey))
        ang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[d]
        items.append(label(net, ex, ey, ang))

if __name__ == '__main__':
    root, libs, items = make()
    body = '\n  '.join(items)
    lib = '\n    '.join(libs.values())
    sch = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid {root})
  (paper "{PAPER}")
  (title_block (title "浴室蓝牙音响 主板 v1") (date "2026-11-13") (rev "1.0") (comment 1 "ESP32-WROOM-32E + MAX98357A + TP4056 + CH340C"))
  (lib_symbols
    {lib}
  )
  {body}
  (sheet_instances (path "/" (page "1")))
)
'''
    out = sys.argv[1] if len(sys.argv) > 1 else '/home/user/pcb/out/speaker.kicad_sch'
    open(out, 'w').write(sch)
    print('wrote', out)
