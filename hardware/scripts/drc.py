#!/usr/bin/python3
import sys, pcbnew, re, collections
b = pcbnew.LoadBoard(sys.argv[1])
rep = sys.argv[2] if len(sys.argv) > 2 else '/tmp/drc.rpt'
pcbnew.WriteDRCReport(b, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
txt = open(rep).read()
cnt = collections.Counter(re.findall(r'^\[(\w+)\]', txt, re.M))
print(cnt)
if '-v' in sys.argv:
    print(txt[:int(sys.argv[-1]) if sys.argv[-1].isdigit() else 6000])
