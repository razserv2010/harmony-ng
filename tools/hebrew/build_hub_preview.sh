#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
compiler=build/toolchains/mips32--uclibc--stable/bin/mips-buildroot-linux-uclibc-gcc
mkdir -p build/hebrew
"$compiler" -Wall -Os -flto -static -s -DNDEBUG -ffunction-sections -fdata-sections -Wl,--gc-sections -Ipayload/source -o build/hebrew/hub_rf payload/source/rf_state.c payload/source/rf_spi.c payload/source/rf_keymap.c payload/source/rf_ota.c payload/source/rf_sync.c payload/source/rf_pairing.c payload/source/rf_config_push.c payload/source/rf_button_list.c payload/source/rf_push_queue.c payload/source/rf_help.c payload/source/rf_api.c payload/source/rf_main.c payload/source/remote_stock_icons.c payload/source/custom_icon_registry.c payload/source/icon_pack.c payload/source/timezone_db.c payload/source/sha256.c payload/source/ota_verify.c payload/source/tweetnacl.c payload/source/cJSON.c payload/source/uclibc_static_locks.c -lpthread -lm
sha256sum build/hebrew/hub_rf
