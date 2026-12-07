# LIT byte map (UHD 1.0.6) - verified from Re4QuadRemake + bio4-106.c
File: u16 GroupCount, 2 unused bytes (samples: 0x2C, then group0 light count), u32 GroupOffset[GroupCount].
Each group: Main Light 260 (0x104) bytes, then LightCount x Light Entry 300 (0x12C) bytes. (bio4: cLightEnv header, cLightWork 0x12C.)
Group offset from file start. File padded to 16.

## Main Light (260)
00 Scroll RGB, 03 A | 04 u32 LightCount (computed by Quad/relit) | 08 FogType (0 none,2 linear,4 exp,5 exp2,6 rev exp,7 rev exp2) |
0C f32 FogStart | 10 f32 FogEnd | 14 FogRGB, 17 A | 18 MirrorFogType | 1C/20 Mirror start/end | 24 Mirror RGB, 27 A |
28 u32 FocusDistance | 2C u16 FocusLevel | 2E FocusMode | 2F BlurRate | 30 TuningTarget | 34 TuningLight RGB | 38 TuningAmbient RGB | 3C TuningEffect RGB |
40 ModelTevScale (0=1x,1=2x,2=4x) | 41 PlayerTevScale | 44 f32 FarPlay | 48 Hokan | 49..EB unknown (kept from template) |
EC WindDir | ED WindPower | EE WindFreq | F0 BlurType | F1 BlurPower | F2 MinLod | F3 MaxLod | F4 Aniso | F5 ContrastLevel | F6 ContrastPower | F7 ContrastBias | F8 f32 LodBias | FC AmbientEm RGB(A@FF) | 100 AmbientEsp RGB(A@103)
Colors in files are R,G,B,A byte order (tutorial's 0xAABBGGRR dword = same bytes little-endian).

## Light Entry (300)
00 Active (7 on, 5 off) | 01 Type (0 const,1 linear,2 quad,3 spot,4 custom,5 parallel,6 spot+quad,7 local ambient) | 02 Attribute/SubType (1 flicker,2 wave,3 spot rotate,4 shadow,5 path,6 fade,7 shine) |
03 ModelReach / Light Mask (user-tested: 1 Leon, 2 enemies, 4 ?, 8 ?, 0x10 stage+ETM+3D effects, 0x20 ITM items, 0x40 Ashley, 0x80 ignored) |
04/08/0C f32 Position XYZ | 10 f32 Radius | 14 RGB, 17 A | 18 f32 Intensity | 1C Parent (0 world,1 Leon,2 enemy/SMD,3 ETS model,4 object) | 1D Subgroup | 1E Attributes (1 ignore tuning,2 electric,4 flashlight) | 1F Priority |
20 u16 ParentID (ETS id) | 22 u16 Part/Bone |
Type params: types 3,4,6 dir XYZ @2C/30/34; type 3,6 CutOff(deg) @38, SpotEdge/PopIn @3C; type 5 offset XYZ @2C; types 2,7 smooth @2C; type 4 CA0-2 @38/3C/40, CK0-2 @44/48/4C.
Attribute params at 6C..7B (flicker color/amount, wave, rotate, shadow, path, fade, shine).
Quad note: the Line setter for a Main Light zeroes bytes 4..7 (LightCount).
