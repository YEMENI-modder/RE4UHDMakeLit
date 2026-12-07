# Calibration from the REAL game (157 LITs + 111 ETS, UHD 1.0.6; script: scripts/build_calibration.py)
All 157 LITs and all 1211 ETS lines parse; every ETS model id exists in EtcModelObjInfoList.json (validates the ETS reader). 36,631 light entries.
Data files: `assets/data/game_calibration.json` (profiles), `assets/data/game_main_lights.json` (Main Light hex of every real LIT, used by `main --like r10c`).
Re-run `python3 scripts/build_calibration.py <folder>` with other LIT/ETS files to refresh.

## Which ETS models get lights in the game (Parent 3 + ParentID = ETS_ID)
Only: Candle B 0x10, Candle A 0x0B, Lantern 0x0A, Torch top 0x14 / 0x19, "Green Light" 0x0C, Unknown Light 0x1C / 0x38. Windows, doors, boxes never carry a light.
| model | type/attr | colour | radius | intensity | flicker | offset Y | mask |
|---|---|---|---|---|---|---|---|
| Candle B 0x10 | 2 / steady (391 of 427; a few flicker 10-14) | FEDBAD | 1700-2500 (med 2188) | 1.3 | - | 200-370 (med 300) | 0x53 / 0x43 |
| Candle A 0x0B | 2 / steady | FFC378 | 4475 | 1.4 | - | 0 | 0x12 |
| Lantern 0x0A | 2 / flicker mostly | E9CE9D, FAE0B8 | 5100-5900 | 2.0-3.2 | 13 | -90..-470 | 0x57 |
| Torch 0x14 | 2 / flicker ~45% | FFC387, E1B487, FFD2A5 | 1500-6600 (med ~4500) | 0.7-2 (med 1) | 10 (also 5, 8, 16, 21) | 0..220 | 0x57 |
| Torch 0x19 | 2 / flicker always | FFCB9E, FFB478 | 3300-4000 | 1-4.5 | 11 / 5 | 330-430 | 0x57 |
| "Green Light" 0x0C | 2 / steady | A69C79, D4E3B5, FFEDC2 (NOT green) | 3100-7100 | 0.6-1.4 | - | 0 | 0x57 |
| Unknown 0x1C | 2 / steady | D0C194 | 2700-6000 | 4.7-4.8 | - | -1620 | 0x55 |
| Unknown 0x38 | 6 (cone 90) + 2 | 989384 / FFF7E0 | 10100 / 700 | 0.9 / 3 | - | 820 / -90 | 0x57 |
Real lights are hand-tuned per room (e.g. room r202: torch radius 2900-7800, intensity 0.64-4.5, flicker 5-21), so the generated values are medians, not exact copies. Checked: regenerating lights for r202's ETS gave the same light TYPE for 12/12 models, colours in the same warm family.

## Non-ETS flicker lights (Type 2, attr 1, group 0), by radius
| radius | n | intensity med | flicker med | colour (median RGB) |
|---|---|---|---|---|
| <1800 | 8 | 1.97 | 12 | 207,182,125 |
| 1800-3500 | 80 | 1.04 | 12 | 203,184,140 |
| 3500-7000 | 128 | 1.04 | 6 | 195,166,135 |
| 7000-12000 | 45 | 0.87 | 14 | 205,196,143 |
| >12000 | 26 | 0.90 | 10 | 187,180,139 |
Flicker amounts used in the game: 10 (71x), 5 (53x), 3 (28x), 14 (27x), 20 (22x), 15, 6, 13, 7, 30. ModelReach 0x57 in ~80%.

## Fog (group 0)
84 of 157 LITs have NO fog. Fogged (73): types 5 (35), 4 (23), 2 (10), 7 (3), 6 (2). FogEnd: min 33,284, p10 71,880, p25 104,380, median 175,030, p75 336,440. Densest real rooms: r308_002 (type 2, 5283..33284, E6F5FF), r303_002, r120_02, r30c_002, r329_002. Scroll/ColorTone colours are very dark (0-30) with ModelTev 2 (4x) in most.
=> relit fog presets (End 10,000-40,000) are DENSER than any original room on purpose (Silent Hill look). `main --density light|medium|dense|heavy` sets an absolute FogEnd of 120k / 60k / 30k / 15k.

## Other facts seen
First entry of group 0 is usually a Type 5 parallel light (121 of 157; 45 of them attached to Leon, Parent 1). Leon-attached spots (Parent 1, type 3/6) in the original: radius 7000-23000, intensity 0.6-2.2, cone 36-75, mask mostly 0x10 - the 15-degree/40000/20.5 flashlight in the user's 0000.LIT is a mod, not the original game.
Original files contain ETS_ID 0 as a valid Parent id, 9 lights covering one spot (r325), intensity up to ~30, radius 0 (=everything) 68x, disabled Active=5 slots 319x. Lint treats these as INFO.
