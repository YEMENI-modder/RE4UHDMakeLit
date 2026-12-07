# Map reading / rendering / ETS+LIT from scratch (rmap.py, mapview.py, etsbuild.py, mapcli.py)
## Formats (ported from Re4QuadRemake: RoomSmdLoader, UhdSmdExtract, UhdBinDecoder, UhdTplDecoder, SmxRaw, ImagePackHDLoader)
SMD: u16 magic (0x0040/0x0140/0x0031/0x0020), u16 line count, u32 offBin, u32 offTpl, u32 end (0x0140 adds u32 n + n u32), then 72-byte lines: pos xyz, angle xyz, scale xyz (f32), u16 BinID, u8 FF, u8 SmxID, 7 unused u32, u32 status. At offBin: u32 offsets (relative to offBin) of each BIN. At offTpl: u32 relative offset to the TPL.
BIN: header 0x40/0x50/0x60 (material count, offsets to positions/normals/UV/vertex colours), materials = 24 bytes (flag @11, diffuse map @12, opacity map @14) + face strips (types 5 list, 6 strip, 7 fan, 8 quad); vertices are consecutive per material (not indexed). Positions/normals/UV are f32.
TPL: magic 0x12345678, count, table -> per texture w,h,format + (PackID, TextureID). Texture key = "PACKID/TEXID" -> entry TEXID of the .pack.
PACK (ImagePackHD): u32 PackID, u32 count, offsets; entry = u32 length, FFFFFFFF, PackID, type, then a DDS or TGA image. DDS decoding uses Pillow (DXT1/3/5; some formats may fail -> tint fallback).
SMX: magic 0x10, u8 count, 144-byte records from 0x10: SmxID, mode, opacity hierarchy, face culling, light switch, flags, colour... (read, only counted; not animated).
Placement: world = ((local * scale) rotated by Rx*Ry*Rz) + position (row-vector / OpenTK convention); everything /100 -> "editor units". ETS and LIT positions are game units (= editor x100).
ETS: u32 count + 12 zero bytes, 40-byte lines (u16 model, u16 ETS_ID, scale xyz @4, angle xyz @0x10, pos xyz @0x1C), 0xCD padding to 16 (verified on the 111 real ETS).
## Honest status
- The SMD/BIN/TPL/PACK/SMX readers were written from Quad's source; tested on a synthetic map (scripts/dev_synth_map.py) AND on the real room r103 (0 errors, 120,128 triangles, 62/62 textures). Ask the user to run `mapinfo` on other maps and report errors.
- Opacity map: BIN material flag 0x04 -> `opacity` TPL slot; its alpha channel is the visibility (alpha < 0.1 discarded). Baked shadows are black meshes hidden only this way. rmap.py stores it per triangle in `M.atex` and the vertex alpha in `M.CA`.
- Lighting model = `scripts/litbake.py` (port of Re4QuadRemake Re4LitLighting.cs): see SKILL.md 'How the render lights a room'. Old versions used a made-up lambert + linear falloff and ignored the light mask: do not go back to that.
- Not supported: .udas archives, SMX animation (swing/rotation/texture scroll), Xcar/PMD models, UV v-flip is unverified (use --flipv if textures look upside down), DDS formats Pillow cannot read.
- Renders are approximate (own rasteriser, per-vertex lighting from the LIT, fog from the Main Light, auto exposure): good for judging WHERE light falls, not for exact brightness.
## Commands
`mapinfo <folder|zip|file.SMD>`; `maprender <src> [--lit f.LIT] [--ets f.ETS] [--pack f.pack] [--views auto|top,walk,corner_a,corner_b] [--cam x,y,z --look x,y,z] [--leon x,y,z] [--size WxH] [--exposure N] [--detail 4] [--no-tex] [--flipv] --out map.png`; `mapplan <src> --lamps N --spacing S --drop D --kind oil_lamp ... --out-dir DIR`; `new --spec spec.json --out-dir DIR [--map src]`.
## Spec (positions in GAME units, y up)
{"name":"myroom","main":{"like":"r10c_02"|null,"preset":"silent_hill","density":"heavy","set":{"fog_end":9000}},
 "flashlight":{"entries":"single|multi","range":"far","width":"narrow","power":"strong","color":[255,255,255],"origin":"head|waist","affects":["leon","enemies","stage"]},
 "ets":[{"kind":"candle|candle_a|oil_lamp|torch|torch_b|lamp|lamp_big","pos":[x,y,z],"size":"normal","strength":"normal","flicker":"normal","glow":false,"lift":null,"scale":[1,1,1],"angle":[0,0,0],"world":false}],
 "lights":[{"type":2,"pos":[..],"radius":3000,"intensity":1,"color":[255,200,150],"flicker":10,"dir":[0,-1,0],"cutoff":30,"mask":"0x57"}],
 "auto":{"lamps":{"count":8,"spacing":6,"kind":"oil_lamp","drop":0.5,"strength":"normal"}}, "vary":0.2, "seed":1}
Kinds with an ETS model (candle, candle_a, oil_lamp, torch, torch_b, lamp, lamp_big) get an ETS line + a bound light; use "world":true for a plain light at the position. auto.lamps finds the floor and ceiling from the map geometry (up/down facing triangles), keeps `margin` 1.5 units from walls and picks well-spread ceiling points. The ETS model's rotation/orientation is not known to the tool: lamps/candles are rotation-neutral, wall torches are not auto-placed.

## ETS models (Xfile set)
- Files: `assets/xfile/etcmodel/EtXXYY.pmd` + `<name>.tga.png` (converted from the original TGA, lossless) + `assets/xfile/EtcModelsJson/*.JSON`.
- PMD layout (from third_party/PMD/PmdDecoder.cs): 58 header bytes, skeleton names, mesh names, skeleton (26 floats each: [0..2] scale, [7..9] offset), nodes -> meshes (index list u16 + 64-byte vertices: pos@0, normal@28, uv@40), textures (72 bytes + name). Vertices are stored in order of first use, the index list refers to them by id.
- Model3D rule: vertex = (point * Ry*Rx*Rz of FixPmd.Rotation) * skeleton scale * FixPmd.Scale + skeleton offset + FixPmd.Position.
- Textures in GameMap.textures are 0..255 floats (the pack decoder's scale): convert the PNGs the same way, otherwise models render black.
