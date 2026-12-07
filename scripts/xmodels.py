"""xmodels.py - real ETS models from the 2007 "Xfile" set (etcmodel/*.pmd + *.tga + EtcModelsJson/*.JSON), read like Re4QuadRemake does
(third_party/PMD/PmdDecoder.cs + src/Class/Model3D.cs). Units are EDITOR units (game/100) so they drop straight into a map.
Placement (Quad ObjShaderVert.vert): world = (local * ETS scale) * Rx*Ry*Rz (row vectors, angles = radians) + ETS position/100."""
import os, json, struct, math
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); XFILE = os.path.join(HERE, "..", "assets", "xfile")
_cache = {}

def read_pmd(path):
    d = open(path, "rb").read(); o = 58
    def i32():
        nonlocal o; v = struct.unpack_from("<i", d, o)[0]; o += 4; return v
    def names():
        nonlocal o; n = i32(); out = [None] * n
        for _ in range(n):
            L = i32(); s = d[o:o + L].decode("utf-8", "replace"); o += L; out[i32()] = s
        return out
    names(); names(); o += 4; ns = i32(); skel = []
    for _ in range(ns):
        o += 4; skel.append(struct.unpack_from("<26f", d, o)); o += 104
    nodes = []
    for _ in range(i32()):
        si = i32(); o += 32; nm = i32(); texi = [i32() for _ in range(nm)]; o += 8; meshes = []
        for im in range(nm):
            if i32() != 64: meshes.append(None); continue
            g = i32(); idx = np.frombuffer(d, "<u2", g, o); o += (g + 1) * 2 + 2
            nv = len(set(idx.tolist())); vb = np.frombuffer(d, "<f4", nv * 16, o).reshape(nv, 16); o += nv * 64
            meshes.append(dict(idx=idx.astype(np.int64), v=vb, tex=texi[im]))
        nb = i32(); o += nb * (4 + 52 + 16)
        nodes.append(dict(skel=si, meshes=meshes))
    nt = i32(); tex = []
    for _ in range(nt):
        o += 72; L = i32(); tex.append(d[o:o + L].decode("utf-8", "replace")); o += L
    return dict(skel=skel, nodes=nodes, tex=tex)

def _vec(s): return np.array(json.loads(s), float)

def _json(key, root):
    p = os.path.join(root, "EtcModelsJson", key + ".JSON")
    if not os.path.exists(p):
        for f in os.listdir(os.path.join(root, "EtcModelsJson")):
            if f.lower() == key.lower() + ".json": p = os.path.join(root, "EtcModelsJson", f)
    if not os.path.exists(p): return None
    j = json.load(open(p, encoding="utf-8-sig"))["ModelJson"]; return j

def load_model(key, root=XFILE):
    """-> dict(V (T,3,3), N (T,3,3), UV (T,3,2), texname (T,) , textures {name: HxWx4 float}, blend, lo, hi) in editor units, or None."""
    ck = (os.path.abspath(root), key.lower())
    if ck in _cache: return _cache[ck]
    j = _json(key, root); res = None
    if j:
        V = []; N = []; U = []; TN = []; texs = {}; black = set(j.get("BlackListTextures") or [])
        fixes = {f["Key"]: f for f in (j.get("FixPmds") or [])}
        for ent in j["PmdList"]:
            p = os.path.join(root, ent["Key"].replace("\\", os.sep), ent["Value"])
            if not os.path.exists(p): continue
            try: pm = read_pmd(p)
            except Exception: continue
            fx = fixes.get(ent["Value"]); rot = _vec(fx["Rotation"]) if fx else np.zeros(3); fpos = _vec(fx["Position"]) if fx else np.zeros(3); fsc = _vec(fx["Scale"]) if fx else np.ones(3)
            cx, sx_ = math.cos(rot[0]), math.sin(rot[0]); cy, sy_ = math.cos(rot[1]), math.sin(rot[1]); cz, sz_ = math.cos(rot[2]), math.sin(rot[2])
            Rx = np.array([[1, 0, 0], [0, cx, sx_], [0, -sx_, cx]]); Ry = np.array([[cy, 0, -sy_], [0, 1, 0], [sy_, 0, cy]]); Rz = np.array([[cz, sz_, 0], [-sz_, cz, 0], [0, 0, 1]])
            Rf = Ry @ Rx @ Rz                                   # Quad: point * ry * rx * rz
            for nd in pm["nodes"]:
                sk = pm["skel"][nd["skel"]]; scl = np.array(sk[0:3]) * fsc; off = np.array(sk[7:10]) + fpos
                for m in nd["meshes"]:
                    if not m: continue
                    tn = pm["tex"][m["tex"]] if m["tex"] < len(pm["tex"]) else ""
                    if tn in black or not tn: tn = ""
                    P = (m["v"][:, 0:3] @ Rf) * scl + off
                    Nr = (m["v"][:, 7:10] @ Rf) / np.where(np.abs(scl) > 1e-8, scl, 1.0); nl = np.linalg.norm(Nr, axis=1)
                    Nr = np.where(nl[:, None] > 1e-6, Nr / np.maximum(nl, 1e-9)[:, None], 0.0)
                    # vertices are stored in order of first use: the index list refers to them by the ORIGINAL id -> remap
                    ids = sorted(set(m["idx"].tolist())); remap = {v: i for i, v in enumerate(ids)}
                    ix = np.array([remap[v] for v in m["idx"]]); n3 = len(ix) // 3 * 3; ix = ix[:n3].reshape(-1, 3)
                    V.append(P[ix]); N.append(Nr[ix]); U.append(m["v"][:, 10:12][ix]); TN += [tn] * len(ix)
                    if tn and tn not in texs:
                        tp = os.path.join(root, ent["Key"].replace("\\", os.sep), tn)
                        for cand in (tp, tp + ".png", os.path.splitext(tp)[0] + ".png"):
                            if os.path.exists(cand):
                                texs[tn] = np.asarray(Image.open(cand).convert("RGBA"), dtype=np.float32) / 255.0; break
        if V:
            V = np.concatenate(V); res = dict(V=V, N=np.concatenate(N), UV=np.concatenate(U), texname=np.array(TN), textures=texs,
                                              blend=bool(j.get("EnableBlend")), atest=bool(j.get("EnableAlphaTest")), lo=V.reshape(-1, 3).min(0), hi=V.reshape(-1, 3).max(0))
    _cache[ck] = res; return res

def model_key_for(game_id, info):
    return info.get(game_id)

def info_map(path):
    return {int(o["GameId"], 16): o["ModelKey"] for o in json.load(open(path, encoding="utf-8-sig"))["ObjInfos"] if not o.get("UseInternalModel")}
