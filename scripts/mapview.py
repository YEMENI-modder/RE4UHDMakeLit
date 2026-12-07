#!/usr/bin/env python3
"""mapview.py - software renderer for a GameMap (rmap.py): z-buffer, textures (from a .pack) or soft material tints, optional LIT lighting + fog,
ETS / light markers. APPROXIMATE: not the game's renderer (no SMX animation, no real light model). Geometry and light POSITIONS are real."""
import math, struct
import numpy as np
from PIL import Image, ImageDraw
import relit as R

def _norm(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.maximum(n, 1e-9)

class Camera:
    def __init__(self, eye, target, fov=70.0, ortho=None, up=(0, 1, 0), W=960, H=540):
        self.eye = np.array(eye, float); self.W, self.H = W, H; self.ortho = ortho; self.fov = fov
        f = _norm(np.array(target, float) - self.eye)
        if abs(f[1]) > 0.999: up = (0, 0, -1) if f[1] < 0 else (0, 0, 1)
        r = _norm(np.cross(f, np.array(up, float))); u = np.cross(r, f)
        self.f, self.r, self.u = f, r, u
        self.focal = (H / 2) / math.tan(math.radians(fov) / 2)
    def view(self, P):
        d = P - self.eye; return np.stack([d @ self.r, d @ self.u, d @ self.f], -1)     # x right, y up, z forward
    def screen(self, Pv):
        if self.ortho: s = self.ortho; return np.stack([self.W / 2 + Pv[..., 0] * s, self.H / 2 - Pv[..., 1] * s], -1)
        z = np.maximum(Pv[..., 2], 1e-6); return np.stack([self.W / 2 + Pv[..., 0] / z * self.focal, self.H / 2 - Pv[..., 1] / z * self.focal], -1)

# ------------------------------------------------------------------ geometry helpers
def subdivide(arrs, max_edge, limit=400000):
    """4-way midpoint split of triangles whose longest edge > max_edge. arrs: dict of (T,3,k) arrays + (T,) arrays under key names ending with '_t'."""
    P = arrs["V"]
    for _ in range(6):
        e = np.stack([np.linalg.norm(P[:, 1] - P[:, 0], axis=-1), np.linalg.norm(P[:, 2] - P[:, 1], axis=-1), np.linalg.norm(P[:, 0] - P[:, 2], axis=-1)], 1).max(1)
        big = e > max_edge
        if not big.any() or len(P) + 3 * big.sum() > limit: break
        keep = {k: v[~big] for k, v in arrs.items()}; new = {}
        for k, v in arrs.items():
            b = v[big]
            if v.ndim == 3:
                m01, m12, m20 = (b[:, 0] + b[:, 1]) / 2, (b[:, 1] + b[:, 2]) / 2, (b[:, 2] + b[:, 0]) / 2
                new[k] = np.concatenate([np.stack(t, 1) for t in ((b[:, 0], m01, m20), (m01, b[:, 1], m12), (m20, m12, b[:, 2]), (m01, m12, m20))])
            else: new[k] = np.concatenate([b] * 4)
        arrs = {k: np.concatenate([keep[k], new[k]]) for k in arrs}; P = arrs["V"]
    return arrs

def tint_for(key):
    if key is None: return np.array([0.62, 0.62, 0.62])
    h = (hash(key) % 997) / 997.0; c = np.array([math.sin(6.28 * h) , math.sin(6.28 * (h + 0.33)), math.sin(6.28 * (h + 0.66))]) * 0.07
    return np.clip(0.62 + c, 0.4, 0.8)

# ------------------------------------------------------------------ lights
def world_lights(entries, ets_pos, cam, leon=None):
    """LIT entries -> list of dicts in EDITOR units. Parent 0 = world, 3 = ETS model (needs ets_pos {ets_id: game-unit pos}), 1 = attached to the camera (Leon's eyes)."""
    L = []; skipped = 0
    for e in entries:
        if (e[0] & 3) != 3: continue
        t = e[1]; off = np.array(struct.unpack_from("<3f", e, 4)) / 100.0; par = e[0x1C]
        rad = struct.unpack_from("<f", e, 0x10)[0] / 100.0; dirv = np.array(struct.unpack_from("<3f", e, 0x2C)); inten = struct.unpack_from("<f", e, 0x18)[0]
        if par == 0: pos = off
        elif par == 3:
            p = ets_pos.get(struct.unpack_from("<H", e, 0x20)[0]) if ets_pos else None
            if p is None: skipped += 1; continue
            pos = np.array(p) / 100.0 + off
        elif par == 1:
            base = np.array(leon) if leon is not None else cam.eye
            pos = base + cam.r * off[0] + cam.u * off[1] + cam.f * off[2] if leon is None else base + off
            if t in (3, 6) and leon is None: dirv = cam.r * dirv[0] + cam.u * dirv[1] + cam.f * dirv[2]
        else: skipped += 1; continue
        L.append(dict(type=t, pos=pos, rad=rad, dir=dirv, col=np.array(e[0x14:0x17], float) / 255.0, inten=inten, cut=struct.unpack_from("<f", e, 0x38)[0], parent=par, attr=e[2], raw=bytes(e)))
    return L, skipped

def eval_lights(P, N, lights, flick_seed=None):
    """P (n,3) editor units, N (n,3) normals -> (n,3) incoming light (before albedo)."""
    out = np.zeros((len(P), 3))
    for l in lights:
        v = P - l["pos"]; d = np.linalg.norm(v, axis=-1) + 1e-6; toL = -v / d[:, None]
        lam = 0.4 + 0.6 * np.abs(np.sum(N * toL, -1)) if N is not None else np.full(len(P), 0.7)
        R_ = l["rad"] if l["rad"] > 0 else 1e9; t = l["type"]
        if t == 5:
            dv = l["dir"]; n = np.linalg.norm(dv)
            if n < 1e-6: continue
            dv = dv / n; att = np.clip(np.sum(N * dv, -1), 0, 1) if N is not None else np.full(len(P), 0.6); lam = 1.0
        elif t == 0: att = (d < R_).astype(float)
        elif t == 1: att = np.clip(1 - d / R_, 0, 1)
        elif t == 7: att = np.clip(1 - d / R_, 0, 1) * 0.5
        else: att = np.clip(1 - (d / R_) ** 2, 0, 1) ** 1.5
        if t in (3, 6):
            dv = l["dir"]; n = np.linalg.norm(dv); dv = dv / n if n > 1e-6 else np.array([0, -1.0, 0])
            ang = np.arccos(np.clip(-(v / d[:, None]) @ -dv, -1, 1)) if False else np.arccos(np.clip((v / d[:, None]) @ dv, -1, 1))
            att = att * np.clip(1 - ang / (math.radians(max(l["cut"], 1.0)) * 1.6), 0, 1) ** 1.3
        gain = 1.0 if t != 6 or l["parent"] != 1 else 1.0
        out += (att * lam * l["inten"] * gain)[:, None] * l["col"][None, :]
    return out

# ------------------------------------------------------------------ rasteriser
def gx_fog(x, ftype):
    """GX fog factor, x = (depth - start) / (end - start); identical to Re4QuadRemake's RoomShaderFrag.frag GxFogFactor."""
    x = np.clip(x, 0.0, 1.0)
    if ftype == 2: return x
    if ftype == 4: return 1.0 - np.exp2(-8.0 * x)
    if ftype == 5: return 1.0 - np.exp2(-8.0 * x * x)
    if ftype == 6: return np.exp2(-8.0 * (1.0 - x))
    if ftype == 7: return np.exp2(-8.0 * (1.0 - x) ** 2)
    return np.zeros_like(x)

def _clip_near(tri, near):
    """tri: list of 3 arrays [x,y,z,attrs...] in view space -> list of triangles (each list of 3 arrays) after clipping z>=near."""
    poly = []
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]; ina, inb = a[2] >= near, b[2] >= near
        if ina: poly.append(a)
        if ina != inb:
            t = (near - a[2]) / (b[2] - a[2]); poly.append(a + (b - a) * t)
    return [[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]

def rasterize(cam, Pv, att, tex_ids, textures, W, H, bg, atex_ids=None):
    """Pv (T,3,3) view-space; att (T,3,6) = uv(2), light(3), vertex alpha(1); tex_ids (T,) -> index into textures (list of HxWx4 arrays or tint colours).
    atex_ids (T,) = opacity-map texture of the material (-1 none): ITS alpha channel gates visibility (hides the baked black shadow meshes), like Re4QuadRemake's
    RoomShaderFrag.frag (alpha < 0.1 -> discard). Opaque triangles are drawn first, then alpha ones far-to-near with blending and no depth write.
    Returns RGB float image + depth buffer."""
    img = np.tile(np.array(bg, float), (H, W, 1)); zb = np.full((H, W), 1e18); near = 0.05
    atex_ids = atex_ids if atex_ids is not None else np.full(len(Pv), -1)
    def has_alpha(ti):
        tx = textures[ti] if 0 <= ti < len(textures) else None
        return isinstance(tx, np.ndarray) and tx.shape[-1] == 4 and bool((tx[..., 3] < 0.999).any())
    alpha_tex = {ti: has_alpha(ti) for ti in set(int(x) for x in tex_ids)}
    tris = []
    for t in range(len(Pv)):
        z = Pv[t, :, 2]
        if cam.ortho is None:
            if z.max() < near: continue
            if z.min() < near:
                v = [np.concatenate([Pv[t, i], att[t, i]]) for i in range(3)]
                for c in _clip_near(v, near): tris.append((c, tex_ids[t], atex_ids[t]))
                continue
        tris.append(([np.concatenate([Pv[t, i], att[t, i]]) for i in range(3)], tex_ids[t], atex_ids[t]))
    persp = cam.ortho is None
    blended = [x for x in tris if x[2] >= 0 or alpha_tex.get(int(x[1]), False)]; solid = [x for x in tris if not (x[2] >= 0 or alpha_tex.get(int(x[1]), False))]
    blended.sort(key=lambda x: -float(np.mean([p[2] for p in x[0]])))
    def sample(tx, uv, n):
        if isinstance(tx, np.ndarray):
            h_, w_ = tx.shape[:2]; xi = (np.floor(uv[..., 0] * w_).astype(int)) % w_; yi = (np.floor(uv[..., 1] * h_).astype(int)) % h_; return tx[yi, xi]
        return None
    for pass_blend, lst in ((False, solid), (True, blended)):
        for v3, ti, ati in lst:
            V = np.array(v3); S = cam.screen(V[:, :3]); z = V[:, 2]
            minx = max(int(math.floor(S[:, 0].min())), 0); maxx = min(int(math.ceil(S[:, 0].max())), W - 1)
            miny = max(int(math.floor(S[:, 1].min())), 0); maxy = min(int(math.ceil(S[:, 1].max())), H - 1)
            if minx > maxx or miny > maxy: continue
            (x0, y0), (x1, y1), (x2, y2) = S
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9: continue
            px = np.arange(minx, maxx + 1) + 0.5; py = np.arange(miny, maxy + 1) + 0.5; PX, PY = np.meshgrid(px, py)
            w0 = ((x1 - PX) * (y2 - PY) - (x2 - PX) * (y1 - PY)) / area; w1 = ((x2 - PX) * (y0 - PY) - (x0 - PX) * (y2 - PY)) / area; w2 = 1 - w0 - w1
            m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            if not m.any(): continue
            if persp:
                iz = w0 / z[0] + w1 / z[1] + w2 / z[2]; zz = 1.0 / np.maximum(iz, 1e-12); c0, c1, c2 = w0 / z[0] / iz, w1 / z[1] / iz, w2 / z[2] / iz
            else: zz = w0 * z[0] + w1 * z[1] + w2 * z[2]; c0, c1, c2 = w0, w1, w2
            zsub = zb[miny:maxy + 1, minx:maxx + 1]
            m &= (zz * (0.999 if pass_blend else 1.0)) < zsub          # alpha layers sit on top of the surface they cover: tiny bias against z-fighting
            if not m.any(): continue
            A = V[:, 3:]; at = c0[..., None] * A[0] + c1[..., None] * A[1] + c2[..., None] * A[2]
            uv = at[..., 0:2]; light = at[..., 2:5]; va = at[..., 5]
            tx = textures[ti] if 0 <= ti < len(textures) else None
            s = sample(tx, uv, 0)
            if s is not None: alb = s[..., :3]; alpha = s[..., 3] if s.shape[-1] == 4 else np.ones(light.shape[:2])
            else: alb = np.broadcast_to(tx if tx is not None else np.array([0.62, 0.62, 0.62]), light.shape); alpha = np.ones(light.shape[:2])
            if ati >= 0:
                ax = sample(textures[ati] if ati < len(textures) else None, uv, 0)
                if ax is not None: alpha = ax[..., 3] if ax.shape[-1] == 4 else ax[..., 0]
            alpha = alpha * va
            m &= alpha >= 0.1                                              # shader: alpha < 0.1 -> discard
            if not m.any(): continue
            col = alb * light
            blk = img[miny:maxy + 1, minx:maxx + 1]
            if pass_blend:
                a3 = alpha[..., None]; blk[m] = (col * a3 + blk * (1 - a3))[m]      # (alpha layers never write depth)
            else:
                blk[m] = col[m]; zsub[m] = zz[m]
    return img, zb

# ------------------------------------------------------------------ rendering entry points
def auto_views(M, W, H):
    from rmap import bounds
    lo, hi = np.array(bounds(M)[0]), np.array(bounds(M)[1]); c = (lo + hi) / 2; size = hi - lo
    eye_h = lo[1] + 0.42 * size[1]; ext = max(size[0], size[2])
    return c, lo, hi, size, eye_h, ext

def render(M, cam, lights=None, main=None, ets_markers=None, textured=True, cut_y=None, max_edge=None, exposure=1.0, min_ambient=0.06,
           flipv=False, bg=None, leon=None, mark_lights=True, label="", max_tris=120000):
    exposure_in = exposure
    W, H = cam.W, cam.H
    if len(M.V) == 0: return Image.new("RGB", (W, H), (20, 20, 20))
    arrs = dict(V=M.V.copy(), N=M.N.copy(), UV=M.UV.copy(), C=M.C.copy(), tex=M.tex.copy(), atex=M.atex.copy(), CA=M.CA.copy())
    if lights is not None and main is not None and len(M.V) and getattr(M, "smd", None):
        import litbake
        arrs["L"], _st = litbake.bake(M, main, lights)
        if getattr(M, "Lets", None) is not None: ok = ~np.isnan(M.Lets[:, 0, 0]); arrs["L"][ok] = M.Lets[ok]       # ETS objects: lit with the object rules       # game-accurate per-vertex lighting (ported from Re4QuadRemake)
        max_edge = None                                        # the game lights the model's own vertices: no extra subdivision
    if cut_y is not None:    # cutaway: drop triangles above cut_y (ceilings) - auto value for top views
        keep = arrs["V"][:, :, 1].max(1) <= cut_y + 1e-6; arrs = {k: v[keep] for k, v in arrs.items()}
    if lights is not None and max_edge: arrs = subdivide(arrs, max_edge)
    if len(arrs["V"]) > max_tris:    # keep the largest triangles (the Python rasteriser is slow on huge maps)
        A_ = np.linalg.norm(np.cross(arrs["V"][:, 1] - arrs["V"][:, 0], arrs["V"][:, 2] - arrs["V"][:, 0]), axis=-1); keep = np.argsort(-A_)[:max_tris]
        arrs = {k: v[keep] for k, v in arrs.items()}; label = (label + "  (largest %d triangles only)" % max_tris) if label else label
    T = len(arrs["V"]); V = arrs["V"]; Nn = arrs["N"]
    # light per vertex
    if lights is None:       # unlit: headlight + ambient so the geometry is readable
        toCam = _norm(cam.eye - V) if cam.ortho is None else np.broadcast_to(-cam.f, V.shape)
        lam = np.abs(np.sum(Nn * toCam, -1)); lam = np.where(np.linalg.norm(Nn, axis=-1) < 1e-6, 0.8, lam)
        light = (0.30 + 0.70 * lam)[..., None] * np.ones(3) * (exposure if exposure and exposure > 0 else 1.0)
    else:
        light = arrs["L"] if "L" in arrs else np.full((T, 3, 3), 0.5)
    # textures
    keys = M.keys; tex_arrays = []
    for k in keys:
        im = M.textures.get(k) if textured else None
        if im is not None:
            a = np.asarray(im, float) / 255.0
            tex_arrays.append(a[::-1] if flipv else a)
        else: tex_arrays.append(tint_for(k))
    if not keys: tex_arrays = []
    uv = arrs["UV"]; va = arrs["CA"] if lights is not None else np.ones(arrs["CA"].shape)       # vertex alpha only counts in lit mode (the game turns vertex colours on with the lighting)
    att = np.concatenate([uv, light, va[..., None]], -1)       # uv(2) light(3) vertex alpha(1)
    Pv = cam.view(V)
    # fog + background
    fogc = None
    if main is not None and main[8]:
        fs, fe = struct.unpack_from("<ff", main, 0x0C); fogc = (np.array(list(main[0x14:0x17]), float) / 255.0, main[8], fs, fe)
    bgc = fogc[0] if fogc else np.array(bg if bg else (0.07, 0.07, 0.09))
    img, zb = rasterize(cam, Pv, att, arrs["tex"], tex_arrays, W, H, bgc, arrs["atex"])
    if lights is not None:   # exposure (auto = 95th percentile of the lit geometry -> 0.8) + soft tone curve
        cov = zb < 1e17
        if exposure_in is None or exposure_in <= 0:
            lum = img[cov].mean(-1) if cov.any() else np.array([1.0]); p = float(np.percentile(lum, 95)); exposure_in = float(np.clip(0.8 / max(p, 1e-4), 0.05, 40.0))
        img = 1.0 - np.exp(-1.6 * img * exposure_in); label = (label + "  exposure x%.2f" % exposure_in) if label else label
    if fogc:
        fog_factor = gx_fog
        zg = np.where(zb < 1e17, zb * 100.0, 1e9) if cam.ortho is None else np.where(zb < 1e17, 0, 1e9)
        f = fog_factor((zg - fogc[2]) / max(fogc[3] - fogc[2], 1.0), fogc[1])[..., None]; img = img * (1 - f) + fogc[0] * f
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    # markers
    def proj(p):
        pv = cam.view(np.array(p, float)[None])[0]
        if cam.ortho is None and pv[2] < 0.1: return None
        s = cam.screen(pv[None])[0]; return (float(s[0]), float(s[1])) if -50 < s[0] < W + 50 and -50 < s[1] < H + 50 else None
    for (p, text, colr) in (ets_markers or []):
        s = proj(p)
        if s: d.ellipse([s[0] - 4, s[1] - 4, s[0] + 4, s[1] + 4], outline=colr, width=2); d.text((s[0] + 6, s[1] - 5), text, fill=colr)
    if lights and mark_lights:
        for l in lights:
            if l["parent"] == 1: continue
            s = proj(l["pos"])
            if s:
                d.line([s[0] - 5, s[1], s[0] + 5, s[1]], fill=(255, 255, 80), width=2); d.line([s[0], s[1] - 5, s[0], s[1] + 5], fill=(255, 255, 80), width=2)
                if cam.ortho and l["rad"] > 0 and l["type"] in (1, 2, 3, 6):
                    rr = l["rad"] * cam.ortho; d.ellipse([s[0] - rr, s[1] - rr, s[0] + rr, s[1] + rr], outline=(255, 200, 60))
    if label: d.text((8, 6), label, fill=(255, 255, 255))
    return im

def make_cams(M, W=640, H=360):
    c, lo, hi, size, eye_h, ext = auto_views(M, W, H)
    top = Camera((c[0], hi[1] + 5, c[2]), (c[0], lo[1], c[2]), ortho=min(W / max(size[0], 1e-6), H / max(size[2], 1e-6)) * 0.92, W=W, H=H)
    longest = 0 if size[0] >= size[2] else 2
    corners = [(lo[0] + 0.1 * size[0], eye_h, lo[2] + 0.1 * size[2]), (hi[0] - 0.1 * size[0], eye_h, hi[2] - 0.1 * size[2])]
    cams = {"top": top,
            "corner_a": Camera(corners[0], (c[0], lo[1] + 0.3 * size[1], c[2]), W=W, H=H),
            "corner_b": Camera(corners[1], (c[0], lo[1] + 0.3 * size[1], c[2]), W=W, H=H)}
    along = np.array([1.0, 0, 0]) if longest == 0 else np.array([0, 0, 1.0])
    cams["walk"] = Camera(c - along * size[longest] * 0.45 + np.array([0, eye_h - c[1], 0]), c + along * size[longest] * 0.4 + np.array([0, eye_h - c[1] - 0.05 * size[1], 0]), W=W, H=H)
    return cams, (lo, hi, size)
