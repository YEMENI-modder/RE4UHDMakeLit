---
name: RE4UHDMakeLit
description: Generate Resident Evil 4 UHD (bio4.exe 1.0.6) .LIT lighting, read/render maps from SMD+SMX+pack+ETS, and build ETS+LIT from scratch; - Main Light (fog, ambient, tuning, wind, blur), Leon's flashlight, fire lights (candle, torch, fireplace), ready effects (neon, TV, alarm, moon...), any Light Entry type 0-7 with flicker/wave/fade/rotate, plus retoning/linting/explaining an existing LIT - from plain requests like "Silent Hill fog", "realistic candle light" or "narrow strong far flashlight". Use whenever the user asks for RE4 UHD lighting, LIT, fog, Main Light, flashlight/Leon light, or says SOP Mode / Re4Quad Mode. Outputs LIT Tool (Son of Persia) Data.txt text (SOP Mode) or a ready-to-paste hex Line array for Re4QuadRemake (Re4Quad Mode), plus an approximate PNG preview.
---

# RE4UHDMakeLit

All code is in `scripts/` (Python 3, numpy + Pillow only). Never hand-write bytes: build them with `scripts/relit.py`.

## Two output modes (ask only if the user did not say)

**SOP Mode** - text in the LIT Tool "Data.txt" format (`# Main Light`, `ColorTone_R = ..`, `Offset[8..11] = 0x5`, `# Light 0` ...). User pastes it into the LIT Tool's Data.txt.
`python3 scripts/make_lit.py main --preset silent_hill --mode sop`

**Re4Quad Mode** - one hex "Line array" per item, pasted into the Line array property of Re4QuadRemake. Main Light = 260 bytes (520 hex chars), Light Entry = 300 bytes (600 hex chars). The editor ignores any non-hex character and recomputes LightCount itself.
`python3 scripts/make_lit.py main --preset silent_hill --mode quad`

Always give the user ONLY the chosen mode's text (or `--mode both` when asked). Put each Line array on its own line, labeled.

## Requests

| User asks | Command |
|---|---|
| fog / atmosphere / ambient | `make_lit.py main --preset <name> [--density light\|medium\|dense\|heavy] [--fog-color R,G,B] [--set field=value]` |
| Leon flashlight, one entry | `make_lit.py flash --entries single --range <r> --width <w> --power <p> --color R,G,B` |
| Leon flashlight, several entries | `make_lit.py flash --entries multi ...` (stage / enemies / Leon) |
| picture of the result | add `--png out.png`, then show the PNG |
| full .LIT file | `make_lit.py build --preset .. --entries single\|multi [--base some.LIT] --out new.LIT` |
| read a .LIT | `make_lit.py inspect file.LIT --mode sop\|quad` |
| SOP text back to .LIT | `make_lit.py fromsop main.txt entry0.txt .. --out new.LIT` |

Main presets: silent_hill, dense_white, night_blue, dark_horror, blood_red, clear_day (`references/fog_presets.md`). `--like r10c_02` copies the Main Light of any real game room (run `calib --rooms` for names). `--density` = absolute FogEnd (light 120k, medium 60k, dense 30k, heavy 15k); the real game's fogged rooms have End 33k-336k (median 175k), so presets are denser than the original on purpose.
Flashlight words -> numbers (multipliers of the user's reference flashlight):
range very_near .25 / near .5 / medium 1 / far 1.6 / very_far 2.5 (radius 40000 = 1);
width very_narrow 7 / narrow 10 / normal 15 / wide 30 / very_wide 60 degrees;
power very_weak .25 / weak .5 / normal 1 / strong 1.6 / very_strong 2.5 (intensity 20.5 = 1).
Numbers also accepted (absolute radius / degrees / absolute intensity). Colors: RGB 0-255.
The user can say "farther / stronger / wider" afterwards: re-run with the changed word and show the new output; change one thing at a time.

## Fire lights (candle, torch, ...)
`make_lit.py fire --kind candle|match|oil_lamp|torch|fireplace|campfire [--pos=x,y,z | --ets N] [--size tiny|small|normal|big|huge] [--strength dim|normal|bright|very_bright] [--flicker steady|soft|normal|wild] [--warmth yellow|orange|deep_orange|red] [--glow]`
- Recipe = Type 2 (quadratic point light) + Attribute 1 (Flicker), warm colour, numbers CALIBRATED on the real game (157 LITs + 111 ETS; `references/game_calibration.md`, `make_lit.py calib --model 0x10`). Kinds: match, candle, candle_a, oil_lamp, torch, torch_b, fireplace, campfire, lamp, lamp_big. Real candles are mostly steady, so say `--flicker steady` for the original look.
- Game flicker = every tick a random value in [-amount, amount) is added to R,G,B (LitAnimation / Light01_Move). Entry bytes: 0x70 = amount; 0x6C..6F = colour copy as in the original files.
- `--glow` adds a 2nd faint wide redder Type 2 (no flicker) for a softer falloff. Costs one light slot: an object takes at most 8 lights (first 8 in LIT order).
- Position: `--pos=x,y,z` (use `=` because of negative numbers; coordinates from the editor, game units) OR `--ets N` to bind to an ETM/ETS model (Parent=3, ParentID=N, position 0,0,0): the light disappears when that ETM (candle/torch) is destroyed. For ETS the user must also give the ETM entry `Model_ETS_ID = N` in the ETS file.
- Radius/intensity are the levers: "bigger room glow" = size; "brighter" = strength. Change one word at a time.

## Any light type (`light` command)
`make_lit.py light --type N ...` where N: 0 constant, 1 linear, 2 quadratic point, 3 spot, 4 custom (raw CA/CK via `--set` is NOT supported; ask for hex), 5 parallel/sky (`--dir x,y,z`, stored x1,000,000 like the game's sky lights), 6 spot+quad, 7 local ambient (`--smooth`).
Spots (3,6): `--dir x,y,z` (normalised; y up) `--cutoff` degrees. Attributes: `--flicker N` | `--wave centre,range,hz,phase` | `--rotate rx,ry,rz` | `--fade start,speed`. Shadow (4) / path (5) attributes are not generated.
Append to an existing LIT: add `--into base.LIT --out new.LIT` to flash/fire/light (flashlight entries stay at the front of group 0).
Python API: `relit.light(...)`, `relit.fire(...)`.

## Videos for animated lights (MP4)
Whenever the requested light moves (Flicker, Wave, Spot Rotate, Fade, Shine - i.e. every `fire` result and any `light` with --flicker/--wave/--rotate/--fade), ALSO make an MP4 and present it with the text:
`make_lit.py fire --kind torch --flicker wild --video out.mp4 [--seconds 4] [--slow 0.25]` (same `--video` on `light`)
`make_lit.py video some.LIT --entry 3 5 --out out.mp4` (animate entries of an existing LIT)
- Motion uses the game's own per-tick logic (30 ticks/s; ported from bio4.exe via Re4Quad LitAnimation): Flicker = random value in [-amount, amount) added to R,G,B and clamped (so a colour already at 255 only dips); Wave = colour * (sin(phase)*range+centre); Fade; Spot Rotate; Shine.
- The video shows the amount of motion, not a recording of the game: the scene is a simple corridor, flicker is random each run (different seed = different pattern, same strength). `--slow 0.25` gives 4x slow motion to see each tick. A brightness graph at the bottom shows the effective light brightness per tick.
- Needs ffmpeg (present in the Claude sandbox). Flashlight-only/static requests need no video.

## Existing LIT: retone / lint / explain / effects
**Retone** (re-grade a LIT; edits ONLY group 0 by default because most mods keep just group 0; other groups stay untouched):
`make_lit.py retone in.LIT --out new.LIT --mood night|dusk|dawn|overcast|horror|storm|day [--brightness 0.8] [--fog-density light|medium|dense|heavy|<x>] [--fog-color R,G,B] [--tint r,g,b] [--warm 0.5] [--light-scale 0.9] [--keep-only-group] [--include-flashlight]`
**Whole folder**: `make_lit.py retone <folder> --out <folder2> --mood night --add-fog dense --keep-only-group [--only 'r1*']` retones every LIT (group 0 only), reports how many new lint errors it introduced (0 expected), and prints the change list of the first file. `--add-fog light|medium|dense|heavy` gives rooms WITHOUT fog a fog (84 of the 157 original rooms have none). Tested on 30 original rooms: 0 new errors.
It changes Main Light scroll colour, Fog + MirrorFog colour/end, and tints/scales every light entry (Leon's flashlight untouched unless asked) and prints a before -> after list. Show that list to the user.
**Lint** (group 0 by default - only group 0 counts in the game): `make_lit.py lint file.LIT [--all-groups]` -> ERROR/WARN/INFO (bad fog range, NaN, invalid type/attribute, mask 0, black light, direction not unit length, cone out of range, Spot Rotate on a non-spot, Shine on non-parallel, flicker 0/too strong, parent 3 without ETS id, >8 lights covering one spot, disabled Active=5 slots). Original game LITs give INFO only; a WARN is worth a look, not always a bug.
**Explain**: `make_lit.py explain file.LIT [--all-groups]` -> one plain line per light (fire-like candle/torch, Leon flashlight, ceiling spot, sun/moon, what it lights, where/attached to what).
**Effects**: `make_lit.py effect --name <n> [--pos=x,y,z | --ets N] [--size ..] [--strength ..] [--color R,G,B] [--dir x,y,z] [--maskv 0x57] [--video f.mp4 | --png f.png] [--into base.LIT --out new.LIT]`
names: window_cold, moon, sun_dusk (static) - neon, fluorescent, tv, spark, alarm_red, emergency_pulse (animated -> make a video).
- moon/sun_dusk are parallel lights (Type 5) with Light Mask 0x01 (Leon only) because every Type 5 in the original r21a uses 0x01; pass `--maskv 0x57` to also light the room (untested).
- NOT provided: lightning. The game's attributes can only do periodic Wave, one-way Fade or random Flicker; real lightning is triggered by scripts. Do not fake it.
- `spark` is a fast strong flicker; it does not use the "Electric" attribute bit (its in-game effect is undocumented).

## ETS binding (lights for the models of an .ETS)
`make_lit.py ets map.ETS --list` (table: which ETS line/model gets what) then `make_lit.py ets map.ETS [--kinds candle,torch] [--windows] [--unknown-lights] [--glow] [--lift N] [--size ..] [--strength ..] --mode quad|sop [--into base.LIT --out new.LIT]`
- ETS UHD format (from Re4Quad loader): 16-byte header (u16 count) + 40-byte lines: u16 EtcModelID @0, u16 ETS_ID @2, scale XYZ @4, angle XYZ @0x10, position XYZ @0x1C. Names come from `assets/data/EtcModelObjInfoList.json`.
- Recipes by model (the only ETS models that carry lights in the original game): Candle B 0x10 -> candle; Candle A 0x0B -> candle_a; Lantern 0x0A -> oil_lamp; Torch top 0x14 -> torch, 0x19 -> torch_b; "Green Light" 0x0C -> lamp (it is a warm steady lamp, NOT green); Unknown Light 0x1C -> lamp_big only with `--unknown-lights`; 0x38 has no recipe (two different uses). Windows get a light only with `--windows` (not something the game does; soft cold fill, no spot because the facing direction is unknown).
- Each light is Parent 3 + ParentID = the line's ETS_ID (not the line number), so it follows/disappears with the model. Position becomes an offset from the model; defaults are the REAL medians (candle +300, torch +220/+400, lantern -360, candle A 0); `--lift` overrides.
- `--vary 0.25 [--seed N]` jitters radius/intensity/colour/flicker/height like hand-tuned rooms (real rooms differ light to light; same seed = same result). After generating, the command prints a **light budget** (worst number of lights covering one spot; an object only takes the first 8 in LIT order; ETS rotation/scale ignored, so it is approximate) - read it to the user and thin the lights if it says OVER.
- If several lines share one ETS_ID only the first gets a light (reported). Many candles in one room can exceed the 8-light limit per object: run `lint` on the result.
- Tested on the real game ETS files (all 111 parse; r202 regenerated: light type matched 12/12). Real lights are hand-tuned per room, so generated values are typical medians, not copies.

## Maps: read, render, plan, build ETS+LIT from scratch
Input = a zip/folder with **.SMD (+ .SMX, + .pack for textures, + .ETS, + .LIT)**. No .udas yet. Details + formats: `references/map_notes.md`.
- Understand: `make_lit.py mapinfo <zip|folder|file.SMD>` -> triangles, bounds, floor height, textures found, ETS models by name, LIT summary.
- See it: `make_lit.py maprender <src> --out map.png [--lit f.LIT] [--ets f.ETS] [--views auto|top,walk,...] [--cam x,y,z --look x,y,z] [--leon x,y,z]` -> real geometry (textured when a .pack is given, soft tints otherwise), top view with the ceiling cut away, 3 walk-through views, ETS markers, LIT lighting + fog with auto exposure. Show the PNG to the user.
- Plan lights: `make_lit.py mapplan <src> --lamps 8 --spacing 6 --kind oil_lamp --name myroom --out-dir out [--preset silent_hill --density heavy --flashlight]` -> finds floor/ceiling from the geometry, places ceiling lamps (ETS lantern models + bound lights), writes `<name>_11.ETS`, `<name>_02.LIT`, preview.png, lint + 8-light budget report.
- From scratch with a small JSON spec: `make_lit.py new --spec spec.json --out-dir out [--map <src>]` (spec format in `references/map_notes.md`: main light, flashlight, ETS candles/torches/lamps at given positions, extra raw lights, auto lamps).
- **Validated on a REAL map** (r103: 120k triangles, 62 textures, 76 SMX entries, no read errors). On any new map run `mapinfo` and report errors; `--flipv` if textures are upside down. Renders are approximate (own Python rasteriser), but since v2 the LIGHTING MODEL is the game's own (below).
- **How the render lights a room (ported from Re4QuadRemake `LitRoomBaker` + `RoomShaderFrag.frag`, `scripts/litbake.py`)**: per SMD placement = one game object; only lights with Light Mask bit 0x10 (stage) light it; the FIRST 8 lights (LIT order) that pass the tests win; light parameters are computed from the object origin; per vertex `colour = clamp(ambient + sum(light*N.L*atten)) * SMX colour * ModelTevScale`, then x texture. Ambient = Main Light Scroll RGB, or the mesh's own vertex colours when any is < 0.999 (the game uses them as ambient); Type 7 raises the ambient. Fog = GX formulas (exp2) on eye depth; fog colour is also the background. Default exposure is 1.0 = as the game (clipped); `--exposure 0` = auto exposure + soft tone curve.
- **Opacity map (IMPORTANT, was the cause of "black floor")**: materials with flag 0x04 carry a separate opacity map whose ALPHA gates visibility (alpha < 0.1 = not drawn). The room's baked shadow/dark meshes are black textures hidden ONLY by this map; without it they cover the ground as a black carpet. The renderer now draws opaque triangles first, then alpha ones far-to-near with blending and no depth write; vertex alpha counts only in lit mode.
- **Real ETS models (Xfile 2007 set, bundled in `assets/xfile/`)**: `maprender` / `mapplan` previews now draw the actual ETS objects (doors, barrels, boxes, lanterns, candles, statues...) instead of crosses whenever an ETS is present (`--no-ets-models` to turn off, `--xfile DIR` to use another set with `etcmodel/` + `EtcModelsJson/`). Read like Re4QuadRemake does: `scripts/xmodels.py` (PMD decoder + EtcModelsJson: FixPmds/BlackListTextures) and `scripts/etsgeo.py` (placement). Rules copied from Quad: model key from `EtcModelObjInfoList.json` (GameId -> ModelKey, e.g. 0x0A -> Et0a00); vertices are in editor units; world = local * Rx*Ry*Rz (angles in radians) + position/100; the ETS **scale is NOT applied** (the game ignores it); textures are the .tga files (bundled as .png). Lighting of ETS objects uses the object rules from `LitObjectLighting.cs` (`litbake.bake_instance`): light mask 0x10, cylinder hit test from the model bounds, soft edge, ambient = Main Light Scroll, and a light parented to that very ETS id always reaches it. When the user asks to link a LIT to ETS (`mapplan`, `new`, `etsbuild`), the preview therefore shows the real models. Not every game model exists in this set (ids without a PMD are listed as missing and simply not drawn); `evm/` models are not used.
- Not done: SMX swing/rotation/texture scroll, per-object OBB (an AABB is used for the light reach test), Type 5 camera-space flag, Xcar/PMD models, face culling modes.

## Leon flashlight (own section - it is fragile)
Rules (user-tested, `references/flashlight.md`): the flashlight only works if **position = 0,0,0**, **direction = 0,0,1 (Z must be 1)**, **Parent = 1**; **Part number 0 = head, 4 = waist** (if the user says the light comes from the waist/below -> `--origin head`).
- Make: `make_lit.py flash --entries single|multi --range <r> --width <w> --power <p> --color R,G,B [--origin head|waist] [--affects leon,enemies,stage,items,ashley]` (always valid by construction; default values are byte-identical to the first Entry of the user's 0000.LIT).
- Diagnose: `make_lit.py flashcheck file.LIT [--entry N]` -> ERROR/WARN/INFO per rule (ERROR = no flashlight in game); finds broken flashlights too.
- Repair: `make_lit.py flashfix file.LIT --out new.LIT [--origin head|waist]`.
- Whenever the user says "no flashlight / not working / from the waist / doesn't light X": run flashcheck FIRST, report the rule list in plain words, then fix. Mask words -> `references/flashlight.md` table (0x01 Leon, 0x02 enemies, 0x10 stage+ETM+3D effects, 0x20 ITM items, 0x40 Ashley, 0x04/0x08 unknown, 0x80 ignored).
- single = 1 entry (mask 0x73). multi = 3 entries (0x30 stage+ITM / 0x42 Ashley+enemies / 0x01 Leon, half radius, intensities 1 / 0.8 / 0.5: untested starting point). The flashlight can be at ANY index; only GROUP 0 counts (not in group 0 = no flashlight). `--into/build` put it at the front, which also keeps it among the first 8 lights an object takes (unverified that this is why it works).
- Flashlight words -> numbers: range very_near .25 / near .5 / medium 1 / far 1.6 / very_far 2.5 (x radius 40000); width very_narrow 7 / narrow 10 / normal 15 / wide 30 / very_wide 60 deg; power very_weak .25 / weak .5 / normal 1 / strong 1.6 / very_strong 2.5 (x intensity 20.5). Starting points, not game-measured.

## Not built yet
UDAS archives (.udas), ESL/AEV reading, SMX animation, an interactive HTML viewer (the map renders are static PNGs). Do not pretend more exists.

## Honesty rules (important)
- Map renders: geometry, textures, opacity-map shadows and the lighting model are checked against Re4QuadRemake's source and one real map (r103); the picture is still a rough software render, not the game's.
- Calibrated on the real game (medians): fire kinds and ETS recipes. Fog presets and the flashlight were reported working in the real game by community testers; the author did not measure them himself, and fog presets are denser than any original room on purpose. Effects (neon, tv, alarm, moon...) and multi-flashlight ratios have no in-game reports yet. Say which is which, once, briefly, and ask the user to test and report.
- The flashlight rules (position 0, direction 0,0,1, Parent 1, Part 0/4) come from the user's own in-game tests; tilted directions and the multi mode are untested.
- PNG/MP4 are rough simulations (fog curve + ambient + cone, 30 ticks/s motion logic), not the game's renderer.
- SOP entry lines after Offset[124..127] are not documented in the tutorial; the script writes all 300 bytes as `Offset[a..b]` dwords. If the LIT Tool rejects it, ask for a real Data.txt and adjust `sop_entry()`.
- Do not invent unknown fields: unknown bytes stay as in the template (`assets/templates/`). Mask bits 0x04/0x08 are unknown.

## Calibration data
`make_lit.py calib [--fog] [--rooms] [--model 0x10]` prints what the real game does (fog ranges, light profiles per ETS model, flicker amounts). `scripts/build_calibration.py <folder>` rebuilds `assets/data/*.json` from other LIT/ETS files.

## References
`references/map_notes.md` - `references/game_calibration.md` - `references/effects_retone_lint.md` - `references/fire.md` - `references/light_types.md` - `references/lit_format.md` byte maps (verified) - `references/flashlight.md` - `references/fog_presets.md` - `references/sop_format.md`.
