#!/usr/bin/python3
import sys, pcbnew
MM = pcbnew.FromMM
sys.path.insert(0, '/home/user/pcb')
from placement import OUTLINE
b = pcbnew.LoadBoard(sys.argv[1])
gnd = b.FindNet('GND')
print(pcbnew.ExportSpecctraDSN(b, sys.argv[2]))
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer); z.SetNet(gnd)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in OUTLINE: ol.Append(MM(x), MM(y))
    z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.3))
    z.SetAssignedPriority(0)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[1])
