#!/usr/bin/env python3
"""relit.py - RE4 UHD (bio4.exe 1.0.6) .LIT builder/parser.
Layout verified against Re4QuadRemake (File_LIT_Group.cs, NewAge_LIT_*_Property.cs)
and bio4-106.c (cLightMgr::create: header = u16 count, 2 unused bytes, u32 offsets[count]).
  Main Light (cLightEnv header) = 260 bytes (0x104)   -> Quad "Line" = 520 hex chars
  Light Entry (cLightWork)      = 300 bytes (0x12C)   -> Quad "Line" = 600 hex chars
"""
import struct, os, re

GROUP_SIZE, ENTRY_SIZE = 260, 300
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "templates", "user_0000_flashlight_first_entry.LIT")

# ---------------------------------------------------------------- parse / write
def parse_lit(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<H", d, 0)[0]
    offs = struct.unpack_from("<%dI" % n, d, 4)
    groups = []
    for o in offs:
        cnt = struct.unpack_from("<I", d, o + 4)[0]
        g = bytearray(d[o:o + GROUP_SIZE])
        ents = [bytearray(d[o + GROUP_SIZE + i * ENTRY_SIZE:o + GROUP_SIZE + (i + 1) * ENTRY_SIZE]) for i in range(cnt)]
        groups.append((g, ents))
    return groups

def write_lit(path, groups):
    """groups = [(main260, [entry300,...]), ...]. LightCount is recomputed (like Quad does)."""
    n = len(groups)
    out = bytearray(struct.pack("<H", n))
    out += bytes([0x2C, len(groups[0][1]) & 0xFF if n else 0])   # unused by the game; same pattern as the sample files
    out += b"\0" * (4 * n)
    for i, (g, ents) in enumerate(groups):
        struct.pack_into("<I", out, 4 + 4 * i, len(out))
        g = bytearray(g); struct.pack_into("<I", g, 4, len(ents))
        out += g
        for e in ents:
            assert len(e) == ENTRY_SIZE
            out += e
    while len(out) % 16: out.append(0xCD)       # real files pad with 0xCD
    open(path, "wb").write(out)

def load_template():
    return parse_lit(TEMPLATE)[0]

# ---------------------------------------------------------------- Main Light
MAIN_FIELDS = {  # name: (offset, kind)
    "scroll_rgb": (0x00, "rgb"), "scroll_a": (0x03, "B"),
    "fog_type": (0x08, "B"), "fog_start": (0x0C, "f"), "fog_end": (0x10, "f"), "fog_rgb": (0x14, "rgb"), "fog_a": (0x17, "B"),
    "mfog_type": (0x18, "B"), "mfog_start": (0x1C, "f"), "mfog_end": (0x20, "f"), "mfog_rgb": (0x24, "rgb"), "mfog_a": (0x27, "B"),
    "focus_dist": (0x28, "I"), "focus_level": (0x2C, "H"), "focus_mode": (0x2E, "B"), "blur_rate": (0x2F, "B"),
    "tune_target": (0x30, "B"), "tune_light": (0x34, "rgb"), "tune_amb": (0x38, "rgb"), "tune_eff": (0x3C, "rgb"),
    "model_tev": (0x40, "B"), "player_tev": (0x41, "B"), "far_play": (0x44, "f"),
    "wind_dir": (0xEC, "B"), "wind_pow": (0xED, "B"), "wind_freq": (0xEE, "B"),
    "blur_type": (0xF0, "B"), "blur_pow": (0xF1, "B"), "lod_min": (0xF2, "B"), "lod_max": (0xF3, "B"),
    "aniso": (0xF4, "B"), "contrast_lvl": (0xF5, "B"), "contrast_pow": (0xF6, "B"), "contrast_bias": (0xF7, "B"),
    "lod_bias": (0xF8, "f"), "amb_em_rgb": (0xFC, "rgb"), "amb_esp_rgb": (0x100, "rgb"),
}
def _put(buf, off, kind, v):
    if kind == "rgb": buf[off:off + 3] = bytes(int(x) & 255 for x in v)
    elif kind == "f": struct.pack_into("<f", buf, off, float(v))
    else: struct.pack_into("<" + kind, buf, off, int(v))

def build_main(base=None, **kw):
    """Starts from the known-good Main Light of the user's 0000.LIT, then overrides fields.
    Fog also copied to Mirror Fog unless mfog_* given."""
    g = bytearray(base) if base is not None else bytearray(load_template()[0])
    if any(k.startswith("fog_") for k in kw):
        for k in ("type", "start", "end", "rgb"):
            if "fog_" + k in kw and "mfog_" + k not in kw: kw["mfog_" + k] = kw["fog_" + k]
    for k, v in kw.items():
        if k not in MAIN_FIELDS: raise KeyError("unknown main field " + k)
        off, kind = MAIN_FIELDS[k]; _put(g, off, kind, v)
    return g

# Starting points - tune in game. Distances in game units.
FOG_PRESETS = {   # fog_end in game units. REAL game rooms: fogged rooms have End min 33k, p25 104k, median 175k -> these presets are denser than any original room on purpose
    "silent_hill": dict(fog_type=5, fog_start=-1024, fog_end=15000, fog_rgb=(150, 150, 148), scroll_rgb=(26, 26, 28), model_tev=0),
    "dense_white": dict(fog_type=5, fog_start=-512, fog_end=10000, fog_rgb=(200, 200, 205), scroll_rgb=(30, 30, 32), model_tev=0),
    "night_blue":  dict(fog_type=5, fog_start=-4096, fog_end=40000, fog_rgb=(8, 12, 30), scroll_rgb=(2, 4, 14), model_tev=0),
    "dark_horror": dict(fog_type=5, fog_start=-4096, fog_end=30000, fog_rgb=(10, 6, 6), scroll_rgb=(8, 3, 3), model_tev=0),
    "blood_red":   dict(fog_type=5, fog_start=-2048, fog_end=25000, fog_rgb=(70, 8, 8), scroll_rgb=(20, 3, 3), model_tev=0),
    "clear_day":   dict(fog_type=5, fog_start=-4096, fog_end=175000, fog_rgb=(150, 170, 190), scroll_rgb=(70, 70, 70), model_tev=1),
}
DENSITY = {"light": 1.8, "medium": 1.0, "dense": 0.55, "heavy": 0.35}      # RELATIVE multipliers (used by retone)
DENSITY_END = {"light": 120000.0, "medium": 60000.0, "dense": 30000.0, "heavy": 15000.0}   # ABSOLUTE FogEnd for `main --density` (real: min 33k, median 175k)

_GAME_MAIN = None
def game_main(name):
    """Main Light (260 bytes) of a real game LIT: name like 'r10c_02' or just 'r10c'."""
    import json
    global _GAME_MAIN
    if _GAME_MAIN is None: _GAME_MAIN = json.load(open(os.path.join(HERE, "..", "assets", "data", "game_main_lights.json")))
    hits = [k for k in _GAME_MAIN if k == name] or [k for k in _GAME_MAIN if k.startswith(name)]
    if not hits: raise KeyError("no game LIT '%s' (try e.g. r10c_02; see calib --rooms)" % name)
    return bytearray(bytes.fromhex(_GAME_MAIN[hits[0]])), hits[0]

# ---------------------------------------------------------------- Light Entry
ENTRY_FIELDS = {
    "active": (0x00, "B"), "type": (0x01, "B"), "attr": (0x02, "B"), "mask": (0x03, "B"),
    "px": (0x04, "f"), "py": (0x08, "f"), "pz": (0x0C, "f"), "radius": (0x10, "f"),
    "rgb": (0x14, "rgb"), "a": (0x17, "B"), "intensity": (0x18, "f"),
    "parent": (0x1C, "B"), "subgroup": (0x1D, "B"), "attrib": (0x1E, "B"), "priority": (0x1F, "B"),
    "parent_id": (0x20, "H"), "part": (0x22, "H"),
    "dx": (0x2C, "f"), "dy": (0x30, "f"), "dz": (0x34, "f"), "cutoff": (0x38, "f"), "edge": (0x3C, "f"),
}
def build_entry(**kw):
    e = bytearray(ENTRY_SIZE)
    base = dict(active=7, type=2, attr=0, mask=0x57, a=0x80, priority=3, intensity=1.0)
    base.update(kw)
    for k, v in base.items():
        if k not in ENTRY_FIELDS: raise KeyError("unknown entry field " + k)
        off, kind = ENTRY_FIELDS[k]; _put(e, off, kind, v)
    return e

# ModelReach / Light Mask bits (from the user's own in-game tests; bits 0x04/0x08 are unknown, 0x80 behaves like 0)
MASK_BITS = {"leon": 0x01, "enemies": 0x02, "stage": 0x10, "items": 0x20, "ashley": 0x40}
def mask(*names):
    m = 0
    for n in names:
        m |= MASK_BITS[n] if isinstance(n, str) else int(n)
    return m
def mask_words(m):
    w = [n for n, b in (("Leon", 1), ("enemies", 2), ("stage+ETM+3D effects", 0x10), ("ITM models", 0x20), ("Ashley", 0x40)) if m & b]
    unk = [hex(b) for b in (4, 8) if m & b]
    return (" + ".join(w) if w else "nothing") + ((" (unknown bits " + ",".join(unk) + ")") if unk else "")
ORIGIN = {"head": 0, "waist": 4}     # Part number (u16 @0x22): 0 = head, 4 = waist (user-tested)

# Leon flashlight reference = first Entry of the user's 0000.LIT
REF = dict(radius=40000.0, intensity=20.5, cutoff=15.0, edge=4096.0)
RANGE = {"very_near": 0.25, "near": 0.5, "medium": 1.0, "far": 1.6, "very_far": 2.5}          # x reference radius
WIDTH = {"very_narrow": 7.0, "narrow": 10.0, "normal": 15.0, "wide": 30.0, "very_wide": 60.0}  # cone degrees
POWER = {"very_weak": 0.25, "weak": 0.5, "normal": 1.0, "strong": 1.6, "very_strong": 2.5}    # x reference intensity

def flashlight(range_=None, width=None, power=None, color=(255, 255, 255), mode="single", flashlight_attr=False, origin="waist", affects=None):
    """mode 'single' -> 1 entry (mask 0x73 like the reference).
       mode 'multi'  -> 3 entries: stage+items (0x30), enemies+sub chars (0x42), Leon himself (0x01).
       range_/width/power: preset name, or a number (range = absolute radius, width = degrees, power = absolute intensity)."""
    r = float(range_) if isinstance(range_, (int, float)) else REF["radius"] * RANGE.get(range_, 1.0)
    w = float(width) if isinstance(width, (int, float)) else WIDTH.get(width, REF["cutoff"])
    inten = float(power) if isinstance(power, (int, float)) else REF["intensity"] * POWER.get(power, 1.0)
    part = ORIGIN[origin] if isinstance(origin, str) else int(origin)
    common = dict(type=6, parent=1, part=part, parent_id=0, dz=1.0, rgb=color, a=0xFF, priority=3,
                  radius=r, cutoff=w, edge=REF["edge"], attrib=4 if flashlight_attr else 0)
    if mode == "single":
        return [build_entry(mask=mask(*affects) if affects else 0x73, intensity=inten, **common)]
    return [build_entry(mask=0x30, intensity=inten, **common),                       # stage+ETM+3D effects + ITM
            build_entry(mask=0x42, intensity=inten * 0.8, **common),                 # Ashley + enemies
            build_entry(mask=0x01, intensity=inten * 0.5, **dict(common, radius=r * 0.5))]   # Leon

# ---------------------------------------------------------------- output formats
def quad_line(b): return bytes(b).hex().upper()
def _i32(b, o): return struct.unpack_from("<I", b, o)[0]
def _f(b, o): return struct.unpack_from("<f", b, o)[0]
def _hx(v): return "0x%X" % v

def sop_main(g):
    L = ["# Main Light", ""]
    for i, n in enumerate("RGBA"): L.append("ColorTone_%s = %d" % (n, g[i]))
    L.append("LightCount = %d" % _i32(g, 4))
    for o in (8, 12, 16, 20, 24, 28, 32, 36, 40): L.append("Offset[%d..%d] = %s" % (o, o + 3, _hx(_i32(g, o))))
    L += ["Offset[44] = %s" % _hx(g[44]), "Offset[45] = %s" % _hx(g[45]), "Offset[46] = %s" % _hx(g[46]), "MotionBlur = %d" % g[47]]
    for o in (48, 52, 56, 60): L.append("Offset[%d..%d] = %s" % (o, o + 3, _hx(_i32(g, o))))
    L += ["OtherModelsLighting = %d" % g[64], "LeonAshleyLighting = %d" % g[65], "Offset[66] = %d" % g[66], "Offset[67] = %d" % g[67]]
    for o in range(68, 260, 4): L.append("Offset[%d..%d] = %s" % (o, o + 3, _hx(_i32(g, o))))
    return "\n".join(L) + "\n"

def parse_sop_main(text):
    g = bytearray(GROUP_SIZE)
    for line in text.splitlines():
        m = re.match(r"\s*(ColorTone_([RGBA])|LightCount|MotionBlur|OtherModelsLighting|LeonAshleyLighting)\s*=\s*(\S+)", line)
        if m:
            v = int(m.group(3), 0)
            if m.group(2): g["RGBA".index(m.group(2))] = v
            elif m.group(1) == "LightCount": struct.pack_into("<I", g, 4, v)
            elif m.group(1) == "MotionBlur": g[47] = v
            elif m.group(1) == "OtherModelsLighting": g[64] = v
            else: g[65] = v
            continue
        m = re.match(r"\s*Offset\[(\d+)(?:\.\.(\d+))?\]\s*=\s*(\S+)", line)
        if m:
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
            g[a:b + 1] = int(m.group(3), 0).to_bytes(b - a + 1, "little")
    return g

def sop_entry(e, idx):
    L = ["# Light %d" % idx, "",
         "Category = %d" % e[0], "Type = %d" % e[1], "SubType = %d" % e[2], "ModelReach = %s" % _hx(e[3]),
         "Position_X = %.6f" % _f(e, 4), "Position_Y = %.6f" % _f(e, 8), "Position_Z = %.6f" % _f(e, 12),
         "Range = %.6f" % _f(e, 16), "Color_R = %d" % e[20], "Color_G = %d" % e[21], "Color_B = %d" % e[22], "Color_A = %d" % e[23],
         "Intensity = %.6f" % _f(e, 24), "Offset[28..31] = %s" % _hx(_i32(e, 28)),
         "PopInType6 = %s" % _hx(_i32(e, 32)), "Offset[36..39] = %s" % _hx(_i32(e, 36)), "Offset[40..43] = %s" % _hx(_i32(e, 40)),
         "PopInType2_Position_X2 = %s" % _hx(_i32(e, 44)), "Position_Y2 = %s" % _hx(_i32(e, 48)),
         "Position_Z2 = %s" % _hx(_i32(e, 52)), "Range2 = %s" % _hx(_i32(e, 56)), "PopInType3 = %s" % _hx(_i32(e, 60))]
    for o in range(64, 300, 4): L.append("Offset[%d..%d] = %s" % (o, o + 3, _hx(_i32(e, o))))
    return "\n".join(L) + "\n"

def parse_sop_entry(text):
    e = bytearray(ENTRY_SIZE)
    names = {"Category": (0, 1), "Type": (1, 1), "SubType": (2, 1), "ModelReach": (3, 1), "Color_R": (20, 1), "Color_G": (21, 1),
             "Color_B": (22, 1), "Color_A": (23, 1), "PopInType6": (32, 4), "PopInType2_Position_X2": (44, 4), "Position_Y2": (48, 4),
             "Position_Z2": (52, 4), "Range2": (56, 4), "PopInType3": (60, 4)}
    fl = {"Position_X": 4, "Position_Y": 8, "Position_Z": 12, "Range": 16, "Intensity": 24}
    for line in text.splitlines():
        m = re.match(r"\s*([A-Za-z_0-9]+)\s*=\s*(\S+)", line)
        if m and m.group(1) in names:
            o, n = names[m.group(1)]; e[o:o + n] = int(m.group(2), 0).to_bytes(n, "little"); continue
        if m and m.group(1) in fl: struct.pack_into("<f", e, fl[m.group(1)], float(m.group(2))); continue
        m = re.match(r"\s*Offset\[(\d+)(?:\.\.(\d+))?\]\s*=\s*(\S+)", line)
        if m:
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
            e[a:b + 1] = int(m.group(3), 0).to_bytes(b - a + 1, "little")
    return e

def emit(items, fmt):
    """items: list of ('main'|'entry', bytes). fmt: sop | quad | both."""
    out = []; idx = 0
    for kind, b in items:
        title = "Main Light" if kind == "main" else "Light Entry %d" % idx
        if fmt in ("sop", "both"): out.append(sop_main(b) if kind == "main" else sop_entry(b, idx))
        if fmt in ("quad", "both"):
            out.append("%s (%d bytes = %d hex chars) - paste into Line array:\n%s\n" % (title, len(b), len(b) * 2, quad_line(b)))
        if kind == "entry": idx += 1
    return "\n".join(out)

# ================================================================= generic lights (all types) + fire
import math
LIGHT_TYPES = {0: "constant", 1: "linear", 2: "quadratic (point)", 3: "spot", 4: "custom (CA/CK raw)", 5: "parallel (sky/sun)",
               6: "spot + quadratic", 7: "local ambient"}
ATTR_IDS = {"none": 0, "flicker": 1, "wave": 2, "rotate": 3, "shadow": 4, "path": 5, "fade": 6, "shine": 7}

def _norm(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return tuple(x / n for x in v)

def light(type=2, pos=(0, 0, 0), radius=3000.0, intensity=1.0, rgb=(255, 255, 255), a=0x80, mask=0x57,
          flicker=None, wave=None, rotate=None, fade=None, shine=None,
          direction=None, cutoff=None, edge=0.0, smooth=None, ets=None, parent=None, part=0, priority=3, ets_offset=(0, 0, 0)):
    """Generic Light Entry (UHD, 300 bytes).
    type 0..7 (LIGHT_TYPES).  Attribute params (game: LightFuncTbl, see Re4Lit/LitAnimation.cs):
      flicker=amount (signed byte; every tick a random value in [-amount, amount) is added to R,G,B)
      wave=(centre, range, speed_hz, phase_rad)   colour *= sin(phase)*range + centre
      rotate=(rx, ry, rz) radians per tick applied to the spot direction (type 3/6)
      fade=(start 0..1, speed per tick)           colour *= fade
      shine=((rx,ry,rz), (sx,sy,sz)) radians, radians/tick; drives a parallel light (type 5)
    direction: types 3/4/6 = unit vector (normalised here); type 5 = direction * 1,000,000 (as in the game's own sky lights).
    ets: bind the light to ETS model id (Parent=3, ParentID=id); the position then becomes an OFFSET from the model (ets_offset, default 0,0,0)."""
    kw = dict(type=type, px=pos[0], py=pos[1], pz=pos[2], radius=radius, intensity=intensity, rgb=rgb, a=a, mask=mask, priority=priority, part=part)
    e = build_entry(**kw)
    if ets is not None:
        e[0x1C] = 3; struct.pack_into("<H", e, 0x20, int(ets)); struct.pack_into("<3f", e, 4, *[float(x) for x in ets_offset])
    elif parent is not None:
        e[0x1C] = parent
    if type in (3, 4, 6) and direction is not None:
        struct.pack_into("<3f", e, 0x2C, *_norm(direction))
    if type == 5 and direction is not None:
        struct.pack_into("<3f", e, 0x2C, *[c * 1000000.0 for c in _norm(direction)])
    if type in (3, 6):
        struct.pack_into("<2f", e, 0x38, float(cutoff if cutoff is not None else 20.0), float(edge))
    if type in (2, 7) and smooth is not None:
        struct.pack_into("<f", e, 0x2C, float(smooth))
    if flicker is not None:
        e[2] = 1; e[0x6C:0x70] = bytes(list(rgb) + [0x80]); e[0x70] = int(flicker) & 0x7F
    elif wave is not None:
        e[2] = 2; struct.pack_into("<4f", e, 0x6C, *[float(x) for x in wave])
    elif rotate is not None:
        e[2] = 3; struct.pack_into("<3f", e, 0x6C, *[float(x) for x in rotate])
    elif fade is not None:
        e[2] = 6; struct.pack_into("<2f", e, 0x6C, *[float(x) for x in fade])
    elif shine is not None:
        e[2] = 7; struct.pack_into("<3f", e, 0x6C, *shine[0]); struct.pack_into("<3f", e, 0x78, *shine[1])
    return e

# Fire presets - CALIBRATED on the real game (157 LITs + 111 ETS, see references/game_calibration.md).
# name: (rgb, radius, intensity, flicker amount, ModelReach mask, ETS lift Y)   [real source in brackets]
FIRE = {
    "match":     ((207, 182, 125), 1250.0, 1.5, 12, 0x57, 0),       # [non-ETS flicker lights r<1800, median]
    "candle":    ((254, 219, 173), 2200.0, 1.3, 10, 0x53, 300),     # [ETS 0x10 Candle B: col FEDBAD r~2200 i1.3 mask 0x53 offY~300; real candles are mostly STEADY]
    "candle_a":  ((255, 195, 120), 4500.0, 1.4, 0, 0x12, 0),        # [ETS 0x0B Candle A: steady]
    "oil_lamp":  ((233, 206, 157), 5900.0, 2.4, 13, 0x57, -360),    # [ETS 0x0A Lantern: flicker 13, offY -360]
    "torch":     ((255, 195, 135), 4500.0, 1.0, 10, 0x57, 220),     # [ETS 0x14 Torch top: FFC387 r4500 i1 flicker 10 offY~220]
    "torch_b":   ((255, 203, 158), 4000.0, 1.2, 11, 0x57, 400),     # [ETS 0x19 Torch top: FFCB9E r4000 flicker 11 offY~400]
    "fireplace": ((225, 198, 150), 8700.0, 0.9, 14, 0x57, 0),       # [non-ETS flicker lights r7000-12000]
    "campfire":  ((240, 182, 135), 19500.0, 0.9, 10, 0x57, 0),      # [non-ETS flicker lights r>12000]
    "lamp":      ((166, 156, 121), 5200.0, 1.0, 0, 0x57, 0),        # [ETS 0x0C "Green Light": really a warm steady lamp, colours A69C79/D4E3B5/FFEDC2]
    "lamp_big":  ((208, 193, 148), 6000.0, 4.8, 0, 0x55, -1620),    # [ETS 0x1C Unknown Light]
}
SIZE = {"tiny": 0.5, "small": 0.7, "normal": 1.0, "big": 1.5, "huge": 2.2}
STRENGTH = {"dim": 0.6, "normal": 1.0, "bright": 1.6, "very_bright": 2.4}
FLICKER = {"steady": 0.0, "soft": 0.5, "normal": 1.0, "wild": 2.0}
WARMTH = {"yellow": 0.0, "orange": 0.35, "deep_orange": 0.65, "red": 1.0}   # 0..1: removes G and B

def fire(kind="candle", pos=(0, 0, 0), ets=None, size="normal", strength="normal", flicker="normal", warmth=None,
         glow=False, mask=0x57, ets_offset=None):
    """Fire-like light. Returns 1 entry (Type 2 + Flicker) or 2 with glow=True (+ a wide, faint, redder Type 2 fill, no flicker).
    NOTE every object takes at most 8 lights (cLightMgr picks the first 8 in LIT order), so glow=True spends one more slot."""
    rgb, rad, inten, fl, kmask, lift = FIRE[kind]
    if mask == 0x57: mask = kmask
    if ets is not None and ets_offset is None: ets_offset = (0, lift, 0)
    if ets_offset is None: ets_offset = (0, 0, 0)
    num = lambda t, v: float(v) if isinstance(v, (int, float)) else t[v]
    rad *= num(SIZE, size); inten *= num(STRENGTH, strength)
    amount = min(127, int(round(fl * num(FLICKER, flicker))))
    if warmth is not None:
        w = num(WARMTH, warmth); rgb = (rgb[0], int(rgb[1] * (1 - 0.35 * w)), int(rgb[2] * (1 - 0.6 * w)))
    main = light(2, pos, rad, inten, rgb, mask=mask, flicker=amount if amount > 0 else None, ets=ets, ets_offset=ets_offset)
    out = [main]
    if glow:
        grgb = (rgb[0], int(rgb[1] * 0.72), int(rgb[2] * 0.45))
        out.append(light(2, pos, rad * 2.2, inten * 0.28, grgb, mask=mask, ets=ets, ets_offset=ets_offset))
    return out


# ================================================================= natural variation
def vary_entry(e, vary, rng):
    """Jitter a generated light like a hand-tuned room: radius +-50%*vary, intensity +-35%*vary, colour +-12*vary per channel,
    flicker amount +-50%*vary, ETS height offset +-40*vary. vary=0 -> unchanged. Deterministic for a given rng."""
    if vary <= 0: return e
    u = lambda: rng.uniform(-1, 1)
    r = struct.unpack_from("<f", e, 0x10)[0]
    if r > 0: struct.pack_into("<f", e, 0x10, max(300.0, r * (1 + 0.5 * vary * u())))
    i = struct.unpack_from("<f", e, 0x18)[0]; struct.pack_into("<f", e, 0x18, max(0.05, i * (1 + 0.35 * vary * u())))
    e[0x14:0x17] = bytes(max(0, min(255, int(round(c + 12 * vary * u())))) for c in e[0x14:0x17])
    if e[2] == 1:
        e[0x6C:0x6F] = e[0x14:0x17]; e[0x70] = max(1, min(127, int(round(e[0x70] * (1 + 0.5 * vary * u())))))
    if e[0x1C] == 3:
        y = struct.unpack_from("<f", e, 8)[0]; struct.pack_into("<f", e, 8, y + 40 * vary * u())
    return e
