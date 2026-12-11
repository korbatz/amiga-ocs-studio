![Amiga OCS Studio](screenshot.png)
Test image: Lenna — Lena Forsén, photographed by Dwight Hooker for Playboy (November 1972); used in image-processing research since 1973.

# Amiga OCS Studio

GIMP 3.2 plug-in for authentic Commodore Amiga OCS colour conversion and native IFF/ILBM export.

## Features

- **OCS:** 2, 4, 8, 16 or 32 colours from the 12-bit RGB444 colour space.
- **EHB:** 32 base colours + 32 hardware-derived half-bright colours.
- **HAM6:** genuine Hold-And-Modify encoding with characteristic colour fringing; classic and lookahead encoders.
- **Palettes:** adaptive, greyscale or custom RGB444 (e.g. `000 FFF 369 C84`).
- **Dithering:** none, Floyd–Steinberg, Atkinson, Jarvis–Judice–Ninke, Stucki, Sierra Lite and Bayer 2×2, 4×4 or 8×8. Adjustable strength and optional serpentine diffusion (non-HAM).
- **Export:** native planar IFF/ILBM, including HAM and EHB mode flags.

## Installation

Requires GIMP 3.2 on Linux with its Python plug-in support. No additional Python packages.

From the repository directory:

```sh
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/GIMP/3.2/plug-ins/amiga-ocs-studio"
install -d "$DEST"
install -m 755 amiga-ocs-studio.py "$DEST/"
```

For Flatpak or custom installations, check **Edit → Preferences → Folders → Plug-ins** for the correct destination.

## Usage

Restart GIMP, select one layer and open **Filters → Retro → Amiga OCS Studio…**

Choose a mode, palette and dithering. The result opens as a new RGB image; the original remains unchanged. To process merged visible layers, use **New from Visible** first.

Enter an absolute path in **Export ILBM** to save the actual Amiga bitplanes. PNG preserves only the rendered appearance.

For classic PAL low-res graphics, resize to 320 × 256 before conversion.

## Limitations

No live preview, AGA/HAM8 or Copper palette changes. Transparency is flattened against a configurable matte. Image dimensions are preserved, not checked against hardware display limits. Native ILBM playback on Amiga hardware remains unverified.
