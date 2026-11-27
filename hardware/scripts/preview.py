#!/usr/bin/python3
# 合成“像实物”的预览图：绿油 + 铜 + 焊盘 + 白丝印
import subprocess, sys
from PIL import Image, ImageOps, ImageChops
pcb, out, side = sys.argv[1], sys.argv[2], sys.argv[3]
Z = 14
def lay(l, extra=[]):
    subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--exclude-drawing-sheet', '--page-size-mode', '2', '--black-and-white',
                    '-l', l + ',Edge.Cuts', '-o', '/tmp/l.svg'] + extra + [pcb], capture_output=True)
    subprocess.run(['rsvg-convert', '-z', str(Z), '-b', 'white', '/tmp/l.svg', '-o', '/tmp/l.png'])
    return ImageOps.invert(Image.open('/tmp/l.png').convert('L'))
p = side[0].upper()
edge = lay('Edge.Cuts')
cu, mask, silk = lay(f'{p}.Cu'), lay(f'{p}.Mask'), lay(f'{p}.SilkS')
W, H = edge.size
# 板子区域：从边框填充
import numpy as np
e = np.array(edge) > 60
from scipy import ndimage
inside = ndimage.binary_fill_holes(e)
img = np.zeros((H, W, 3), np.uint8); img[:] = (250, 250, 250)
img[inside] = (18, 92, 52)
c = np.array(cu) > 100; m = np.array(mask) > 100; s = np.array(silk) > 100
img[inside & c] = (38, 128, 72)
img[m & c] = (214, 175, 80)
img[m & ~c & inside] = (170, 150, 110)
img[s & ~(m & c)] = (245, 245, 245)
img[e] = (60, 60, 60)
# 钻孔：mask 上无铜处和 NPTH
res = Image.fromarray(img)
if side.lower().startswith('b'): res = ImageOps.mirror(res)
res.save(out)
