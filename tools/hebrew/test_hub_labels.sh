#!/bin/bash
set -e
cd "$(dirname "$0")/../.."
cc -O1 -include sys/stat.h -include time.h -Dmain=hub_rf_main -Ipayload/source -o build/hebrew/tests/hub_labels tests/test_rf_push_hebrew_labels.c payload/source/rf_state.c payload/source/rf_spi.c payload/source/rf_keymap.c payload/source/rf_ota.c payload/source/rf_sync.c payload/source/rf_pairing.c payload/source/rf_config_push.c payload/source/rf_button_list.c payload/source/rf_push_queue.c payload/source/rf_help.c payload/source/rf_api.c payload/source/rf_main.c payload/source/remote_stock_icons.c payload/source/custom_icon_registry.c payload/source/icon_pack.c payload/source/timezone_db.c payload/source/sha256.c payload/source/ota_verify.c payload/source/tweetnacl.c payload/source/cJSON.c -lpthread -lm
mock=$(mktemp -d)
mkdir -p "$mock/data/harmony/config"
HARMONY_MOCK_DIR="$mock" LD_PRELOAD="$PWD/build/hebrew/tests/libmock_hardware.so" build/hebrew/tests/hub_labels
rm -rf "$mock"
