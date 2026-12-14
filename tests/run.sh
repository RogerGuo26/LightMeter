#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -f "$tmp/meter" "$tmp/control"; rmdir "$tmp"' EXIT
compile() {
    "${CC:-cc}" -std=c99 -O2 -g -Wall -Wextra -Werror -pedantic -fsanitize=undefined \
        -fno-sanitize-recover=undefined -I"PIC Code/LightMeter.X" "$@" -lm
}
for gain in 1.0f 2.0f; do
    compile -DLIGHT_CAL_GAIN="$gain" tests/test_meter.c -o "$tmp/meter"
    "$tmp/meter"
done
for source in tests/test_control.c tests/test_i2c.c; do
    compile -Itests/fake "$source" -o "$tmp/control"
    "$tmp/control"
done
