#!/bin/sh
set -e
O=/w/build/out; rm -rf $O; mkdir -p $O/gerbers $O/renders
cd /w/kicad
kicad-cli sch export pdf -o $O/gripper_pcb_schematic.pdf gripper_pcb.kicad_sch >/dev/null
kicad-cli sch export svg -o $O/renders gripper_pcb.kicad_sch >/dev/null
kicad-cli sch export bom --fields 'Reference,Value,Footprint,${QUANTITY},${DNP}' --labels 'Refs,Value,Footprint,Qty,DNP' --group-by 'Value,Footprint' -o $O/gripper_pcb_bom.csv gripper_pcb.kicad_sch >/dev/null
kicad-cli pcb export gerbers -l F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts --subtract-soldermask -o $O/gerbers/ gripper_pcb.kicad_pcb >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o $O/gerbers/ gripper_pcb.kicad_pcb >/dev/null
kicad-cli pcb export svg -l F.Cu,F.Silkscreen,F.Mask,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet -o $O/renders/pcb_top.svg gripper_pcb.kicad_pcb >/dev/null
kicad-cli pcb export svg -l B.Cu,B.Silkscreen,Edge.Cuts --mirror --mode-single --fit-page-to-board --exclude-drawing-sheet -o $O/renders/pcb_bottom.svg gripper_pcb.kicad_pcb >/dev/null
kicad-cli pcb export pdf -l F.Cu,F.Silkscreen,Edge.Cuts --mode-single -o $O/gripper_pcb_layout_top.pdf gripper_pcb.kicad_pcb >/dev/null
kicad-cli pcb render --side top --quality high --width 1600 --height 1100 --zoom 1.0 -o $O/renders/pcb_3d_top.png gripper_pcb.kicad_pcb >/dev/null 2>&1 || echo "3d render failed"
kicad-cli pcb render --side bottom --quality high --width 1600 --height 1100 -o $O/renders/pcb_3d_bottom.png gripper_pcb.kicad_pcb >/dev/null 2>&1 || true
cd $O/gerbers && ls
