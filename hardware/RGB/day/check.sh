#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="/Applications/KiCad/KiCad.app/Contents/MacOS:$PATH"
export KICAD_DOCUMENTS_HOME="${KICAD_DOCUMENTS_HOME:-/tmp/kicad_cfg/docs}"
export KICAD_CONFIG_HOME="${KICAD_CONFIG_HOME:-/tmp/kicad_cfg/cfg}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-/tmp/kicad_cfg/cfg}"
export KICAD10_3RD_PARTY_DIR="${KICAD10_3RD_PARTY_DIR:-/tmp/kicad_cfg/3rd}"
mkdir -p "$KICAD_DOCUMENTS_HOME" "$KICAD_CONFIG_HOME" "$KICAD10_3RD_PARTY_DIR"
python3 -c "import sys; sys.path.insert(0,'..'); import audit; audit.inspect('day')"
python3 ../../../firmware/rgb24/generate.py --check
kicad-cli sch erc --exit-code-violations -o erc.rpt RGB24.kicad_sch
kicad-cli pcb drc --refill-zones --all-track-errors --schematic-parity --exit-code-violations -o drc.rpt RGB24.kicad_pcb
