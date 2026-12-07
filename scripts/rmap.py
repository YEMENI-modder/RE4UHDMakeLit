#!/usr/bin/env python3
"""rmap.py - read an RE4 UHD map: .SMD (placement lines + BIN models + TPL), .SMX (render flags), .pack (textures), .ETS (see etslights.py).
Ported from Re4QuadRemake (RoomSmdLoader.cs, UhdSmdExtract.cs, UhdBinDecoder.cs, UhdTplDecoder.cs, SmxRaw.cs, ImagePackHDLoader.cs).
Units: SMD vertex / placement values are game units; like Quad everything is divided by 100 -> 'editor units' (ETS/LIT positions are game units = editor*100).
Only checked against a synthetic map written by dev_synth_map.py (no real SMD was available) - see references/map_notes.md."""
import struct, io, os, glob, zipfile, tempfile, math
import numpy as np

POS_SCALE = 100.0

# ------------------------------------------------------------------ BIN
class Bin:
    def __init__(self): self.pos = self.nrm = self.uv = self.col = self.col_a = None; self.materials = []

def _rd(f, fmt):
    n = struct.calcsize(fmt); b = f.read(n)
    if len(b) < n: raise EOFError("unexpected end of file")
    return struct.unpack("<" + fmt, b)

def _faces(ftype, fcount, pos):
    """port of Get_face_index_parts. returns (list of (i1,i2,i3), new indexPos)"""
    out = []
    if ftype == 5:
        a = pos
        for _ in range(fcount // 3):
            p1, p2, p3 = a, a + 1, a + 2; a += 3; pos += 3
            if p1 != p2 and p1 != p3 and p2 != p3: out.append((p1, p2, p3))
    elif ftype == 6:
        a = pos; p1, p2, p3 = a, a + 1, a + 2; a += 3; bk = -1; bk *= -1; pos += 3
        out.append((p1, p2, p3))
        for _ in range(1, fcount - 2):
            bk *= -1; p1, p2, p3 = p2, p3, a; a += 1; pos += 1
            if p1 != p2 and p1 != p3 and p2 != p3: out.append((p1, p2, p3) if bk == 1 else (p3, p2, p1))
    elif ftype == 8:
        a = pos
        for _ in range(fcount // 4):
            p1, p2, p3, p4 = a, a + 1, a + 2, a + 3; a += 4; pos += 4
            if p1 != p2 and p1 != p3 and p2 != p3: out += [(p1, p2, p3), (p1, p3, p4)]
    elif ftype == 7:
        a = pos
        for i in range(2, fcount):
            p1, p2, p3 = a, a + i - 1, a + i
            if p1 != p2 and p1 != p3 and p2 != p3: out.append((p1, p2, p3))
        pos += fcount
    return out, pos

def read_bin(f, start):
    f.seek(start)
    h = {}
    (h["bone_offset"],) = _rd(f, "I")
    if h["bone_offset"] not in (0x60, 0x40, 0x50): raise ValueError("invalid BIN header 0x%X" % h["bone_offset"])
    (_u4, _u8, h["vcol"], h["uv"], h["weight"]) = _rd(f, "5I")
    (h["wcount"], h["bcount"], h["mcount"]) = _rd(f, "BBH")
    (h["mat"],) = _rd(f, "I"); (h["t1"], h["t2"], h["tpl_count"]) = _rd(f, "HHI")
    (_vs, _u29, h["w2"]) = _rd(f, "BBH"); (_morph, h["vpos"], h["vnrm"]) = _rd(f, "3I")
    (h["vpos_n"], h["vnrm_n"], _ver) = _rd(f, "HHI")
    b = Bin()
    f.seek(start + h["mat"]); idx = 0; mats = []
    for _ in range(h["mcount"]):
        m = f.read(24)
        if len(m) < 24: raise EOFError("material")
        mat = dict(flag=m[11], diffuse=m[12], bump=m[13], opacity=m[14])
        buf, _cnt = _rd(f, "II"); temp = f.tell(); (strips,) = _rd(f, "I"); faces = []
        for _ in range(strips):
            ft, fc = _rd(f, "HH"); fs, idx = _faces(ft, fc, idx); faces += fs
        f.seek(temp + buf); mats.append((mat, faces))
    n = idx; b.materials = mats
    f.seek(start + h["vpos"]); b.pos = np.frombuffer(f.read(12 * n), "<f4").reshape(-1, 3).astype(np.float64)
    f.seek(start + h["vnrm"]); b.nrm = np.frombuffer(f.read(12 * n), "<f4").reshape(-1, 3).astype(np.float64)
    f.seek(start + h["uv"]); b.uv = np.frombuffer(f.read(8 * n), "<f4").reshape(-1, 2).astype(np.float64)
    if h["vcol"] and (h["t2"] & 0x4000):
        f.seek(start + h["vcol"]); a = np.frombuffer(f.read(4 * n), "u1").reshape(-1, 4)       # a,r,g,b
        b.col = a[:, 1:4].astype(np.float64) / 255.0; b.col_a = a[:, 0].astype(np.float64) / 255.0
    b.header = h
    return b

# ------------------------------------------------------------------ SMD
class SmdLine:
    __slots__ = ("pos", "ang", "scale", "bin_id", "smx_id", "status")

def read_smd(path):
    with open(path, "rb") as f:
        magic, nlines = _rd(f, "HH")
        if magic not in (0x0040, 0x0140, 0x0031, 0x0020): raise ValueError("invalid SMD (magic 0x%04X)" % magic)
        off_bin, off_tpl, _none = _rd(f, "3I")
        if magic == 0x0140:
            (k,) = _rd(f, "I"); f.read(4 * k)
        lines = []; nbin = 0
        for _ in range(nlines):
            v = _rd(f, "9f"); bid, ff, smx = _rd(f, "HBB"); _rd(f, "7I"); (st,) = _rd(f, "I")
            l = SmdLine(); l.pos, l.ang, l.scale = v[0:3], v[3:6], v[6:9]; l.bin_id, l.smx_id, l.status = bid, smx, st
            lines.append(l); nbin = max(nbin, bid + 1)
        f.seek(off_bin); offs = []
        for _ in range(nbin):
            if f.tell() >= os.path.getsize(path): break
            (o,) = _rd(f, "I")
            if o == 0: break
            offs.append(o + off_bin)
        bins = {}; errs = []
        for i, o in enumerate(offs):
            try: bins[i] = read_bin(f, o)
            except Exception as e: errs.append("BIN %d: %s" % (i, e))
        tpl = []
        try:
            f.seek(off_tpl); (rel,) = _rd(f, "I"); t0 = rel + off_tpl; f.seek(t0)
            magic_t, amount, start = _rd(f, "3I")
            if magic_t not in (0x78563412, 0x12345678): raise ValueError("invalid TPL")
            f.seek(start + t0); offs_t = []
            for _ in range(amount): img, _pal = _rd(f, "II"); offs_t.append(img)
            for o in offs_t:
                f.seek(o + t0); w, h = _rd(f, "HH"); (pf, second) = _rd(f, "II"); f.seek(second + t0); pack_id, tex_id = _rd(f, "II")
                tpl.append(dict(w=w, h=h, pack=pack_id, tex=tex_id, key="%08X/%04d" % (pack_id, tex_id)))
        except Exception as e: errs.append("TPL: %s" % e)
    return dict(magic=magic, lines=lines, bins=bins, tpl=tpl, errors=errs)

def read_smx(path):
    d = open(path, "rb").read()
    if d[0] != 0x10: raise ValueError("invalid SMX (magic must be 0x10)")
    n = d[1]; out = {}
    for i in range(n):
        r = d[16 + 144 * i:16 + 144 * (i + 1)]
        if len(r) < 144: break
        sid = r[0]
        if sid in out: continue
        out[sid] = dict(id=sid, mode=r[1], opacity=r[2], culling=r[3], light_switch=struct.unpack_from("<I", r, 4)[0], flags=struct.unpack_from("<I", r, 8)[0],
                        alpha=r[8], rgb=tuple(r[12:15]))
    return out

# ------------------------------------------------------------------ PACK (textures)
def read_pack(path, wanted=None):
    from PIL import Image
    d = open(path, "rb").read(); pack_id, amount = struct.unpack_from("<II", d, 0)
    offs = struct.unpack_from("<%dI" % amount, d, 8); out = {}; fails = 0
    for i, o in enumerate(offs):
        if o == 0 or (wanted is not None and i not in wanted): continue
        try:
            ln, _ff, _pid, _type = struct.unpack_from("<IIII", d, o); img = d[o + 16:o + 16 + ln]
            if len(img) < 4: continue
            im = Image.open(io.BytesIO(img)); im.load(); out["%08X/%04d" % (pack_id, i)] = im.convert("RGBA")
        except Exception: fails += 1
    out["_failed"] = fails
    return out

# ------------------------------------------------------------------ rotation (OpenTK row-vector convention: v' = v * Rx * Ry * Rz)
def rot_matrix(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, sx], [0, -sx, cx]]); Ry = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]); Rz = np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
    return Rx @ Ry @ Rz

class GameMap:
    """Triangle soup in EDITOR units (game/100): V (T,3,3), N (T,3,3) vertex normals, UV (T,3,2), C (T,3,3) vertex colours, tex (T,) index into keys (-1 none),
    obj (T,) SMD line index, smx (T,) SMX id."""
    def __init__(self): self.keys = []; self.textures = {}; self.smd = None; self.smx = {}; self.notes = []

def build_map(smd_path, smx_path=None, pack_path=None):
    s = read_smd(smd_path); M = GameMap(); M.smd = s; M.notes += s["errors"]
    if smx_path and os.path.exists(smx_path): M.smx = read_smx(smx_path)
    tplkeys = [t["key"] for t in s["tpl"]]
    if pack_path and os.path.exists(pack_path):
        need = {t["tex"] for t in s["tpl"]} or None
        tx = read_pack(pack_path, need); M.notes.append("textures decoded: %d (failed %d)" % (len(tx) - 1, tx.pop("_failed")))
        M.textures = tx
    keyidx = {}; V = []; N = []; UV = []; C = []; T = []; O = []; X = []; AT = []; CA = []
    for li, ln in enumerate(s["lines"]):
        b = s["bins"].get(ln.bin_id)
        if b is None: continue
        R = rot_matrix(*ln.ang); sc = np.array([x if x != 0 else 1.0 for x in ln.scale]); p = np.array(ln.pos) / POS_SCALE
        for mat, faces in b.materials:
            if not faces: continue
            f = np.array(faces, dtype=np.int64)
            if f.max() >= len(b.pos): continue
            pos = (b.pos[f] / POS_SCALE * sc) @ R + p                      # scale -> rotate -> translate
            nrm = b.nrm[f] @ R; l = np.linalg.norm(nrm, axis=-1, keepdims=True); nrm = np.where(l > 1e-9, nrm / np.maximum(l, 1e-9), 0)
            key = tplkeys[mat["diffuse"]] if mat["diffuse"] < len(tplkeys) else None
            if key not in keyidx: keyidx[key] = len(keyidx)
            akey = tplkeys[mat["opacity"]] if (mat["flag"] & 0x04) and mat["opacity"] < len(tplkeys) else None     # opacity map: its ALPHA gates visibility (baked shadows etc.)
            if akey is not None and akey not in keyidx: keyidx[akey] = len(keyidx)
            AT.append(np.full(len(f), keyidx[akey] if akey is not None else -1))
            CA.append(b.col_a[f] if b.col_a is not None else np.ones((len(f), 3)))
            V.append(pos); N.append(nrm); UV.append(b.uv[f]); C.append(b.col[f] if b.col is not None else np.ones((len(f), 3, 3)))
            T.append(np.full(len(f), keyidx[key] if key is not None else -1)); O.append(np.full(len(f), li)); X.append(np.full(len(f), ln.smx_id))
    if not V: M.V = np.zeros((0, 3, 3)); M.N = M.V.copy(); M.UV = np.zeros((0, 3, 2)); M.C = M.V.copy(); M.tex = np.zeros(0, int); M.obj = M.tex.copy(); M.smx_id = M.tex.copy(); M.atex = M.tex.copy(); M.CA = np.zeros((0, 3))
    else:
        M.V = np.concatenate(V); M.N = np.concatenate(N); M.UV = np.concatenate(UV); M.C = np.concatenate(C)
        M.tex = np.concatenate(T); M.obj = np.concatenate(O); M.smx_id = np.concatenate(X); M.atex = np.concatenate(AT); M.CA = np.concatenate(CA)
    M.keys = [k for k, _ in sorted(keyidx.items(), key=lambda kv: kv[1])]
    return M

def bounds(M):
    if len(M.V) == 0: return (0, 0, 0), (0, 0, 0)
    a = M.V.reshape(-1, 3); return tuple(a.min(0)), tuple(a.max(0))

# ------------------------------------------------------------------ find files (folder / zip / explicit)
def find_files(src):
    """src: folder, .zip, or a single file -> dict smd/smx/pack/ets/lit (lists of paths). Zips are extracted to a temp dir."""
    if os.path.isfile(src) and src.lower().endswith(".zip"):
        d = tempfile.mkdtemp(prefix="relitmap"); zipfile.ZipFile(src).extractall(d); src = d
    files = [src] if os.path.isfile(src) else [p for p in glob.glob(os.path.join(src, "**", "*"), recursive=True) if os.path.isfile(p)]
    out = {k: [] for k in ("smd", "smx", "pack", "ets", "lit", "other")}
    for p in sorted(files):
        e = p.lower().rsplit(".", 1)[-1] if "." in p else ""
        out[{"smd": "smd", "smx": "smx", "pack": "pack", "ets": "ets", "lit": "lit"}.get(e, "other")].append(p)
    return out
