"""preview_png.py - APPROXIMATE preview (still image). NOT the game renderer.
Scene: procedural corridor with real view depth; colour = albedo * (ambient + lights); GX-style fog per pixel.
Lights are plain dicts so preview_video.py can animate them with the game's own formulas."""
import numpy as np, struct, math
from PIL import Image, ImageDraw

SCALE = 3.0                       # game units -> scene units
K = 1.1
FLAME_POS = np.array([-250.0, 140.0, 1100.0])   # where point lights are drawn in the preview scene
SPOT_POS = np.array([0.0, 520.0, 1300.0])       # where non-Leon spots are placed
CAM_H = 160.0

def fog_factor(t, ftype):
    t = np.clip(t, 0, None)
    if ftype == 2: f = t
    elif ftype == 4: f = 1 - np.exp(-3.0 * t)
    elif ftype == 5: f = 1 - np.exp(-(2.2 * t) ** 2)
    elif ftype == 6: f = np.exp(-3.0 * (1 - np.clip(t, 0, 1))) * np.clip(t, 0, 1)
    elif ftype == 7: f = np.exp(-(2.2 * (1 - np.clip(t, 0, 1))) ** 2) * np.clip(t, 0, 1)
    else: f = np.zeros_like(t)
    return np.clip(f, 0, 1)

class Scene:
    def __init__(self, W=960, H=540):
        self.W, self.H = W, H
        ys, xs = np.mgrid[0:H, 0:W].astype(float); self.xs, self.ys = xs, ys
        nx = (xs - W / 2) / (W / 2) * (W / H); ny = -(ys - H / 2) / (H / 2)
        z = np.full((H, W), 1e9); alb = np.zeros((H, W, 3)); pos = np.zeros((H, W, 3))
        m = ny < -0.04; zf = np.where(m, CAM_H / (-ny / K + 1e-9), 1e9); xf = nx / K * zf
        z = np.where(m, zf, z); chk = ((np.floor(xf / 200) + np.floor(zf / 200)) % 2)
        alb[m] = (0.30 + 0.12 * chk[m])[:, None] * np.array([0.9, 0.9, 0.85]); pos[m, 0] = xf[m]; pos[m, 2] = zf[m]
        for sgn in (-1, 1):
            mw = (np.sign(nx) == sgn) & (np.abs(nx) > 1e-4); zw = np.where(mw, 700.0 / (np.abs(nx) / K + 1e-9), 1e9)
            yw = ny / K * zw; ok = mw & (zw < z) & (yw > -CAM_H) & (yw < 600)
            z = np.where(ok, zw, z); a = 0.38 + 0.1 * (np.floor(zw / 350) % 2)
            alb[ok] = a[ok][:, None] * np.array([0.8, 0.78, 0.75]); pos[ok, 0] = sgn * 700; pos[ok, 1] = (yw + CAM_H)[ok]; pos[ok, 2] = zw[ok]
        for zc in np.arange(700, 30000, 1400):
            for sx in (-620, 620):
                ok = (np.abs(nx / K * zc - sx) < 50) & (ny / K * zc > -CAM_H) & (ny / K * zc < 500) & (zc < z)
                z = np.where(ok, zc, z); alb[ok] = np.array([0.22, 0.2, 0.2])
                pos[ok] = np.stack([nx / K * zc, ny / K * zc + CAM_H, np.full_like(nx, zc)], -1)[ok]
        self.z, self.alb, self.pos, self.sky = z, alb, pos, z >= 1e8
        self.p = np.where(self.sky[..., None], 0, pos)

def lights_from_entries(entries):
    """Entry bytes -> list of dicts (the base, un-animated state)."""
    L = []
    for e in entries or []:
        L.append(dict(type=e[1], attr=e[2], rgb=[float(x) for x in e[0x14:0x17]], inten=struct.unpack_from("<f", e, 0x18)[0],
                      rad=struct.unpack_from("<f", e, 0x10)[0], parent=e[0x1C], dir=list(struct.unpack_from("<3f", e, 0x2C)),
                      cut=struct.unpack_from("<f", e, 0x38)[0], raw=bytes(e)))
    return L

def shade(sc, g, lights):
    """-> float image (H,W,3) 0..1 and list of flame draw items"""
    scroll = np.array(g[0:3], float) / 255.0; ftype = g[8]
    fs, fe = struct.unpack_from("<ff", g, 0x0C); fcol = np.array(g[0x14:0x17], float) / 255.0
    tev = [1, 2, 4][min(g[0x40], 2)]
    light = np.tile(scroll, (sc.H, sc.W, 1)) * tev * 4.0
    flames = []
    for l in lights:
        col = np.array(l["rgb"], float) / 255.0; inten = l["inten"]; rad = l["rad"]
        if l["type"] in (3, 6) and l["parent"] == 1:                      # Leon flashlight: from the camera, forward
            d = np.linalg.norm(sc.p - np.array([0, CAM_H * 0.8, 0]), axis=-1) + 1e-6
            ang = np.arccos(np.clip(sc.p[..., 2] / d, -1, 1)); cut = math.radians(max(l["cut"], 1.0))
            inside = np.clip(1 - ang / (cut * 2.2), 0, 1) ** 1.5; att = np.clip(1 - d / max(rad, 1), 0, 1) ** 1.2
            light += (inten / 20.5) * 1.6 * (inside * att)[..., None] * col
        elif l["type"] in (3, 6):                                           # room spot: ceiling position, dir from the entry
            dv = np.array(l["dir"], float); n = np.linalg.norm(dv); dv = dv / n if n > 1e-6 else np.array([0, -1.0, 0])
            v = sc.p - SPOT_POS; d = np.linalg.norm(v, axis=-1) + 1e-6
            ang = np.arccos(np.clip((v @ dv) / d, -1, 1)); cut = math.radians(max(l["cut"], 1.0))
            inside = np.clip(1 - ang / (cut * 1.2), 0, 1) ** 1.2; att = np.clip(1 - d / max(rad / SCALE, 1), 0, 1) ** 1.2
            light += 3.0 * inten * (inside * att)[..., None] * col; flames.append((SPOT_POS, col * 0.0 + 0.9, True))
        elif l["type"] in (0, 1, 2, 7) and l["parent"] != 1:                # point light
            d = np.linalg.norm(sc.p - FLAME_POS, axis=-1) + 1e-6
            att = np.clip(1 - (d / max(rad / SCALE, 1.0)) ** 2, 0, 1) ** 1.5
            light += 3.2 * inten * att[..., None] * col; flames.append((FLAME_POS, col, False))
        elif l["type"] == 5:                                                # parallel / sun
            dv = np.array(l["dir"], float); n = np.linalg.norm(dv)
            if n > 1e-6:
                dv = dv / n; light += 0.5 * inten * np.clip(0.5 + 0.5 * dv[1], 0, 1) * col
    col = np.clip(sc.alb * light, 0, 1)
    ff = fog_factor((np.where(sc.sky, 1e6, sc.z) - fs) / max(fe - fs, 1.0), ftype)[..., None]
    out = col * (1 - ff) + fcol * ff; out[sc.sky] = fcol
    for fp, fc, is_spot in flames:
        sx = sc.W / 2 + (fp[0] / fp[2]) * K * (sc.H / 2); sy = sc.H / 2 - (fp[1] - CAM_H) / fp[2] * K * (sc.H / 2)
        r2 = (sc.xs - sx) ** 2 + (sc.ys - sy) ** 2; s = sc.H / 540.0
        for rad_, a_ in ((60.0 * s, 0.22), (22.0 * s, 0.45), (7.0 * s, 0.95)):
            w_ = (np.exp(-r2 / (2 * (rad_ / 2) ** 2)) * a_)[..., None]
            out = out * (1 - w_) + np.minimum(fc * 1.15 + 0.15, 1) * w_
    return np.clip(out, 0, 1), (ftype, fs, fe)

def render(g, entries, path, W=960, H=540):
    sc = Scene(W, H); out, (ftype, fs, fe) = shade(sc, g, lights_from_entries(entries))
    img = Image.fromarray((out * 255).astype(np.uint8))
    ImageDraw.Draw(img).text((8, 8), "RE4UHDMakeLit preview (approximate, not the game) - fog type %d  %.0f..%.0f" % (ftype, fs, fe), fill=(255, 255, 255))
    img.save(path); return path
