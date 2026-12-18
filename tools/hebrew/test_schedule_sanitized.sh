#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=build/hebrew/asan
mkdir -p "$out"
objects=()
for src in payload/source/remote/*.c payload/source/{remote_stock_icons,cJSON,sha256,timezone_db}.c; do
 [[ "$src" = */remote_main.c ]] && continue
 obj="$out/$(basename "$src" .c).o"
 cc -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Ipayload/source -Ipayload/source/remote -c "$src" -o "$obj"
 objects+=("$obj")
done
cc -O1 -g -fsanitize=address,undefined -Ipayload/source -Ipayload/source/remote tests/test_theme_schedule.c "${objects[@]}" -Wl,--wrap=fb_draw_text_aa -lpthread -lm -o "$out/schedule"
mock=$(mktemp -d)
trap 'rm -rf "$mock"' EXIT
mkdir -p "$mock/data/themes/light" "$mock/data/themes/dark"
printf '{"name":"Light"}' > "$mock/data/themes/light/theme.json"
printf '{"name":"Dark"}' > "$mock/data/themes/dark/theme.json"
HARMONY_MOCK_DIR="$mock" ASAN_OPTIONS=detect_leaks=0 LD_PRELOAD="$(cc -print-file-name=libasan.so):$PWD/build/hebrew/tests/libmock_hardware.so" "$out/schedule"
