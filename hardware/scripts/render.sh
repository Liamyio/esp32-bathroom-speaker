#!/bin/bash
# render.sh board.kicad_pcb out.png [layers]
L=${3:-F.Cu,B.Cu,F.SilkS,F.CrtYd,Edge.Cuts,F.Fab}
kicad-cli pcb export svg --exclude-drawing-sheet --page-size-mode 2 -l "$L" -o /tmp/r.svg "$1" >/dev/null 2>&1
rsvg-convert -z 12 -b white /tmp/r.svg -o "$2"
