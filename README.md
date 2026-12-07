# RE4UHDMakeLit

**English** | [العربية](README.ar.md)

**An AI Skill for Resident Evil 4 UHD lighting.** Ask your AI assistant for *"Silent Hill fog"*, *"realistic candle light"* or *"narrow, strong, far flashlight"* and it generates the `.LIT` file (and the ETS file that goes with it) for **Resident Evil 4 UHD (bio4.exe 1.0.6)**.

It is not tied to one assistant: it is a standard `SKILL.md` folder with plain Python scripts, so it works with **Claude, Codex and any other AI agent** that can read a skill folder and run Python.

> This Skill was written by **Claude Sonnet 5.5** (Anthropic), directed and tested by **YEMENI-modder**. See [AI transparency](#ai-transparency).

## Features

- **Main Light.** Fog (type, colour, distance), ambient, tone, wind and blur, with presets: `silent_hill`, `dense_white`, `night_blue`, `dark_horror`, `blood_red`, `clear_day`. `--like r10c_02` copies the Main Light of a real game room.
- **Leon's flashlight.** Plain words (narrow / far / strong), plus `flashcheck` and `flashfix` when a flashlight does not work in game.
- **Fire lights.** Candle, torch, fireplace, lantern and more, with values calibrated from the original game files (157 LITs + 111 ETS).
- **Any Light Entry type (0-7)** with flicker, wave, fade and rotate.
- **Ready effects.** Neon, TV, alarm, moon and others.
- **Existing LIT files.** `retone` (change the mood), `lint` (find mistakes), `explain` (one line per light).
- **Maps.** Reads `SMD` + `SMX` + `.pack` (+ `ETS`, `LIT`). `mapinfo`, `maprender` and `mapplan` (places lamps for you).
- **ETS + LIT from scratch.** Builds both files and checks the 8-lights-per-object limit.
- **Real ETS models in the preview.** Doors, barrels, boxes, lanterns, candles and statues from the bundled 2007 Xfile set.
- **Two output modes.** **SOP Mode** (`Data.txt` for the LIT Tool) or **Re4Quad Mode** (a hex line to paste into Re4QuadRemake), plus a PNG preview (MP4 for animated lights).

## How the preview works

The preview is an approximate software render, not the game engine, but its **lighting model is the game's own**, ported from the source of Re4QuadRemake:

- each object uses the first 8 lights that reach it (stage objects use light mask `0x10`),
- per-vertex GX lighting: `clamp(ambient + sum(light * N.L * attenuation)) * material * TEV scale`,
- GX fog formulas, soft light edges and the cylinder hit test for ETS objects,
- opacity maps: the baked shadow meshes are hidden by the opacity map's alpha, exactly like the editor does (without this the ground renders black).

Checked on a real room (`r103`: 120,128 triangles, 62 textures, 76 SMX entries, no read errors).

## Install

The Skill is the `RE4UHDMakeLit/` folder (it must contain `SKILL.md`).

| Assistant | How |
|---|---|
| **Claude.ai / Claude app** | Settings > Capabilities > Skills, upload the folder as a zip. |
| **Claude Code** | Copy the folder to `~/.claude/skills/`. |
| **Codex and other agents** | Copy the folder to your agent's skills folder, or just tell the AI: *"Read RE4UHDMakeLit/SKILL.md and follow it."* |

Scripts need **Python 3**, `numpy` and `Pillow` (`ffmpeg` only for MP4 previews).

## Examples

Just ask:

```text
Make Silent Hill fog for my room, SOP mode
Realistic candle light, Re4Quad mode
Narrow, strong, far flashlight
Link a LIT to my ETS and show me the real models      (upload SMD + SMX + pack)
```

Or use the command line (from `scripts/`):

```bash
python3 make_lit.py mapinfo   <map folder or zip>
python3 make_lit.py maprender <map folder or zip> --views top --out map.png
python3 make_lit.py maprender <map> --cam=-150,40,150 --look=-150,3,-30 --out view.png
python3 make_lit.py mapplan   <map> --lamps 6 --kind oil_lamp --out-dir out_room
python3 make_lit.py lint      room.LIT
```

Useful `maprender` options: `--exposure 0` (auto exposure instead of game-like 1.0), `--no-ets-models`, `--xfile DIR`, `--flipv`, `--leon x,y,z`.

## Project layout

```
RE4UHDMakeLit/
  SKILL.md            instructions the AI reads
  README.md / README.ar.md / LICENSE
  scripts/            make_lit.py (CLI), litbake.py (game lighting), rmap.py (map reader),
                      mapview.py (renderer), xmodels.py + etsgeo.py (ETS models), relit.py, ...
  references/         format notes, light types, fog presets, calibration
  assets/data/        calibration and Main Light data
  assets/xfile/       ETS models (PMD + PNG textures + JSON) from the 2007 Xfile set
```

## Testing status

- **Calibrated on the real game files:** fire kinds and ETS recipes.
- **Reported working in game by testers:** fog and the flashlight.
- **No in-game reports yet:** effects (neon, TV, alarm, moon...) and the multi-flashlight mode. Lightning is intentionally unsupported.
- The map renderer does not do SMX swing/rotation/texture scroll or exact per-object boxes (an axis-aligned box is used). Some ETS ids have no model in the bundled set (they are reported and skipped); the `evm/` models are not used.
- Renders are a Python approximation. Always check the final result in the game or in Re4QuadRemake. Please report anything that looks different in game.

## Credits

- **Re4QuadRemake** by **YEMENI-modder**: the lighting, fog and PMD reading logic in this Skill is ported from its source.
- The RE4 file-format tools Re4QuadRemake builds on, including **JADERLINK**'s tools.
- Everyone who tested the fog and the flashlight in game.
- **Resident Evil 4** and its assets belong to **Capcom**. The bundled Xfile models and textures come from the 2007 PC release and are included only so previews can show real objects. This is an unofficial fan modding tool, not affiliated with Capcom or Anthropic.

### AI transparency

This Skill, its scripts and its documentation were designed and written by **Claude Sonnet 5.5** (Anthropic's AI assistant). **YEMENI-modder** directed the work with technical instructions, supplied the Re4QuadRemake source and the real map and model files, made the design decisions, and tested the results.

If you are the owner of any bundled file and want a credit corrected or a file removed, please open an Issue on this repository.

## License

The code and documentation are released under the **MIT License** (see [LICENSE](LICENSE)), Copyright (c) 2026 YEMENI-modder.
The files in `assets/xfile/` come from Capcom's Resident Evil 4 and are **not** covered by the MIT license.
