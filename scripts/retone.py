"""retone.py - re-grade an EXISTING .LIT: mood / fog / brightness / tint. Edits group 0 only by default
(most mods keep just group 0). Light entries are tinted/scaled too; Leon's flashlight (Parent 1) is left alone."""
import struct
import relit as R

MOODS = {  # scroll_mul rgb | fog target rgb + mix | fog_end mul | light tint rgb | light intensity mul
    "night":    dict(scroll=(0.35, 0.40, 0.65), fog=(6, 9, 24), mix=0.80, fog_end=1.30, tint=(0.75, 0.85, 1.20), inten=0.80),
    "dusk":     dict(scroll=(0.80, 0.60, 0.55), fog=(70, 40, 40), mix=0.60, fog_end=1.00, tint=(1.15, 0.90, 0.75), inten=0.95),
    "dawn":     dict(scroll=(0.90, 0.80, 0.85), fog=(150, 130, 140), mix=0.55, fog_end=0.80, tint=(1.05, 0.95, 0.95), inten=0.95),
    "overcast": dict(scroll=(0.90, 0.92, 0.95), fog=(140, 145, 150), mix=0.60, fog_end=0.70, tint=(0.95, 0.98, 1.05), inten=0.90),
    "horror":   dict(scroll=(0.45, 0.35, 0.35), fog=(12, 6, 6), mix=0.70, fog_end=0.85, tint=(1.10, 0.85, 0.80), inten=0.85),
    "storm":    dict(scroll=(0.45, 0.50, 0.60), fog=(25, 30, 40), mix=0.70, fog_end=0.65, tint=(0.85, 0.92, 1.10), inten=0.85),
    "day":      dict(scroll=(1.15, 1.15, 1.10), fog=(150, 170, 190), mix=0.40, fog_end=1.50, tint=(1.05, 1.03, 0.98), inten=1.05),
}
def _c(v): return int(max(0, min(255, round(v))))
def _mul(rgb, m): return tuple(_c(rgb[i] * m[i]) for i in range(3))
def _mix(rgb, t, a): return tuple(_c(rgb[i] * (1 - a) + t[i] * a) for i in range(3))

def retone(src, dst, mood=None, brightness=1.0, fog_density=None, fog_color=None, tint=None, warm=0.0,
           light_scale=1.0, include_flashlight=False, group=0, keep_only_group=False, add_fog=None):
    groups = R.parse_lit(src); g, ents = groups[group]; g = bytearray(g); ch = []
    m = MOODS[mood] if mood else dict(scroll=(1, 1, 1), fog=None, mix=0, fog_end=1.0, tint=(1, 1, 1), inten=1.0)
    scroll_m = tuple(x * brightness for x in m["scroll"])
    def note(name, a, b):
        if a != b: ch.append("%s: %s -> %s" % (name, a, b))
    # ---- Main Light
    old = tuple(g[0:3]); g[0:3] = bytes(_mul(old, scroll_m)); note("Scroll/ColorTone RGB", old, tuple(g[0:3]))
    for tag, o_rgb, o_end, o_type in (("Fog", 0x14, 0x10, 0x08), ("MirrorFog", 0x24, 0x20, 0x18)):
        if g[o_type] == 0: continue
        old = tuple(g[o_rgb:o_rgb + 3]); new = old
        if m["fog"]: new = _mix(new, m["fog"], m["mix"])
        if fog_color: new = tuple(fog_color)
        g[o_rgb:o_rgb + 3] = bytes(new); note(tag + " RGB", old, new)
        e0 = struct.unpack_from("<f", g, o_end)[0]; mul = m["fog_end"] * (R.DENSITY[fog_density] if isinstance(fog_density, str) and fog_density in R.DENSITY else (float(fog_density) if fog_density else 1.0))
        e1 = e0 * mul; struct.pack_into("<f", g, o_end, e1); note(tag + " End", round(e0), round(e1))
    if add_fog and g[8] == 0:      # room without fog: create one (absolute FogEnd, like `main --density`)
        col = tuple(fog_color) if fog_color else (_mix((150, 150, 150), m["fog"], m["mix"]) if m["fog"] else (150, 150, 150))
        g[8] = 5; struct.pack_into("<ff", g, 0x0C, -1024.0, R.DENSITY_END[add_fog]); g[0x14:0x17] = bytes(col); g[0x17] = 0xFF
        ch.append("Fog: none -> exp2 -1024..%.0f rgb %s" % (R.DENSITY_END[add_fog], col))
    # ---- Lights
    t = list(m["tint"]); w = float(warm)
    t = [t[0] * (1 + 0.15 * w), t[1], t[2] * (1 - 0.25 * w)]
    if tint: t = [t[i] * tint[i] for i in range(3)]
    inten_mul = m["inten"] * light_scale * (brightness ** 0.5)
    n = 0
    for e in ents:
        if e[0x1C] == 1 and e[1] in (3, 6) and not include_flashlight: continue
        old = tuple(e[0x14:0x17]); new = _mul(old, t); e[0x14:0x17] = bytes(new)
        i0 = struct.unpack_from("<f", e, 0x18)[0]; struct.pack_into("<f", e, 0x18, i0 * inten_mul); n += 1
        if e[2] == 1: e[0x6C:0x6F] = bytes(new)           # keep the flicker colour copy in sync
    if n: ch.append("lights: %d entries tinted x(%.2f,%.2f,%.2f), intensity x%.2f" % (n, t[0], t[1], t[2], inten_mul))
    groups[group] = (g, ents)
    R.write_lit(dst, [groups[group]] if keep_only_group else groups)
    return ch
