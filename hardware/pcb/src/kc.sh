#!/bin/sh
# Run a command inside the official KiCad 9 Docker image, with hardware/pcb mounted at /w.
# Example (from hardware/pcb):  sh src/kc.sh 'sh /w/src/build.sh && sh /w/src/export.sh'
HERE=$(cd "$(dirname "$0")/.." && pwd)
docker run --rm -v "$HERE":/w -w /w kicad/kicad:9.0 sh -c '
mkdir -p ~/.config/kicad/9.0 && cp -n /usr/share/kicad/template/sym-lib-table /usr/share/kicad/template/fp-lib-table ~/.config/kicad/9.0/ 2>/dev/null
'"$*"
