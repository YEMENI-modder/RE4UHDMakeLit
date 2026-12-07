"""litbake.py - the game's room lighting, ported from Re4QuadRemake (src/Class/Re4Lit/Re4LitLighting.cs, LitRoomBaker; itself ported from bio4.exe 1.0.6).
Per SMD placement (= game object): pick the FIRST 8 lights (LIT order) that pass the tests, build GX light parameters from the object origin,
then per vertex:  colour = clamp(ambient + sum(light * N.L * attenuation)) * SMX colour * ModelTevScale   (texture is multiplied afterwards).
Everything is in GAME units here (editor units x100)."""
import struct, math
import numpy as np

ROOM_MASK = 0x10      # EnableMask bit of room (scroll) objects
MAX_LIGHTS = 8

def _f(raw, o): return struct.unpack_from("<f", raw, o)[0]

def _light_color(raw):
    a = raw[0x17]
    c = [min(max(raw[0x14 + i] * a * 0.0078125, 0.0), 255.0) for i in range(3)]
    return np.array([int(x) / 255.0 for x in c])

def _gx_spot(cutoff):
    if not (0 < cutoff <= 90): return 1.0, 0.0, 0.0
    cr = math.cos(math.radians(cutoff)); d = 1.0 / (1.0 - cr); return -cr * d, d, 0.0

def _gx_dist(refd, refb):
    if refb <= 0: return 1.0, 0.0, 0.0
    if refb < 1 and refd > 0:
        h = (1 - refb) * 0.5; return 1.0, h / (refd * refb), h / (refd * refd * refb)
    return 1.0, 0.0, 0.0

def build_gx(raw, pos, obj):
    """-> dict(pos, dir, col, a(3), k(3)) or None. pos = light world position (game units), obj = object origin (game units)."""
    t = raw[1]; R = _f(raw, 0x10); I = _f(raw, 0x18)
    d = np.array([_f(raw, 0x2C), _f(raw, 0x30), _f(raw, 0x34)], float); ln = float(np.linalg.norm(d))
    dirv = np.array([0, 0, 1.0]) if ln < 0.9 else d / ln              # Light03_Move
    g = dict(pos=np.array(pos, float), dir=np.array([0, 0, 1.0]), col=_light_color(raw))
    objd = float(np.linalg.norm(np.array(obj, float) - g["pos"]))
    a = (1.0, 0.0, 0.0); k = (1.0, 0.0, 0.0)
    if t == 1: a = ((I if R == 0 else I * (R - objd) / R), 0.0, 0.0)
    elif t == 2: a = (I, 0.0, 0.0); k = (1.0, 0.0, 0.0 if R == 0 else (I - 0.1) / 0.1 / (R * R))
    elif t == 3: g["dir"] = dirv; a = _gx_spot(_f(raw, 0x38)); k = _gx_dist(5000.0, I)
    elif t == 4:
        g["dir"] = dirv; a = tuple(_f(raw, o) for o in (0x38, 0x3C, 0x40)); k = tuple(_f(raw, o) for o in (0x44, 0x48, 0x4C))
    elif t == 5: g["pos"] = np.array(obj, float) + d; a = (I, 0.0, 0.0)          # offset is stored x1,000,000 -> a far light = parallel
    elif t == 6:
        g["dir"] = dirv; a = _gx_spot(_f(raw, 0x38))
        if I == 0: return None
        k = (1.0 / I, 0.0, 0.0 if R == 0 else (I - 0.1) / 0.1 / (R * R) / I)
    else: a = (I, 0.0, 0.0)
    g["a"] = a; g["k"] = k; return g

def select_lights(lights, select_mask, smx_flags, obj, bb):
    """lights: list of dict(raw, pos(game units)). -> (gx list, ambient rgb 0..255)."""
    sel = []; lr = np.zeros(3); slots = 0
    ignore_all = bool(smx_flags & 0x10); ignore_flash = bool(smx_flags & 0x20)
    for i, L in enumerate(lights):
        if ignore_all: break
        raw = L["raw"]
        if (raw[0] & 3) != 3: continue
        if (ROOM_MASK & raw[3]) == 0: continue
        if ignore_flash and (raw[0x1E] & 4): continue
        if raw[2] == 4: continue                                      # shadow light
        if i < 32 and not ((select_mask >> i) & 1): continue          # SMX LightSwitch
        if raw[0x14] == 0 and raw[0x15] == 0 and raw[0x16] == 0: continue
        R = _f(raw, 0x10); p = L["pos"]
        if R != 0 and (bb[1][0] < p[0] - R or bb[0][0] > p[0] + R or bb[1][1] < p[1] - R or bb[0][1] > p[1] + R or bb[1][2] < p[2] - R or bb[0][2] > p[2] + R): continue
        if slots >= MAX_LIGHTS: break
        slots += 1
        if raw[1] == 7: lr = np.maximum(lr, [raw[0x14], raw[0x15], raw[0x16]]); continue
        g = build_gx(raw, p, obj)
        if g: sel.append(g)
    return sel, lr

def shade(P, N, amb, sel, mat, tev):
    """P (n,3) game units, N (n,3), amb (n,3) 0..1 -> (n,3) colour (before texture)."""
    nl = np.linalg.norm(N, axis=1); has = nl > 1e-12; Nn = np.where(has[:, None], N / np.maximum(nl, 1e-12)[:, None], 0)
    acc = np.zeros_like(P)
    for g in sel:
        t = g["pos"][None, :] - P; d = np.linalg.norm(t, axis=1); Ld = t / np.maximum(d, 1e-6)[:, None]
        diff = np.where(has, np.maximum(np.sum(Nn * Ld, 1), 0.0), 1.0)
        cs = np.maximum(-(Ld @ g["dir"]), 0.0)
        aatt = np.maximum(g["a"][0] + g["a"][1] * cs + g["a"][2] * cs * cs, 0.0)
        datt = g["k"][0] + g["k"][1] * d + g["k"][2] * d * d
        att = np.where(datt > 0, aatt / np.where(datt > 0, datt, 1), 0.0)
        acc += (att * diff)[:, None] * g["col"][None, :]
    return np.clip(amb + acc, 0, 1) * mat[None, :] * tev

def bake(M, main, lights, lines=None):
    """M = rmap.GameMap (editor units); main = 260-byte Main Light; lights = [dict(raw=300 bytes, pos=(x,y,z) EDITOR units)].
    Returns Lc (T,3,3): per-vertex lit colour (texture not applied). Also returns a small stats dict."""
    T = len(M.V); out = np.ones((T, 3, 3)); nroom = getattr(M, "n_room", T); tev = [1.0, 2.0, 4.0][min(bytes(main)[0x40], 2)]
    main = bytes(main); scr = np.array(list(main[0:3]), float) / 255.0
    G = [dict(raw=L["raw"], pos=np.array(L["pos"], float) * 100.0) for L in lights]
    lines = lines if lines is not None else M.smd["lines"]; stats = dict(objects=0, with_lights=0, vtx_ambient_meshes=0)
    order = np.argsort(M.obj[:nroom], kind="stable"); ob = M.obj[:nroom][order]; cuts = np.flatnonzero(np.diff(ob)) + 1; starts = np.r_[0, cuts]; ends = np.r_[cuts, len(ob)]
    for s, e in zip(starts, ends):
        idx = order[s:e]; oi = int(M.obj[idx[0]]); ln = lines[oi]
        sm = M.smx.get(ln.smx_id) if M.smx else None
        sw = sm["light_switch"] if sm else 0xFFFFFFFF; fl = sm["flags"] if sm else 0
        mat = np.array(sm["rgb"], float) / 255.0 if sm else np.ones(3)
        if not mat.any(): mat = np.ones(3)
        Pg = M.V[idx].reshape(-1, 3) * 100.0; bb = (Pg.min(0), Pg.max(0)); obj = np.array(ln.pos, float)
        sel, lr = select_lights(G, sw, fl, obj, bb)
        stats["objects"] += 1; stats["with_lights"] += bool(sel)
        amb_reg = np.maximum(scr, lr / 255.0)
        # one "mesh" = this object + one material (texture): vertex colours become the ambient when any of them is < 0.999
        tx = M.tex[idx]
        for tk in np.unique(tx):
            sub = idx[tx == tk]; C = M.C[sub].reshape(-1, 3); P = M.V[sub].reshape(-1, 3) * 100.0; N = M.N[sub].reshape(-1, 3)
            if (C < 0.999).any(): amb = C; stats["vtx_ambient_meshes"] += 1
            else: amb = np.broadcast_to(amb_reg, P.shape)
            out[sub] = shade(P, N, amb, sel, mat, tev).reshape(-1, 3, 3)
    return out, stats

# ---------------------------------------------------------------- ETS objects (Re4QuadRemake LitObjectLighting.cs, kind EtcModel: EnableMask 0x10, ambient = AmbientScr)
def _soft(I, edge, dist, v4, R, outside):
    if v4 - edge > dist or R == 0: return I
    if dist >= v4: return outside
    return (v4 - dist) * I / edge if edge else outside

def build_gx_obj(raw, pos, objpos, objsize):
    """Same as build_gx but with the soft edge the game uses for objects (obj_flag = true)."""
    t = raw[1]; R = _f(raw, 0x10); I = _f(raw, 0x18); d = np.array([_f(raw, 0x2C), _f(raw, 0x30), _f(raw, 0x34)], float); ln = float(np.linalg.norm(d))
    dirv = np.array([0, 0, 1.0]) if ln < 0.9 else d / ln
    g = dict(pos=np.array(pos, float), dir=np.array([0, 0, 1.0]), col=_light_color(raw))
    dist = float(np.linalg.norm(objpos - g["pos"])); v4 = objsize + R; e0 = _f(raw, 0x2C); e10 = _f(raw, 0x3C)
    a = (1.0, 0.0, 0.0); k = (1.0, 0.0, 0.0)
    if t == 1: a = ((I if R == 0 else I * (R - dist) / R), 0.0, 0.0)
    elif t == 2: a = (_soft(I, e0, dist, v4, R, 0.001), 0.0, 0.0); k = (1.0, 0.0, 0.0 if R == 0 else (I - 0.1) / 0.1 / (R * R))
    elif t == 3: g["dir"] = dirv; a = _gx_spot(_f(raw, 0x38)); k = _gx_dist(5000.0, _soft(I, e10, dist, v4, R, 0.001))
    elif t == 4: g["dir"] = dirv; a = tuple(_f(raw, o) for o in (0x38, 0x3C, 0x40)); k = tuple(_f(raw, o) for o in (0x44, 0x48, 0x4C))
    elif t == 5: g["pos"] = objpos + d; a = (_soft(I, e10, dist, v4, R, 0.001), 0.0, 0.0)
    elif t == 6:
        g["dir"] = dirv; adj = _soft(I, e10, dist, v4, R, 0.001); a = _gx_spot(_f(raw, 0x38))
        if adj == 0: return None
        k = (1.0 / adj, 0.0, 0.0 if R == 0 else (I - 0.1) / 0.1 / (R * R) / adj)
    else: a = (_soft(I, e0, dist, v4, R, 0.0), 0.0, 0.0)
    g["a"] = a; g["k"] = k; return g

def bake_instance(P_game, N, center, axis, radius, halflen, objpos, ets_id, main, G):
    """One ETS object: P_game (n,3) world vertices in GAME units, N (n,3) world normals. -> (n,3) lit colour (before texture)."""
    main = bytes(main); scr = np.array(list(main[0:3]), float) / 255.0; tev = [1.0, 2.0, 4.0][min(main[0x40], 2)]
    objsize = max(radius, halflen); sel = []; lr = np.zeros(3); slots = 0
    for L in G:
        raw = L["raw"]
        if (raw[0] & 3) != 3: continue
        ok = (ROOM_MASK & raw[3]) != 0
        if not ok and raw[0x1C] == 3 and ets_id >= 0 and (struct.unpack_from("<I", raw, 0x20)[0] & 0xFFFF) == ets_id: ok = True
        if not ok or raw[2] == 4: continue
        if raw[0x14] == 0 and raw[0x15] == 0 and raw[0x16] == 0: continue
        R = _f(raw, 0x10); p = L["pos"]
        if R != 0:                                                     # cylinder hit test: only the two end points of the axis
            b1 = center - axis * halflen; b2 = center + axis * halflen
            if not (radius + R > np.linalg.norm(b1 - p) or radius + R > np.linalg.norm(b2 - p)): continue
        if slots >= MAX_LIGHTS: break
        slots += 1
        if raw[1] == 7:
            dist = float(np.linalg.norm(objpos - p)); v4 = objsize + R; e0 = _f(raw, 0x2C)
            f = 1.0 if (v4 - e0 > dist or R == 0) else (0.0 if dist >= v4 else (v4 - dist) / e0)
            lr = np.maximum(lr, np.array([raw[0x14], raw[0x15], raw[0x16]], float) / 255.0 * f); continue
        g = build_gx_obj(raw, p, objpos, objsize)
        if g: sel.append(g)
    return shade(P_game, N, np.broadcast_to(np.maximum(scr, lr), P_game.shape), sel, np.ones(3), tev)
