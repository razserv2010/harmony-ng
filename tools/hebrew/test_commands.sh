#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=build/hebrew/tests
objects=("$out"/*.o)
cc -O1 -g -Ipayload/source -Ipayload/source/remote tests/test_remote_command_utf8.c "${objects[@]}" \
 -Wl,--wrap=rf_send_frame,--wrap=fb_draw_text_aa,--wrap=resolve_button_icon -lpthread -lm -o "$out/command_utf8"
mock=$(mktemp -d)
trap 'rm -rf "$mock"' EXIT
HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/$out/libmock_hardware.so" "$out/command_utf8" "$out/command-frames.bin"
cc -O1 -g -fsanitize=address,undefined -ffunction-sections -fdata-sections -Ipayload/source \
 tests/test_hub_command_utf8.c payload/source/cJSON.c -Wl,--gc-sections -lm -lpthread -o "$out/hub_command_utf8"
ASAN_OPTIONS=detect_leaks=0 "$out/hub_command_utf8" "$out/command-frames.bin"
for test in key_screen_wake touch_wake_settings; do
 extra=(); if [[ "$test" = touch_wake_settings ]]; then extra=(-Wl,--wrap=fb_draw_text_aa); fi
 cc -O1 -Ipayload/source -Ipayload/source/remote "tests/test_${test}.c" "${objects[@]}" "${extra[@]}" -lpthread -lm -o "$out/$test"
 HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/$out/libmock_hardware.so" "$out/$test"
done
bash tools/hebrew/test_schedule.sh
