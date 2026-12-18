#!/bin/bash
# Run from an unmodified v3.1.2 checkout with these source changes applied.
set -euo pipefail
cd "$(dirname "$0")/../.."
compiler=build/toolchains/armv5-eabi--uclibc--stable/bin/arm-buildroot-linux-uclibcgnueabi-gcc
if [[ ! -x "$compiler" ]]; then
    echo 'Extract the Bootlin armv5-eabi--uclibc--stable-2017.05-toolchains-1-1 toolchain into build/toolchains first.' >&2
    exit 1
fi
mkdir -p build/hebrew
"$compiler" -static -Os -s -Wall '-DHARMONY_REMOTE_VERSION="3.1.2-he7.1-hc1"' \
    -Ipayload/source -Ipayload/source/remote payload/source/remote/*.c \
    payload/source/{remote_stock_icons,mfg_id,timezone_db,cJSON,sha256,uclibc_static_locks}.c \
    -o build/hebrew/remote_ui -lpthread -lm
sha256sum build/hebrew/remote_ui
