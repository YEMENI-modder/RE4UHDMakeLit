"""etslights.py - read an UHD .ETS and create lights bound to its models (Parent 3 + ParentID = ETS_ID).
ETS (UHD, from Re4QuadRemake FileManager.LoadFileETS_UHD): 16-byte header (u16 count), then count x 40-byte lines:
  0x00 u16 EtcModelID | 0x02 u16 ETS_ID | 0x04/08/0C f32 scale XYZ | 0x10/14/18 f32 angle XYZ | 0x1C/20/24 f32 position XYZ.
A LIT entry with Parent=3 follows the ETS line whose ETS_ID equals its ParentID (NOT the line index)."""
import struct, json, os, math, random
import relit as R

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, "..", "assets", "data", "EtcModelObjInfoList.json")

def parse_ets(path):
    d = open(path, "rb").read(); n = struct.unpack_from("<H", d, 0)[0]; out = []
    for i in range(n):
        o = 16 + 40 * i
        if o + 40 > len(d): break
        out.append(dict(line=i, model=struct.unpack_from("<H", d, o)[0], ets_id=struct.unpack_from("<H", d, o + 2)[0],
                        scale=struct.unpack_from("<3f", d, o + 4), angle=struct.unpack_from("<3f", d, o + 16), pos=struct.unpack_from("<3f", d, o + 28)))
    return out

def names(path=JSON):
    return {int(o["GameId"], 16): o["Name"].strip() for o in json.load(open(path, encoding="utf-8-sig"))["ObjInfos"]}

# model id -> (recipe, default flame offset Y in game units). Offsets are GUESSES (model origin vs flame height unknown) - override with --lift.
RECIPES = {   # model id -> recipe (relit.FIRE key). Values measured on the real game, see references/game_calibration.md
    0x0B: "candle_a", 0x10: "candle", 0x0A: "oil_lamp", 0x14: "torch", 0x19: "torch_b", 0x0C: "lamp", 0x1C: "lamp_big",
}
WINDOWS = {0x00, 0x1D, 0x2C, 0x55, 0x56, 0x57, 0x58, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F, 0x60}

def make(path, kinds=None, windows=False, unknown=False, glow=False, lift=None, size="normal", strength="normal", flicker="normal", warmth=None, vary=0.0, seed=1):
    nm = names(); rows = []; ents = []; seen = {}
    for L in parse_ets(path):
        m = L["model"]; label = nm.get(m, "model 0x%04X" % m)
        if m in RECIPES: kind = RECIPES[m]
        elif m in WINDOWS and windows: kind = "window"
        else: rows.append((L, label, None, "no light recipe" + (" (windows: use --windows)" if m in WINDOWS else ""))); continue
        if kinds and kind not in kinds: rows.append((L, label, kind, "skipped (not in --kinds)")); continue
        if kind == "lamp_big" and not unknown: rows.append((L, label, kind, "skipped (use --unknown-lights)")); continue
        if L["ets_id"] in seen: rows.append((L, label, kind, "skipped: ETS_ID %d already has a light (lines %d and %d share it)" % (L["ets_id"], seen[L["ets_id"]], L["line"]))); continue
        seen[L["ets_id"]] = L["line"]; sid = L["ets_id"]
        off = (0, lift, 0) if lift is not None else None
        if kind in R.FIRE: es = R.fire(kind, (0, 0, 0), sid, size, strength, flicker, warmth, glow, ets_offset=off)
        else: es = [R.light(2, (0, 0, 0), 6000.0, 0.6, (150, 175, 220), mask=0x57, ets=sid, ets_offset=off or (0, 0, 0))]   # window: soft cold fill (direction unknown)
        o = tuple(round(x) for x in struct.unpack_from("<3f", es[0], 4))
        rng = random.Random(seed * 100003 + sid)
        for x in es: R.vary_entry(x, vary, rng)
        ents += es; rows.append((L, label, kind, "%d light(s), offset Y %d%s" % (len(es), o[1], "" if lift is not None or kind == "window" else " [measured in game]")))
    return rows, ents

def report(rows):
    out = ["line  ETS_ID  model  name -> result"]
    for L, label, kind, res in rows:
        out.append("%4d  %6d  0x%04X  %s -> %s%s" % (L["line"], L["ets_id"], L["model"], label, ("[%s] " % kind) if kind else "", res))
    return "\n".join(out)


def budget(ents, ets_path, base_entries=()):
    """Approximate 8-lights-per-object check. World position = ETS model position + the light's offset (rotation/scale ignored).
    Counts, at each light's position, how many lights cover it (distance < their radius, masks overlap). An object takes only the first 8 in LIT order."""
    pos = {l["ets_id"]: l["pos"] for l in parse_ets(ets_path)}
    items = []
    for tag, group in (("base", base_entries), ("new", ents)):
        for k, e in enumerate(group):
            if e[0] != 7 or e[1] not in (1, 2, 3, 4, 6, 7): continue
            r = struct.unpack_from("<f", e, 0x10)[0]
            if r <= 0: continue
            off = struct.unpack_from("<3f", e, 4)
            if e[0x1C] == 3:
                b = pos.get(struct.unpack_from("<H", e, 0x20)[0])
                if b is None: continue
                p = tuple(b[i] + off[i] for i in range(3)); label = "ETS %d" % struct.unpack_from("<H", e, 0x20)[0]
            elif e[0x1C] == 0: p = off; label = "%s light %d" % (tag, k)
            else: continue
            items.append((p, r, e[3], label))
    worst = (0, None)
    for p, r, m, label in items:
        n = sum(1 for q, r2, m2, _ in items if m2 & m and math.dist(p, q) < r2)
        if n > worst[0]: worst = (n, label)
    return worst, len(items)
