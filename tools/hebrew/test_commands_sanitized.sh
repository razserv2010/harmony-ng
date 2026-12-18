#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=build/hebrew/command-asan
mkdir -p "$out"
objects=()
for src in payload/source/remote/*.c payload/source/{remote_stock_icons,cJSON,sha256,timezone_db}.c; do
 [[ "$src" = */remote_main.c ]] && continue
 obj="$out/$(basename "$src" .c).o"
 cc -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Ipayload/source -Ipayload/source/remote -c "$src" -o "$obj"
 objects+=("$obj")
done
cc -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Ipayload/source -Ipayload/source/remote \
 tests/test_remote_command_utf8.c "${objects[@]}" -Wl,--wrap=rf_send_frame,--wrap=fb_draw_text_aa,--wrap=resolve_button_icon -lpthread -lm -o "$out/command_utf8"
mock=$(mktemp -d)
trap 'rm -rf "$mock"' EXIT
ASAN_OPTIONS=detect_leaks=0 HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$(cc -print-file-name=libasan.so):$PWD/build/hebrew/tests/libmock_hardware.so" "$out/command_utf8" "$out/frames.bin"
ASAN_OPTIONS=detect_leaks=0 build/hebrew/tests/hub_command_utf8 "$out/frames.bin"
