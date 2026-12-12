<img width="6120" height="8160" alt="after 4" src="https://github.com/user-attachments/assets/73c95d5d-2712-4841-a375-58d9a7d892d0" />
# OpenWaveRender for GIMP 3.2+

Scanline, wave displacement, and CRT/circuit-bent distortion plugin for **GIMP 3.2+** written in Python (`GObject Introspection` + `NumPy`) with real-time canvas preview.

## Features
- **Live Canvas Preview:** Real-time non-destructive preview layer updated as you adjust sliders or switch presets.
- **9 Built-in Presets:** Wave, Signal, Chaos, CRT LED, Raw LED, Glitch, Jagged, Modular, and Particle.
- **Full Parameter Control:**
  - *Waveform Modifiers:* Cutoff, Range, Fade, Distortion, Frequency, Phase
  - *Line Controllers:* Thickness, Pitch, Density, Decay, Glow, Orientation (Vertical/Horizontal), Limit
  - *Filter Controllers:* X Shift, Y Shift, Generators, Compress
- **Color Modes:** Classic Mono (B&W), Original Color (FX Color), and Cyan CRT Tint.

## Examples

### Daylight Park Scene
| Original | Result 1 | Result 2 |
| :---: | :---: | :---: |
| <img src="https://github.com/user-attachments/assets/b460d9dc-33f3-47d7-9285-94244144f3f6" width="260" alt="Before 1"> | <img src="https://github.com/user-attachments/assets/24183695-b290-4e8f-8013-12e8652619ea" width="260" alt="After 1"> | <img src="https://github.com/user-attachments/assets/112b603d-d3b4-44f2-a818-d9c11df400d4" width="260" alt="After 2"> |

### Night Streetlight Scene
| Original | Result 1 | Result 2 |
| :---: | :---: | :---: |
| <img src="screenshots/before%202.jpg" width="260" alt="Before 2"> | <img src="https://github.com/user-attachments/assets/b03c6d4d-e7d5-4014-b187-a063619898d4" width="260" alt="After 3"> | <img src="https://github.com/user-attachments/assets/73c95d5d-2712-4841-a375-58d9a7d892d0" width="260" alt="After 4"> |

## Requirements
- **GIMP 3.2** or newer (with Python 3 GI bindings enabled)
- **NumPy** for fast vectorized rendering (includes a pure-Python fallback if NumPy is not installed)

## Installation (Linux)

1. Download the latest [release](https://github.com/Rokku00/OpenWaveRender/releases/tag/Releases/openwaverender.py).
2. Place it in `~/.config/GIMP/3.2/plug-ins/openwaverender/` and make it executable (`chmod +x openwaverender.py`).
3. You will find it in **Filters -> Distorts -> OpenWaveRender**.
4. Enjoy ^^
