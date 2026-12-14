# Raz's v4 integration sandbox

This branch combines current upstream v4 development code with Raz's remote prototypes.
It is not an upstream release and is not the installed 3.1.2-he7.2 build.

Included:
- Upstream Hebrew/RTL, UTF-8 labels, USB-only bidi/font assets.
- Upstream day/night theme schedule.
- Reviewed icon-or-percent battery display plus a fork-only **Both** choice.
- Touch wake only (on by default): the first complete contact wakes without issuing a command.
- Key screen wake (on by default): off keeps control keys dark; Activities/Devices still wake.
- Display > Text appearance: global font size, independent list size/color, reset and Back.
  List sizes reuse the v4 theme's font (13/19/23 pixels), rather than embedding the old prototype fonts.

The Both battery option uses extra header space; Icon and Percent preserve the original slot.
The fork-only options must not be copied into upstream PR #471.

## Validation workflow

The draft integration PR targets `baseline/v4-upstream` **inside razserv2010/harmony-ng**.
Existing CI runs for pull requests and reruns on each update to its head branch. It checks
versions, WebUI/WASM, ARM remote builds, MIPS Hub builds and the firmware test suite.
This uses the upstream CI workflow unchanged and does not publish an OTA or release.

New input, appearance and battery tests run in remote test group 60. Hardware testing still
needs to check wake/touch/key holds, charging and battery drain. Passing CI does not prove
those hardware behaviors. Do not install v4 binaries with the local he7.x installer.

Keep upstream PR branches focused: test changes here first, then apply only the relevant
feature to its own PR branch. Never merge this whole integration branch into #471.
