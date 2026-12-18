# Raz local Harmony 3.1.2: he7.1-hc1

This branch preserves the customized stock-kernel runtime tested on the owner's Harmony 950.
It starts at upstream v3.1.2 (`47bad4c51dba1e393a7dd7fee971aafcd56013b9`).
It is a local maintenance snapshot, not a v4 port or an upstream pull request.

## Included features

- Hebrew glyphs, bidirectional text and long activity screen-button labels (he1–he3).
- List text size and colour controls (he4).
- Automatic day/night themes (he5).
- Battery percentage beside the existing status icon (he6).
- First touch wakes the display without activating a command (he7).
- Option to keep the display dark for physical control keys; Activities/Devices still wake it (he7.1).
- Hebrew device-command display and round-trip matching fix (hc1).

Battery alerts, later battery percentage calculations, enlarged icons, and the three-mode battery selector are NOT included. These belong to later local experiments and were intentionally excluded from this working baseline.

## Hebrew command fix

The device-command receiver previously replaced UTF-8 bytes with spaces. The Hub then rejected the returned command-name prefix. Keep the command bytes intact for the existing 20-byte Hub comparison and trim an incomplete final codepoint only in the copy used for drawing. No Hub runtime update or RF protocol extension is needed for hc1; the cumulative earlier he3 Hub changes remain in this snapshot.

The existing device-list name frame still carries 22 bytes, so long command labels remain shortened. The full original command is resolved by the Hub. This does not change the 16-device list limit.

## Validated distribution packages

See [local-builds/3.1.2-he7.1-hc1](local-builds/3.1.2-he7.1-hc1), including SHA256SUMS.

- `HarmonyNG-Remote-HebrewCommands-3.1.2-he7.1-hc1.zip`: upgrades only the exact known he7.1 binary.
- `HarmonyNG-Remote-Recover-he7.1-hc1.zip`: restores the customized binary after the owner's identified accidental update, accepting only SHA256 `e3a57a466c746de7fbe9beff8eaa225466a9f4898d8c3ea8c241c8320edec7b1` and kernel `2.6.37-ge384483`.

Both contain the exact same `remote_ui`, SHA256 `47d7b8168cc9ebfdaa1ebd2f6bc8e9bbbda3c124a9f8592775db1c8d8ca4e484`. They back up before activation and support `--restore`. They retain current settings. They are not universal installers and must not be used on Linux 6/v4 devices. Historical installers under tools/hebrew need their original matching packages; use the packaged installers above for this build.

After installation, Push settings from the Hub while the remote is awake. Otherwise the previously blanked command names remain in the local cache.

## Build

Extract Bootlin armv5-eabi--uclibc--stable-2017.05-toolchains-1-1 under `build/toolchains`. Run `bash tools/hebrew/build_preview.sh` from the checkout. This produces `build/hebrew/remote_ui` with version `3.1.2-he7.1-hc1`. The embedded fonts and bidi code intentionally preserve the local v3 prototype; this is not the USB-only asset architecture subsequently merged upstream.

## Tests and hardware evidence

```sh
bash tools/hebrew/test_preview.sh
bash tools/hebrew/test_commands.sh
bash tools/hebrew/test_commands_sanitized.sh
python3 tests/test_command_installer.py
```

The command test drives the real RF receive handler, retries, configuration save/reload, drawing and outgoing command frame. Actual captured frames are fed to the unmodified Hub resolver. It covers Hebrew, English, longer Hebrew names and partial 2/3/4-byte UTF-8 boundaries; the original blanked-Hebrew prefix is rejected. ASan/UBSan are enabled in the sanitized test; LeakSanitizer is disabled for the local traced runner. Existing day/night, appearance, key wake, touch settings and installer rollback checks pass locally.

On 2026-12-18 the owner confirmed recovery, Hebrew command display and switching the Home Assistant light from the physical remote. This is that narrow hardware verification, not a claim that every screen, hardware model or power scenario was retested. GitHub Actions results are reported separately by the workflow.

## Keeping this working version

An official remote system update replaces the custom runtime. Keep the backups on the PC as well as these packages. Do not overwrite this branch with v4 sources or automatically deploy an artifact to a device.
