"""lint.py - check a .LIT for mistakes + explain it in words (en / ar)."""
import struct, math
import relit as R

def _f(b, o): return struct.unpack_from("<f", b, o)[0]
def _bad(x): return not math.isfinite(x)

def lint(path, groups=(0,)):
    out = []   # (level, where, message)
    d = open(path, "rb").read(); n = struct.unpack_from("<H", d, 0)[0]
    if n == 0: out.append(("ERROR", "file", "0 groups"))
    G = R.parse_lit(path)
    hdr = d[3]
    for gi in groups:
        if gi >= len(G): out.append(("ERROR", "group %d" % gi, "does not exist")); continue
        g, ents = G[gi]; W = "group %d" % gi
        ft = g[8]; fs, fe = _f(g, 0x0C), _f(g, 0x10)
        if ft not in (0, 2, 4, 5, 6, 7): out.append(("WARN", W + " fog", "FogType %d is not a known GX fog type (0,2,4,5,6,7)" % ft))
        if ft and (_bad(fs) or _bad(fe)): out.append(("ERROR", W + " fog", "FogStart/FogEnd is NaN/inf"))
        elif ft and fe <= fs: out.append(("ERROR", W + " fog", "FogEnd (%.0f) <= FogStart (%.0f)" % (fe, fs)))
        elif ft and fe < 1000: out.append(("WARN", W + " fog", "FogEnd %.0f is very short (< 1000)" % fe))
        if g[0x40] > 2 or g[0x41] > 2: out.append(("WARN", W, "Tev scale values should be 0..2 (got %d/%d)" % (g[0x40], g[0x41])))
        if g[0:3] == b"\0\0\0" and ft == 0: out.append(("INFO", W, "no fog and scroll colour is black"))
        if struct.unpack_from("<I", g, 4)[0] != len(ents): out.append(("INFO", W, "LightCount field differs (the editor/relit recompute it)"))
        import flashlight as FL
        cands = FL.candidates(ents)
        if gi == 0:
            for i in cands:
                for lv, rule, msg, _fix in FL.check(ents[i]):
                    out.append(("WARN" if lv == "ERROR" else lv, "%s light %d flashlight" % (W, i), "[%s] %s  (if this is Leon's flashlight; run `flashcheck` for details)" % (rule, msg)))
            if not cands: out.append(("INFO", W, "no Leon flashlight found in group 0 (only group 0 counts; use `flashcheck --entry N` if one of your lights is meant as the flashlight)"))
        elif cands: out.append(("INFO", W, "flashlight-like lights %s are NOT in group 0: they have no effect" % cands))
        etsids = {}
        for i, e in enumerate(ents):
            P = "%s light %d" % (W, i); t, a, m = e[1], e[2], e[3]
            rad, inten = _f(e, 0x10), _f(e, 0x18); pos = struct.unpack_from("<3f", e, 4); dv = struct.unpack_from("<3f", e, 0x2C)
            if e[0] == 5: out.append(("INFO", P, "disabled slot (Active=5)")); continue
            if e[0] != 7: out.append(("WARN", P, "Active byte is %d (expected 7 on / 5 off)" % e[0]))
            if t > 7: out.append(("ERROR", P, "Type %d is invalid (0..7)" % t)); continue
            if a > 7: out.append(("ERROR", P, "Attribute/SubType %d is invalid (0..7)" % a))
            if any(_bad(x) for x in pos + (rad, inten) + dv): out.append(("ERROR", P, "NaN/inf in position/radius/intensity/direction")); continue
            if (m & 0x73) == 0: out.append(("WARN", P, "ModelReach mask 0x%02X lights nothing known (Leon 1, enemies 2, stage 0x10, items 0x20, Ashley 0x40)" % m))
            if e[0x14:0x17] == b"\0\0\0": out.append(("WARN", P, "colour is black"))
            if inten <= 0: out.append(("WARN", P, "intensity %.2f <= 0" % inten))
            elif inten > 32 and not (e[0x1C] == 1 and t in (3, 6)): out.append(("INFO", P, "intensity %.1f is above anything in the original game (max ~30)" % inten))
            if rad < 0: out.append(("ERROR", P, "negative radius"))
            elif rad == 0 and t in (1, 2, 3, 6): out.append(("INFO", P, "radius 0 = reaches everything"))
            if t in (3, 6, 4):
                ln = math.sqrt(sum(x * x for x in dv))
                if abs(ln - 1) > 0.2: out.append(("WARN", P, "direction length %.3f (should be ~1; game/tutorial: keep values within +-1)" % ln))
            if t in (3, 6):
                c = _f(e, 0x38)
                if c <= 0 or c > 180: out.append(("WARN", P, "cone angle %.1f deg is outside (0,180]" % c))
            if t == 5:
                ln = math.sqrt(sum(x * x for x in dv))
                if ln < 1000: out.append(("WARN", P, "parallel light direction magnitude %.1f; the game's own sky lights use ~1,000,000" % ln))
            if a == 1 and e[0x70] == 0: out.append(("INFO", P, "Flicker with amount 0 does nothing"))
            if a == 1 and e[0x70] > 60: out.append(("INFO", P, "Flicker amount %d is very strong (originals 10-30)" % e[0x70]))
            if a == 3 and t not in (3, 6): out.append(("WARN", P, "Spot Rotate on type %d (only meaningful for spot 3/6)" % t))
            if a == 7 and t != 5: out.append(("WARN", P, "Shine on type %d (meant for parallel type 5)" % t))
            if a == 6 and _f(e, 0x70) == 0: out.append(("INFO", P, "Fade speed 0 does nothing"))
            if e[0x1C] == 3:
                k = struct.unpack_from("<H", e, 0x20)[0]
                if k == 0: out.append(("INFO", P, "Parent 3 with ParentID 0 = ETS_ID 0 (valid only if the ETS has a model with id 0; the game uses it)"))
                etsids.setdefault(k, []).append(i)
        for k, v in etsids.items():
            if k and len(v) > 1: out.append(("INFO", W, "ETS id %d is used by lights %s" % (k, v)))
        # 8-light limit: each object takes only the first 8 covering lights in LIT order
        pts = [(i, e) for i, e in enumerate(ents) if e[0x1C] == 0 and e[1] in (1, 2, 3, 4, 6) and _f(e, 0x10) > 0]
        for i, e in pts:
            p = struct.unpack_from("<3f", e, 4); cov = [j for j, f in pts if math.dist(p, struct.unpack_from("<3f", f, 4)) < _f(f, 0x10) and (f[3] & e[3])]
            if len(cov) > 8: out.append(("WARN" if len(cov) > 12 else "INFO", "%s light %d" % (W, i), "%d lights cover this spot; an object takes only the first 8 in LIT order, later ones (%s...) are ignored there" % (len(cov), cov[8:11])))
    return out

# ---------------------------------------------------------------- explain
FOGN = {0: "none", 2: "linear", 4: "exponential", 5: "exponential squared", 6: "reverse exponential", 7: "reverse exp squared"}
TYPEN = {0: "constant", 1: "linear", 2: "point (quadratic)", 3: "spot", 4: "custom", 5: "parallel (sun/moon/sky)", 6: "spot+quadratic", 7: "local ambient"}
ATTRN = {0: "", 1: "flickers", 2: "pulses (wave)", 3: "spot rotates", 4: "casts shadow", 5: "follows a path", 6: "fades", 7: "shines (rotating)"}
def _hue(rgb):
    r, g, b = [x / 255 for x in rgb]; mx, mn = max(r, g, b), min(r, g, b)
    if mx < 0.12: return "very dark"
    if mx - mn < 0.12: return "white/grey"
    if mx == r: h = ((g - b) / (mx - mn)) % 6
    elif mx == g: h = (b - r) / (mx - mn) + 2
    else: h = (r - g) / (mx - mn) + 4
    h *= 60; return "red" if h < 18 or h >= 340 else "orange" if h < 40 else "yellow" if h < 65 else "green" if h < 170 else "cyan" if h < 200 else "blue" if h < 260 else "purple"
def _reach(m): return R.mask_words(m)

def explain_entry(e):
    t, a, m = e[1], e[2], e[3]; rad, inten = _f(e, 0x10), _f(e, 0x18); rgb = tuple(e[0x14:0x17]); hue = _hue(rgb)
    warm = rgb[0] >= 180 and rgb[0] >= rgb[1] >= rgb[2] and rgb[2] <= 0.8 * rgb[0]
    dv = struct.unpack_from("<3f", e, 0x2C); pos = tuple(round(x) for x in struct.unpack_from("<3f", e, 4))
    if e[0x1C] == 1 and t in (3, 6): kind = "Leon's flashlight (cone %.0f deg, range %.0f)" % (_f(e, 0x38), rad)
    elif t == 5: kind = "sun/moon/sky-style parallel light from direction (%.2f, %.2f, %.2f)" % tuple(x / (math.sqrt(sum(y * y for y in dv)) or 1) for x in dv)
    elif t in (3, 6): kind = "%s spot %s, cone %.0f deg%s" % (hue, "pointing down (ceiling/window)" if dv[1] < -0.7 else "pointing sideways", _f(e, 0x38), "")
    elif a == 1 and warm: kind = "fire-like light (%s)" % ("candle/match sized" if rad < 3500 else "torch/lamp sized" if rad < 7500 else "large fire")
    elif t in (1, 2): kind = "%s point light" % hue
    elif t == 7: kind = "local ambient light"
    else: kind = "%s light" % TYPEN.get(t, t)
    bits = [kind, "radius %.0f, intensity %.2f" % (rad, inten)]
    if a: bits.append(ATTRN[a] + (" (amount %d)" % e[0x70] if a == 1 else ""))
    bits.append("lights: " + _reach(m))
    if e[0x1C] == 1: bits.append("attached to Leon")
    elif e[0x1C] == 3: bits.append("attached to ETS model id %d" % struct.unpack_from("<H", e, 0x20)[0])
    else: bits.append("at %s" % (pos,))
    return "; ".join(bits)

def explain(path, groups=(0,)):
    L = []
    for gi in groups:
        g, ents = R.parse_lit(path)[gi]
        ft = g[8]; fs, fe = _f(g, 0x0C), _f(g, 0x10)
        L.append("Group %d - Main Light: ambient/scroll RGB %s; fog %s %s; model brightness %dx; %d lights" % (
            gi, tuple(g[0:3]), FOGN.get(ft, ft), "(%s, %.0f..%.0f)" % (_hue(g[0x14:0x17]), fs, fe) if ft else "", [1, 2, 4][min(g[0x40], 2)], len(ents)))
        for i, e in enumerate(ents): L.append("  %2d. %s" % (i, explain_entry(e)))
    return "\n".join(L)
