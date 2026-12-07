#!/usr/bin/env python3
"""etsbuild.py - write ETS files, plan light positions on a real map, and build a NEW ETS + LIT from a small JSON spec.
ETS (UHD) = u32 count + 12 zero bytes, count x 40-byte lines (u16 model, u16 ets_id, scale xyz, angle xyz, pos xyz in game units), padded with 0xCD to 16."""
import struct, json, os, math, random
import numpy as np
import relit as R, etslights as E

MODEL_OF = {"candle": 0x10, "candle_a": 0x0B, "oil_lamp": 0x0A, "torch": 0x14, "torch_b": 0x19, "lamp": 0x0C, "lamp_big": 0x1C}

def write_ets(path, lines):
    """lines: list of dict(model, ets_id, pos (game units), scale=(1,1,1), angle=(0,0,0))"""
    body = struct.pack("<I", len(lines)) + bytes(12)
    for l in lines:
        body += struct.pack("<HH", l["model"], l["ets_id"]) + struct.pack("<3f", *l.get("scale", (1, 1, 1))) + struct.pack("<3f", *l.get("angle", (0, 0, 0))) + struct.pack("<3f", *l["pos"])
    body += b"\xcd" * ((-len(body)) % 16)
    open(path, "wb").write(body)

# ------------------------------------------------------------------ geometry understanding
def height_maps(M, cell=0.25, max_cells=500):
    """Top-down rasterisation of horizontal-ish triangles. Returns dict(origin, cell, up (max y of up-facing), down (min y of down-facing)), shape (nz, nx)."""
    lo = M.V.reshape(-1, 3).min(0); hi = M.V.reshape(-1, 3).max(0)
    cell = max(cell, max(hi[0] - lo[0], hi[2] - lo[2]) / max_cells)
    nx = int((hi[0] - lo[0]) / cell) + 2; nz = int((hi[2] - lo[2]) / cell) + 2
    up = np.full((nz, nx), -1e9); down = np.full((nz, nx), 1e9)
    A, B, C = M.V[:, 0], M.V[:, 1], M.V[:, 2]; n = np.cross(B - A, C - A); ln = np.linalg.norm(n, axis=-1) + 1e-12; ny = n[:, 1] / ln
    for t in np.nonzero(np.abs(ny) > 0.6)[0]:
        P = M.V[t]; x = (P[:, 0] - lo[0]) / cell; z = (P[:, 2] - lo[2]) / cell
        x0, x1, z0, z1 = int(np.floor(x.min())), int(np.ceil(x.max())), int(np.floor(z.min())), int(np.ceil(z.max()))
        px, pz = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(z0, z1 + 1) + 0.5)
        d = (x[1] - x[0]) * (z[2] - z[0]) - (x[2] - x[0]) * (z[1] - z[0])
        if abs(d) < 1e-12: continue
        w0 = ((x[1] - px) * (z[2] - pz) - (x[2] - px) * (z[1] - pz)) / d; w1 = ((x[2] - px) * (z[0] - pz) - (x[0] - px) * (z[2] - pz)) / d; w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any(): continue
        y = w0 * P[0, 1] + w1 * P[1, 1] + w2 * P[2, 1]; ix = px[m].astype(int); iz = pz[m].astype(int)
        ok = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz); ix, iz, yy = ix[ok], iz[ok], y[m][ok]
        if ny[t] > 0: np.maximum.at(up, (iz, ix), yy)
        else: np.minimum.at(down, (iz, ix), yy)
    return dict(origin=lo, cell=cell, up=up, down=down)

def floor_level(M):
    """main floor height: area-weighted mode of up-facing triangle heights (lowest big one)."""
    A, B, C = M.V[:, 0], M.V[:, 1], M.V[:, 2]; n = np.cross(B - A, C - A); ar = np.linalg.norm(n, axis=-1) / 2; ny = n[:, 1] / (np.linalg.norm(n, axis=-1) + 1e-12)
    m = ny > 0.8; ys = M.V[m].mean(1)[:, 1]; w = ar[m]
    if not len(ys): return float(M.V[:, :, 1].min())
    bins = np.round(ys / 0.2).astype(int); acc = {}
    for b, a in zip(bins, w): acc[b] = acc.get(b, 0) + a
    big = [b for b, a in acc.items() if a >= 0.25 * max(acc.values())]
    return min(big) * 0.2

def plan_ceiling_points(M, count=8, spacing=6.0, drop=0.5, min_h=2.0, max_h=60.0, seed=1, margin=1.5):
    """Walkable cells = floor-level surface with a ceiling above (min_h..max_h editor units higher). Picks `count` well-spread points (farthest-point sampling)
    at ceiling - drop. Returns (list of (x,y,z) editor units, info dict)."""
    hm = height_maps(M); fl = floor_level(M); lo, cell = hm["origin"], hm["cell"]
    nz, nx = hm["up"].shape; zz, xx = np.mgrid[0:nz, 0:nx]
    ceil = hm["down"]; up = hm["up"]
    ok = (np.abs(up - fl) < 0.6) & (ceil < 1e8) & (ceil - fl > min_h) & (ceil - fl < max_h)
    k = int(round(margin / cell))          # keep away from walls: erode the walkable mask by `margin` editor units
    for _ in range(k):
        e = ok.copy(); e[1:, :] &= ok[:-1, :]; e[:-1, :] &= ok[1:, :]; e[:, 1:] &= ok[:, :-1]; e[:, :-1] &= ok[:, 1:]; ok = e
    pts = np.stack([xx[ok] * cell + lo[0] + cell / 2, ceil[ok], zz[ok] * cell + lo[2] + cell / 2], 1)
    info = dict(floor=fl, walkable_cells=int(ok.sum()), cell=cell, ceiling_median=float(np.median(ceil[ok])) if ok.any() else None)
    if not len(pts): return [], info
    rng = random.Random(seed); chosen = [pts[len(pts) // 2]]
    d = np.linalg.norm(pts[:, [0, 2]] - chosen[0][[0, 2]], axis=1)
    while len(chosen) < count:
        i = int(np.argmax(d))
        if d[i] < spacing: break
        chosen.append(pts[i]); d = np.minimum(d, np.linalg.norm(pts[:, [0, 2]] - pts[i][[0, 2]], axis=1))
    out = [(float(p[0]), float(p[1] - drop), float(p[2])) for p in chosen]
    info["spacing_reached"] = float(d.max()); info["picked"] = len(out)
    return out, info

# ------------------------------------------------------------------ build from spec
def build(spec, out_dir, map_obj=None):
    """spec keys: name, main{like,preset,density,mood,set}, flashlight{entries,range,width,power,color,origin,affects}, ets[{kind,pos,size,strength,flicker,glow,lift,vary,world}],
    lights[{type,pos,radius,intensity,color,flicker,dir,cutoff,mask}], auto{lamps{count,spacing,kind,drop}}.  Positions are GAME units."""
    os.makedirs(out_dir, exist_ok=True); name = spec.get("name", "newroom"); rep = []
    # ---- Main Light
    mk = spec.get("main", {}); kw = {}
    base = None
    if mk.get("like"): base, nm = R.game_main(mk["like"]); rep.append("Main Light copied from real game LIT %s" % nm)
    if mk.get("preset"): kw.update(R.FOG_PRESETS[mk["preset"]])
    if mk.get("density"): kw["fog_end"] = R.DENSITY_END[mk["density"]]; kw.setdefault("fog_type", 5); kw.setdefault("fog_start", -1024.0)
    for k, v in (mk.get("set") or {}).items(): kw[k] = tuple(v) if isinstance(v, list) else v
    g = R.build_main(base, **kw)
    # ---- entries
    ents = []; lines = []; nid = 0
    fk = spec.get("flashlight")
    if fk: ents += R.flashlight(fk.get("range"), fk.get("width"), fk.get("power"), tuple(fk.get("color", (255, 255, 255))), fk.get("entries", "single"), False, fk.get("origin", "waist"), fk.get("affects"))
    items = list(spec.get("ets", []))
    au = (spec.get("auto") or {}).get("lamps")
    if au:
        if map_obj is None: rep.append("auto.lamps ignored: no map given (use --map)")
        else:
            pts, info = plan_ceiling_points(map_obj, au.get("count", 8), au.get("spacing", 6.0), au.get("drop", 0.5))
            rep.append("auto lamps: floor y=%.2f, walkable cells %d, ceiling median %s, picked %d of %s (best remaining spacing %.1f)" % (info["floor"], info["walkable_cells"], info["ceiling_median"], info.get("picked", 0), au.get("count", 8), info.get("spacing_reached", 0)))
            for p in pts: items.append(dict(kind=au.get("kind", "oil_lamp"), pos=[p[0] * 100, p[1] * 100, p[2] * 100], strength=au.get("strength", "normal"), size=au.get("size", "normal"), flicker=au.get("flicker", "normal"), vary=au.get("vary", 0.25)))
    for it in items:
        kind = it.get("kind", "candle"); pos = tuple(it["pos"]); vary = float(it.get("vary", spec.get("vary", 0.0))); rng = random.Random(spec.get("seed", 1) * 100003 + len(lines) + len(ents))
        if kind in MODEL_OF and not it.get("world"):
            lines.append(dict(model=MODEL_OF[kind], ets_id=nid, pos=pos, scale=tuple(it.get("scale", (1, 1, 1))), angle=tuple(it.get("angle", (0, 0, 0)))))
            off = (0, it["lift"], 0) if it.get("lift") is not None else None
            es = R.fire(kind, (0, 0, 0), nid, it.get("size", "normal"), it.get("strength", "normal"), it.get("flicker", "normal"), it.get("warmth"), bool(it.get("glow")), ets_offset=off)
            nid += 1
        else:
            es = R.fire(kind, pos, None, it.get("size", "normal"), it.get("strength", "normal"), it.get("flicker", "normal"), it.get("warmth"), bool(it.get("glow")))
        for e in es: R.vary_entry(e, vary, rng)
        if it.get("color"): [e.__setitem__(slice(0x14, 0x17), bytes(it["color"])) for e in es[:1]]
        ents += es
    for L in spec.get("lights", []):
        e = R.light(L.get("type", 2), tuple(L["pos"]), float(L.get("radius", 3000)), float(L.get("intensity", 1.0)), tuple(L.get("color", (255, 255, 255))), mask=int(str(L.get("mask", 0x57)), 0),
                    flicker=L.get("flicker"), wave=L.get("wave"), rotate=L.get("rotate"), fade=L.get("fade"), direction=tuple(L["dir"]) if L.get("dir") else None, cutoff=L.get("cutoff"))
        ents.append(e)
    lit_path = os.path.join(out_dir, "%s_02.LIT" % name); R.write_lit(lit_path, [(g, ents)]); rep.append("LIT: %s (%d lights)" % (lit_path, len(ents)))
    ets_path = None
    if lines: ets_path = os.path.join(out_dir, "%s_11.ETS" % name); write_ets(ets_path, lines); rep.append("ETS: %s (%d models: %s)" % (ets_path, len(lines), ", ".join(sorted({"0x%02X" % l["model"] for l in lines}))))
    # ---- checks
    import lint as L_
    res = L_.lint(lit_path, (0,)); rep.append("lint: %d error, %d warn, %d info" % tuple(sum(1 for r in res if r[0] == k) for k in ("ERROR", "WARN", "INFO")))
    for r in res:
        if r[0] != "INFO": rep.append("  %s %s %s" % r)
    if ets_path and ents:
        (n, where), total = E.budget(ents, ets_path); rep.append("light budget: worst spot covered by %d lights (%s) %s" % (n, where, "OK" if n <= 8 else "OVER the 8-per-object limit"))
    return lit_path, ets_path, rep
