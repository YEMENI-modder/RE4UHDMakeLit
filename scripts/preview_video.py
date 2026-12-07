"""preview_video.py - MP4 of animated lights (Flicker / Wave / Spot Rotate / Fade / Shine).
Uses the SAME per-tick formulas as the game (ported in Re4QuadRemake LitAnimator from bio4.exe 1.0.6):
  logic = 30 ticks/s.  Flicker: v = random in [-amount, amount) added to R,G,B (clamped 0..255) every tick.
  Wave: phase += speed*2PI/30; colour *= sin(phase)*range + centre.  Fade: f += speed (0..1); colour *= f.
  Spot Rotate: direction rotated by (rx,ry,rz) radians every tick.  Shine: rotation += speed; sky light direction follows.
The picture itself is the approximate preview scene (not the game); the MOTION is what is faithful."""
import numpy as np, math, random, struct, subprocess, tempfile, os, shutil
from PIL import Image, ImageDraw
import preview_png as P

TICK = 30.0
def _clamp(v): return max(0.0, min(255.0, v))
def _lim(a): return math.remainder(a, 2 * math.pi) if math.isfinite(a) else 0.0

class Anim:
    def __init__(self, l, seed=1):
        self.l, self.s, self.init = l, dict(), False
        self.rng = random.Random(seed)
        self.raw = l["raw"]; self.id = l["attr"]
        self.f = lambda o: struct.unpack_from("<f", self.raw, o)[0]
    def animated(self): return self.id in (1, 2, 3, 6, 7)
    def step(self):
        s, f, id_ = self.s, self.f, self.id
        if id_ == 1:
            c = struct.unpack_from("<b", self.raw, 0x70)[0]
            s["flick"] = (self.rng.randrange(256) % (2 * abs(c))) - abs(c) if c != 0 else 0
        elif id_ == 2:
            if not self.init: s["rad"] = f(0x78); self.init = True
            s["rad"] = _lim(f(0x74) * 2 * math.pi / 30.0 + s["rad"]); s["wave"] = math.sin(s["rad"]) * f(0x70) + f(0x6C)
        elif id_ == 3:
            if not self.init:
                s["n"] = list(self.l["dir"]); s["r"] = [f(0x6C), f(0x70), f(0x74)]; self.init = True
            n = s["n"]
            if math.sqrt(sum(x * x for x in n)) < 0.9: n[:] = [0, 0, 1]
            rx, ry, rz = s["r"]; sx, sy, sz = math.sin(rx), math.sin(ry), math.sin(rz); cx, cy, cz = math.cos(rx), math.cos(ry), math.cos(rz)
            m = [cz * cy, cz * sx * sy - cx * sz, cz * cx * sy + sz * sx, sz * cy, sz * sx * sy + cz * cx, cx * sz * sy - cz * sx, -sy, sx * cy, cy * cx]
            x, y, z = n; nx = m[0] * x + m[1] * y + m[2] * z; ny = m[3] * x + m[4] * y + m[5] * z; nz = m[6] * x + m[7] * y + m[8] * z
            nl = math.sqrt(nx * nx + ny * ny + nz * nz); n[:] = [nx / nl, ny / nl, nz / nl] if nl > 0 else [0, 0, 0]
        elif id_ == 6:
            if not self.init: s["fade"] = f(0x6C); self.init = True
            sp = f(0x70); s["fade"] += sp
            if sp <= 0: s["fade"] = max(s["fade"], 0.0)
            elif s["fade"] > 1: s["fade"] = 1.0
        elif id_ == 7:
            if not self.init: s["r"] = [f(0x6C), f(0x70), f(0x74)]; self.init = True
            s["r"] = [_lim(s["r"][i] + f(0x78 + 4 * i)) for i in range(3)]
    def apply(self):
        l = dict(self.l); l["rgb"] = list(l["rgb"]); s = self.s
        if self.id == 1: l["rgb"] = [_clamp(c + s["flick"]) for c in l["rgb"]]
        elif self.id == 2: l["rgb"] = [_clamp(int(c * s["wave"])) for c in l["rgb"]]
        elif self.id == 3: l["dir"] = list(s["n"])
        elif self.id == 6: l["rgb"] = [_clamp(int(c * s["fade"])) for c in l["rgb"]]
        elif self.id == 7:
            rx, ry, _ = s["r"]; l["dir"] = [math.sin(ry) * math.cos(rx), math.sin(rx), math.cos(ry) * math.cos(rx)]
        return l

def describe(lights):
    out = []
    for l in lights:
        raw, a = l["raw"], l["attr"]; f = lambda o: struct.unpack_from("<f", raw, o)[0]
        if a == 1: out.append("Flicker +-%d every tick (30/s)" % abs(struct.unpack_from("<b", raw, 0x70)[0]))
        elif a == 2: out.append("Wave centre %.2f range %.2f speed %.2f Hz" % (f(0x6C), f(0x70), f(0x74)))
        elif a == 3: out.append("Spot Rotate %.3f/%.3f/%.3f rad per tick" % (f(0x6C), f(0x70), f(0x74)))
        elif a == 6: out.append("Fade start %.2f speed %.3f/tick" % (f(0x6C), f(0x70)))
        elif a == 7: out.append("Shine rot speed %.3f/%.3f/%.3f" % (f(0x78), f(0x7C), f(0x80)))
    return out

def render_video(g, entries, path, seconds=4.0, W=640, H=360, seed=1, speed=1.0):
    """speed 1.0 = real time (30 fps). speed 0.25 = slow motion (same ticks, 4x longer)."""
    lights = P.lights_from_entries(entries)
    anims = [Anim(l, seed + i) for i, l in enumerate(lights)]
    if not any(a.animated() for a in anims): raise SystemExit("none of these lights is animated (no Flicker/Wave/Rotate/Fade/Shine)")
    sc = P.Scene(W, H); ticks = int(seconds * TICK); notes = describe(lights); hist = []
    tmp = tempfile.mkdtemp(prefix="relitvid")
    try:
        for t in range(ticks):
            cur = []
            for a in anims:
                if a.animated(): a.step(); cur.append(a.apply())
                else: cur.append(a.l)
            out, _ = P.shade(sc, g, cur)
            br = max(sum(c["rgb"]) / 3.0 for c in cur if True) if cur else 0; hist.append(br)
            img = Image.fromarray((out * 255).astype(np.uint8)); d = ImageDraw.Draw(img)
            d.text((8, 6), "RE4UHDMakeLit - animated light preview (approximate scene, game timing: 30 ticks/s)", fill=(255, 255, 255))
            for i, n in enumerate(notes[:3]): d.text((8, 20 + 12 * i), n, fill=(255, 220, 150))
            gy0, gh, gw = H - 52, 44, W - 16; d.rectangle([8, gy0, 8 + gw, gy0 + gh], outline=(90, 90, 90))
            pts = hist[-gw:]; lo, hi = min(hist), max(hist); span = max(hi - lo, 8.0); lo = lo - 0.1 * span
            for i in range(1, len(pts)):
                d.line([8 + i - 1, gy0 + gh - (pts[i - 1] - lo) / (span * 1.2) * gh, 8 + i, gy0 + gh - (pts[i] - lo) / (span * 1.2) * gh], fill=(255, 190, 90))
            d.text((12, gy0 + 2), "light brightness (mean RGB) per tick", fill=(160, 160, 160))
            img.save(os.path.join(tmp, "f%05d.png" % t))
        fps = TICK * speed
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "%g" % fps, "-i", os.path.join(tmp, "f%05d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", path], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return path
