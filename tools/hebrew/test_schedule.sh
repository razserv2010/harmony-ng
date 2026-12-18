#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=build/hebrew/tests
objects=("$out"/*.o)
cc -O1 -g -Ipayload/source -Ipayload/source/remote tests/test_theme_schedule.c "${objects[@]}" -Wl,--wrap=fb_draw_text_aa -lpthread -lm -o "$out/schedule"
mock=$(mktemp -d)
trap 'rm -rf "$mock"' EXIT
mkdir -p "$mock/data/themes/light" "$mock/data/themes/dark"
printf '{"name":"Light"}' > "$mock/data/themes/light/theme.json"
printf '{"name":"Dark"}' > "$mock/data/themes/dark/theme.json"
HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/$out/libmock_hardware.so" "$out/schedule"
cc -O1 -Ipayload/source -Ipayload/source/remote tests/test_remote_appearance.c "${objects[@]}" -Wl,--wrap=fb_draw_text_aa -lpthread -lm -o "$out/appearance"
HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/$out/libmock_hardware.so" "$out/appearance"
