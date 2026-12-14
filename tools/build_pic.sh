#!/bin/sh
# Fresh Linux build using the project compile/link recipes without MPLAB IDE.
# XC8 3.10 (Free) on PATH. DFP_DIR points at the unpacked PIC18F-Q_DFP 1.30.487.
set -eu
: "${DFP_DIR:?Set DFP_DIR to the absolute unpacked device pack directory}"
test -d "$DFP_DIR/xc8"
case "${1:-production}" in
    production) flags='' ;;
    diagnostic) flags=-DMETER_DIAGNOSTICS ;;
    *) echo 'usage: build_pic.sh [production|diagnostic]' >&2; exit 2 ;;
esac
name=${1:-production}
root=$(cd "$(dirname "$0")/.." && pwd)
out="$root/build-pic/$name"
mkdir -p "$out"
stage=$(mktemp -d "$out/src.XXXXXXXX")
# No incremental dependencies in a new directory. fixDeps is MPLAB IDE-only.
project="$root/PIC Code/LightMeter.X"
cp -R "$project/nbproject" "$project/mcc_generated_files" "$project/main.c" "$project/meter.h" "$stage/"
cd "$stage"
xc8-cc --version
make -B -f nbproject/Makefile-default.mk IGNORE_LOCAL=TRUE MP_CC=xc8-cc \
    DFP_DIR="$DFP_DIR" "MKDIR=mkdir -p" FIXDEPS=true "MP_EXTRA_CC_PRE=$flags" \
    dist/default/production/LightMeter.X.production.hex
cp dist/default/production/LightMeter.X.production.hex "$out/LightMeter.$name.hex"
sha256sum "$out/LightMeter.$name.hex"
