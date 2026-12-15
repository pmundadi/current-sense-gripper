#!/bin/sh
mkdir -p /w/build
# Full pipeline inside the KiCad 9 container
cd /w/src && python3 make_lib.py && python3 make_sch.py
cd /w/kicad && kicad-cli sch erc --severity-all -o /w/build/erc.rpt gripper_pcb.kicad_sch | tail -1
kicad-cli sch export netlist --format kicadsexpr -o /w/build/gripper_pcb.net gripper_pcb.kicad_sch >/dev/null
cd /w/src && python3 make_pcb.py
cd /w/kicad && kicad-cli pcb drc --schematic-parity --severity-all -o /w/build/drc.rpt gripper_pcb.kicad_pcb | tail -3
