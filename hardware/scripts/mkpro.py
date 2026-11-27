import json, sys
POWER = ['VBUS', 'BAT+', 'VSYS', 'VSW', '3V3']
AUDIO = ['OUTP', 'OUTN', 'SPK_P', 'SPK_N']
def nc(name, w, clr=0.15):
    return {"name": name, "clearance": clr, "track_width": w, "via_diameter": 0.6, "via_drill": 0.3,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
            "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
pro = {
 "board": {"design_settings": {
   "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "silk_line_width": 0.12,
                "silk_text_size_h": 0.8, "silk_text_size_v": 0.8, "silk_text_thickness": 0.12},
   "rules": {"min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.5, "min_via_annular_width": 0.1,
             "min_through_hole_diameter": 0.3, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.2,
             "min_hole_clearance": 0.25, "solder_mask_to_copper_clearance": 0.0, "min_silk_clearance": 0.0,
             "min_text_height": 0.6, "min_text_thickness": 0.1, "allow_blind_buried_vias": False, "allow_microvias": False},
   "rule_severities": {"silk_overlap": "ignore", "silk_over_copper": "ignore", "silk_edge_clearance": "ignore",
                       "lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore", "drill_out_of_range": "ignore",
                       "text_height": "ignore", "text_thickness": "ignore"},
   "track_widths": [0.0, 0.2, 0.3, 0.5], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]}},
 "net_settings": {"classes": [nc("Default", 0.2), nc("Power", 0.4), nc("Audio", 0.25), nc("Gnd", 0.3)], "meta": {"version": 3},
   "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in POWER] + [{"netclass": "Audio", "pattern": n} for n in AUDIO] + [{"netclass": "Gnd", "pattern": "GND"}]},
 "meta": {"filename": "speaker.kicad_pro", "version": 1}
}
json.dump(pro, open(sys.argv[1], 'w'), indent=2)
