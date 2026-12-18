#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/hebrew/tests
out=build/hebrew/tests
cc -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -ffunction-sections -fdata-sections \
    -Ipayload/source tests/test_remote_hebrew.c payload/source/remote/{remote_fb,remote_theme,remote_i18n}.c \
    -Wl,--gc-sections -lm -o "$out/text"
# LeakSanitizer cannot run in the ptraced executor. ASan/UBSan remain enabled.
ASAN_OPTIONS=detect_leaks=0 "$out/text"
cc -O2 -Ipayload/source tests/test_remote_i18n.c payload/source/remote/remote_i18n.c -o "$out/i18n"
"$out/i18n"
sources=()
for src in payload/source/remote/*.c; do [[ "$src" = */remote_main.c ]] || sources+=("$src"); done
# Compile common firmware sources once for the existing hardware-independent tests.
objects=()
for src in "${sources[@]}" payload/source/{remote_stock_icons,cJSON,sha256,timezone_db}.c; do
    obj="$out/$(basename "$src" .c).o"
    cc -O1 -Ipayload/source -Ipayload/source/remote -c "$src" -o "$obj"
    objects+=("$obj")
done
cc -O2 -fPIC -shared tests/mock_hardware/mock_hardware.c -ldl -o "$out/libmock_hardware.so"
for test in settings_screens key_release key_counter haptic settings_files config_limits hebrew_sync hebrew_labels; do
    extra=()
    if [[ "$test" = settings_screens ]]; then
        extra=(-Wl,--wrap=fb_draw_text_aa,--wrap=fb_fill_rect,--wrap=execute_settings_action)
    fi
    if [[ "$test" = hebrew_labels ]]; then extra=(-Wl,--wrap=fb_draw_text_aa,--wrap=resolve_button_icon,--wrap=blit_png_file); fi
    cc -O1 -Ipayload/source -Ipayload/source/remote "tests/test_remote_${test}.c" "${objects[@]}" \
        "${extra[@]}" -lpthread -lm -o "$out/$test"
    mock=$(mktemp -d)
    HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/$out/libmock_hardware.so" "$out/$test" > "$out/$test.log" 2>&1
    rm -rf "$mock"
    tail -n 1 "$out/$test.log"
done
python3 tests/test_hebrew_installer.py

python3 tests/test_long_label_installer.py
