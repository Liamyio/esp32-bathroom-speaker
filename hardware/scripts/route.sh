#!/bin/bash
# 全流程：摆件 → 规则 → 铺地 → DSN → Freerouting → 导回 → DRC
set -e
cd /home/user/pcb
/usr/bin/python3 build_pcb.py out/speaker.kicad_pcb >/dev/null
python3 mkpro.py out/speaker.kicad_pro
/usr/bin/python3 prep_route.py out/speaker.kicad_pcb out/speaker.dsn >/dev/null
python3 mkpro.py out/speaker.kicad_pro
rm -f out/speaker.ses
timeout 1500 xvfb-run -a java -jar /opt/fr/freerouting.jar -de out/speaker.dsn -do out/speaker.ses -mp ${PASSES:-60} -da > out/fr.log 2>&1 || true
/usr/bin/python3 import_ses.py out/speaker.kicad_pcb out/speaker.ses out/routed.kicad_pcb
python3 mkpro.py out/routed.kicad_pro
/usr/bin/python3 drc.py out/routed.kicad_pcb /tmp/drc2.rpt
grep -A3 "^\[unconnected_items" /tmp/drc2.rpt | grep "@" | grep -v Zone | sed 's/.*: //' | sort | uniq -c
