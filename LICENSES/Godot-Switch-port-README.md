# Godot 4.6.3 Switch homebrew target

This experimental target adds Nintendo Switch homebrew support to the Godot
4.6.3 source snapshot. The platform implementation is adapted from
[bavvtm/godot-platform-switch](https://github.com/bavvtm/godot-platform-switch),
an MIT-licensed Godot 4 Switch port. See `platform/switch/LICENSE` for its
license.

## Build on this PC

From PowerShell in this folder, run:

```powershell
./build-switch.ps1
```

The script builds the Godot 4.6.3 release runtime template for ARM64 and creates
`bin/godot.switch.template_release.arm64.exe.nro`. It uses the OpenGL ES 3
backend, so the project must use Godot's Compatibility renderer. It builds a
runtime template, not the editor.

This build uses the basic `TextServerFB` implementation to avoid the oversized
ICU archive and reduce memory use. Advanced shaping and some complex scripts
may need the full text server. WebRTC and UPnP are disabled; the game's own
GDScript and built-in 2D/3D scene, audio, input, and physics systems remain
enabled.

## Current limits

- Vulkan is disabled. The local devkitPro installation has GLES/Mesa libraries,
  but not the separate Mesa NVK SDK used by the upstream Vulkan configuration.
- This target has been cross-compiled on Windows but has not yet been run on a
  Switch. Hardware behavior, performance, and memory use still need validation.
- The game project itself is not in this engine source folder. After building
  the template, its project files must be exported and packaged as an NRO/PCK.
- C#/.NET and GDExtension support are not included in this homebrew build.
