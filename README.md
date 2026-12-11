![Amiga OCS Studio — GIMP plug-in screenshot](./screenshot.jpg)

# Amiga OCS Studio

**Authentic Amiga OCS colour conversion for GIMP 3.2.**

![GIMP 3.2](https://img.shields.io/badge/GIMP-3.2-5c5543) ![Python 3](https://img.shields.io/badge/Python-3-3776ab) ![Platform Linux](https://img.shields.io/badge/platform-Linux-555555) ![Version 1.0](https://img.shields.io/badge/version-1.0-555555)

Amiga OCS Studio converts modern images into graphics constrained by the original Commodore Amiga chipset. It is designed for pixel artists, demoscene developers, retro game creators and anyone who wants to work with authentic Amiga colour limitations in a modern graphics editor.

Unlike a generic posterisation filter, the plug-in generates actual OCS palette indices or HAM6 instructions and renders the resulting hardware-representable colours. It can also export native planar IFF/ILBM files for use on an Amiga or in an emulator.

**Real hardware constraints. Not just a retro-looking filter.**

## Features

- **RGB444:** all palette registers use the original 12-bit colour space (4,096 possible colours).
- **OCS palette modes:** 2, 4, 8, 16 and 32 colours.
- **Extra Half-Brite (EHB):** 32 base colours plus their 32 hardware-derived half-bright counterparts.
- **HAM6:** genuine six-bit Hold-And-Modify encoding, including characteristic colour fringing and an optional lookahead encoder.
- **Nine dithering options:** error diffusion, ordered dithering or no dithering, with adjustable strength.
- **Palette control:** adaptive quantisation, greyscale or manually specified RGB444 registers.
- **Native IFF/ILBM export:** real planar image data with HAM/EHB mode flags.
- **Non-destructive workflow:** the converted image opens separately in GIMP.
- **No extra Python packages:** no NumPy, Pillow or external quantisation tools required.

## Supported graphics modes

| Mode | Bitplanes | Palette registers | Maximum distinct displayed colours |
| :--- | :---: | :---: | ---: |
| OCS 2 | 1 | 2 | 2 |
| OCS 4 | 2 | 4 | 4 |
| OCS 8 | 3 | 8 | 8 |
| OCS 16 | 4 | 16 | 16 |
| OCS 32 | 5 | 32 | 32 |
| EHB | 6 | 32 | 64 |
| HAM6 | 6 | 16 | 4,096 |

EHB and HAM6 can display fewer distinct colours depending on the selected palette and image content. HAM6 does not provide independent access to all 4,096 colours at every pixel.

## Installation

### Requirements

- GIMP 3.2 with Python 3 and GObject introspection bindings (Gimp, GimpUi and GEGL).
- Linux. Other platforms have not been tested.
- No additional Python dependencies.

### Linux

Download the repository using **Code → Download ZIP**, extract it, and open a terminal in the directory containing `amiga-ocs-studio.py`.

Alternatively, if you have cloned the repository, run the following from its root directory:

```bash
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/GIMP/3.2/plug-ins/amiga-ocs-studio"
install -d "$DEST"
install -m 755 amiga-ocs-studio.py "$DEST/"
```

The installed directory structure should look like this:

```text
~/.config/GIMP/3.2/plug-ins/
└── amiga-ocs-studio/
    └── amiga-ocs-studio.py
```

The plug-in directory and Python entry point must share the same base name. The script must be executable.

Restart GIMP. The plug-in is available under:

**Filters → Retro → Amiga OCS Studio…**

> [!TIP]
> For Flatpak or other non-standard installations, check **Edit → Preferences → Folders → Plug-ins** and install the script in the writable user plug-in directory listed there. Sandboxing may also restrict IFF export destinations.

## Usage

1. Open an image in GIMP and select exactly one layer.
2. For a classic PAL low-resolution image, optionally resize it to **320 × 256** pixels first.
3. Open **Filters → Retro → Amiga OCS Studio…**.
4. Choose the display mode, base palette, dithering algorithm and strength.
5. Optionally enter an absolute path for native IFF/ILBM export.
6. Confirm the conversion. GIMP opens a new RGB image containing the decoded result; the original remains unchanged.

The plug-in reads the complete selected layer rather than the current selection or merged visible image. To include layer masks, blending and other visible layers, create a **New from Visible** layer before running the conversion.

### Palette selection

| Option | Behaviour |
| :--- | :--- |
| Adaptive | Weighted median-cut quantisation followed by five discrete refinement passes in RGB444 space. EHB jointly optimises base and half-bright colours. |
| Greyscale | Generates a hardware-compatible greyscale ramp. |
| Custom RGB444 | Uses explicitly supplied Amiga colour registers, in the specified order. |

For example, enter the following in the custom palette field for an eight-colour image:

```text
000 333 666 999 CCC FFF A53 369
```

Each three-digit value represents one 12-bit Amiga colour: `$RGB`. Values may be separated by spaces, commas or semicolons. Missing registers are filled with the last supplied colour; too many entries are rejected.

Two colour-distance metrics are available: equal RGB and weighted RGB (3:6:2), both operating on gamma-encoded RGB values.

### Dithering

| Algorithm | Type | Typical use |
| :--- | :--- | :--- |
| None | — | Clean pixel art and flat colour regions |
| Floyd–Steinberg | Error diffusion | General-purpose photographic conversion |
| Atkinson | Error diffusion | Distinctive, high-contrast vintage graphics |
| Jarvis–Judice–Ninke | Error diffusion | Smooth gradients |
| Stucki | Error diffusion | Detailed photographic images |
| Sierra Lite | Error diffusion | Lightweight conversion |
| Bayer 2×2 | Ordered | Coarse geometric patterns |
| Bayer 4×4 | Ordered | Classic retro textures |
| Bayer 8×8 | Ordered | Finer regular patterns |

Dithering strength ranges from 0% (disabled) to 100%. Optional serpentine scanning alternates the direction of error diffusion in ordinary palette modes. HAM6 always processes pixels from left to right, as the hardware does.

### Suggested starting points

| Visual style | Mode | Dithering | Strength |
| :--- | :--- | :--- | ---: |
| Deluxe Paint-style pixel art | 16 colours | None | 0% |
| Adventure game background | 32 colours | Bayer 4×4 | 60% |
| Atmospheric dungeon graphics | EHB | Atkinson | 40% |
| Demoscene illustration | EHB | Floyd–Steinberg | 75% |
| Period-style digitised photograph | HAM6 Classic | None | 0% |
| Reduced-fringing photograph | HAM6 Lookahead | Floyd–Steinberg | 40% |

These are creative starting points, not fixed presets.

## How the Amiga-specific modes work

### Extra Half-Brite (EHB)

The lower 32 pixel codes select the base palette. Codes 32–63 select the same registers with each four-bit colour component shifted right by one bit.

For example:

```text
Base colour:        $F73  →  RGB(255, 119, 51)
Half-bright colour: $731  →  RGB(119,  51, 17)
```

The second half of the palette is therefore derived, not independently quantised. This is the original digital half-bright behaviour, including truncation of odd component values.

### Hold-And-Modify (HAM6)

Every six-bit pixel code either selects one of 16 base palette registers or modifies a single component of the preceding displayed colour.

| Control bits 5–4 | Operation | Lower four bits |
| :---: | :--- | :--- |
| `00` | Select palette register | Register index |
| `01` | Modify blue | New blue component |
| `10` | Modify red | New red component |
| `11` | Modify green | New green component |

The held colour is initialised from `COLOR00` at the beginning of each scanline. A sharp transition that cannot be represented by a direct palette selection may require multiple component changes, creating the characteristic horizontal HAM fringes.

Two encoders are provided:

- **Classic:** a greedy encoder that chooses the best available instruction for the current pixel, preserving characteristic HAM artifacts.
- **Lookahead:** a heuristic that also considers the next pixel to reduce unwanted colour trails.

The preview is decoded from the generated HAM instructions. Fringing is a consequence of the encoding, not an artificial overlay. The implementation models digital chipset behaviour rather than the analog response of a CRT monitor.

## Native Amiga IFF/ILBM export

To export a hardware-representable bitmap, enter an absolute destination path in the optional **Export ILBM** field, for example:

```text
/home/user/Pictures/amiga-image.iff
```

The exporter writes an uncompressed `FORM ILBM` containing:

- `BMHD` — bitmap dimensions, plane count and pixel aspect ratio.
- `CMAP` — RGB444 palette expanded to eight-bit components (32 entries for EHB, 16 for HAM6).
- `CAMG` — display mode flags, including EHB (`0x0080`) and HAM (`0x0800`).
- `BODY` — actual planar bitmap data with 16-bit row alignment.

Existing files are not overwritten. Original pixel dimensions are preserved. A conventional 10:11 low-resolution pixel aspect ratio is written.

> [!IMPORTANT]
> Use the plug-in's IFF exporter when targeting Amiga hardware. Saving the RGB preview as PNG preserves the visible appearance but not the original palette indices, HAM instructions or planar bitmap data.

## Development and testing

The project separates its standard-library colour conversion engine from the GIMP integration within a single Python entry point.

```text
amiga-ocs-studio.py   # Conversion engine, ILBM exporter and GIMP integration
test_engine.py       # Automated engine tests
README.md            # Project documentation
screenshot.jpg       # Plug-in screenshot
```

Run the engine tests from the repository root:

```bash
python3 test_engine.py
```

The tests cover all seven graphics modes and nine dithering options, RGB444 invariants, both HAM encoders, known EHB/HAM instruction vectors, scanline resets, alpha compositing, zero dithering strength, ILBM chunk structure and planar round-trip decoding.

**Validation status:** the original engine tests passed. The GIMP UI/GEGL integration was checked against the published API, but the original development environment did not contain a running GIMP 3.2 installation. Native ILBM playback on physical hardware or an emulator was not verified there.

## Known limitations

- Conversion produces a separate opaque RGB image, not a GIMP indexed image. Transparency is composited against a configurable RGB444 matte (black by default).
- There is no live preview. Large images may take longer to process with the pure-Python engine.
- Layer masks, offsets, blend modes, effects and the current selection are not applied automatically.
- Convert unusual colour profiles to sRGB before processing if precise numeric colour values matter.
- The exporter does not enforce hardware screen dimensions or validate OCS DMA bandwidth; the preview does not correct pixel aspect ratio.
- No Copper-driven palette changes, interlace, AGA/HAM8 or analog CRT simulation.
- HAM lookahead reduces some artifacts but is not a globally optimal encoder.

## Contributing

Bug reports, reproducible test images, hardware compatibility feedback and pull requests are welcome. For conversion or export issues, include your GIMP version, operating system, selected mode, dithering settings and, where possible, a small source image and resulting IFF file.

## Technical references

- [GIMP Python plug-in development tutorial](https://developer.gimp.org/resource/writing-a-plug-in/tutorial-python/)
- [GIMP procedure choice arguments](https://developer.gimp.org/api/3.0/libgimp/method.Procedure.add_choice_argument.html)
- [AmigaOS Wiki — Classic Graphics Primitives](https://wiki.amigaos.net/wiki/Classic_Graphics_Primitives)
- [AmigaOS Wiki — ILBM IFF Interleaved Bitmap](https://wiki.amigaos.net/wiki/ILBM_IFF_Interleaved_Bitmap)

---

Built for the peculiar beauty of 12-bit colour and six bitplanes.
