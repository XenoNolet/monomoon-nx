# MONOMOON — Nintendo Switch homebrew port

An unofficial Nintendo Switch homebrew packaging of **MONOMOON** using the Godot 4.7.2 Switch runtime. It contains **no game data**. To play, you must own MONOMOON and supply your own legally obtained `MONOMOON.pck`.

> This is an unofficial community project, unaffiliated with MONOMOON's creators or publishers.

## Features

- Godot 4.7.2 Switch runtime (bavvswitch v0.4.5-dev)
- Vulkan Mobile renderer, configured for smooth 60 FPS
- External game pack: game content is never embedded in or distributed with the NRO
- Patches only the three platform-dependent scripts required to run without Steam

## Install

1. Download `MONOMOON-Switch-1.0.0.zip` from [Releases](../../releases).
2. Extract the `switch` folder to the root of your SD card.
3. Obtain `MONOMOON.pck` from your own installed Steam copy of MONOMOON.
4. Run the patcher on a PC:

   ```powershell
   python tools\patch_pack.py "C:\path\to\MONOMOON.pck" "MONOMOON.pck"
   ```

5. Copy the resulting patched `MONOMOON.pck` beside `MONOMOON.nro`:

   ```text
   switch/MONOMOON/
   ├── MONOMOON.nro
   ├── MONOMOON.pck
   └── args.txt
   ```

6. Open hbmenu **while holding R over a game title** (title/full-RAM mode), then launch MONOMOON.

Applet mode is unsupported because it does not provide sufficient memory.

## Renderer and fallback

The included `args.txt` selects Vulkan Mobile:

```text
--rendering-method mobile --rendering-driver vulkan
```

This is the recommended configuration. If Vulkan fails on your setup, replace `args.txt` with this OpenGL fallback:

```text
--rendering-method gl_compatibility --rendering-driver opengl3
```

The game reads `args.txt` next to the NRO, so a changed file takes effect on the next launch.

## What the patcher changes

The patcher copies your pack and replaces only:

- `gg/scripts/game/steamworks.gdc`
- `gg/scripts/game/achievements/steam_achievements_controller.gdc`
- `addons/guide/guide_input_tracker.gdc`

It does not include, extract, upload, or redistribute game assets. Keep your original PCK as a backup.

## Building the NRO

`tools/build_nro.ps1` builds an NRO from a Godot Switch release-template ELF, icon, NACP metadata, and `romfs/`. The repository intentionally excludes game PCKs and generated NROs. `tools/check_nro.py` validates a generated NRO structurally.

The release NRO was built from Godot 4.7.2 via [bavvswitch](https://github.com/bavvtm/godot-platform-switch), version v0.4.5-dev.

## Legal and licensing

- **No MONOMOON game files are provided.** Use only content you are legally entitled to use.
- The three replacement scripts and their sources in `patch-src/` originate from the GPL-3.0 licensed [unofficial Android port](https://github.com/clankerlicious/monomoon-android-unofficial). This repository is therefore distributed under **GPL-3.0-or-later**; see [`LICENSE`](LICENSE).
- The bundled Godot Switch runtime is based on Godot and bavvswitch, which are MIT licensed. Their notices are in [`LICENSES/`](LICENSES/).

## Credits

- **XenoNolet** — Nintendo Switch port, packaging, and maintenance
- [MONOMOON](https://store.steampowered.com/) — original game
- [clankerlicious/monomoon-android-unofficial](https://github.com/clankerlicious/monomoon-android-unofficial) — GPL-3.0 patch sources
- [Godot Engine](https://godotengine.org/)
- [bavvswitch](https://github.com/bavvtm/godot-platform-switch) — Nintendo Switch platform support

## Support

When reporting an issue, include your Switch firmware/CFW version, hbmenu launch mode, renderer in use, and `logs.txt` from the MONOMOON directory. Do not attach game data.
