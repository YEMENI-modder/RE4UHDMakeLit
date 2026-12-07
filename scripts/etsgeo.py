"""etsgeo.py - put the real ETS models (Xfile set, see xmodels.py) into a GameMap so maprender shows them lit like the game does."""
import os, numpy as np
import xmodels as X, etslights as E

JSON_INFO = E.JSON

def rot_xyz(a):
    cx, sx, cy, sy, cz, sz = np.cos(a[0]), np.sin(a[0]), np.cos(a[1]), np.sin(a[1]), np.cos(a[2]), np.sin(a[2])
    Rx = np.array([[1, 0, 0], [0, cx, sx], [0, -sx, cx]]); Ry = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]); Rz = np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
    return Rx @ Ry @ Rz              # Quad: Rx * Ry * Rz with row vectors (v * M)

def add_ets_models(M, ets_path, main=None, lights=None, root=X.XFILE, only=None):
    """Appends the ETS models to M (in place). lights = litbake-style list [dict(raw, pos editor units)] or None (unlit). Returns (placed, missing{model id: count})."""
    import litbake
    info = X.info_map(JSON_INFO); missing = {}; placed = 0
    n0 = len(M.V); parts = dict(V=[], N=[], UV=[], tex=[], L=[], atex=[], CA=[]); keyidx = {k: i for i, k in enumerate(M.keys)}
    G = [dict(raw=l["raw"], pos=np.array(l["pos"], float) * 100.0) for l in lights] if (lights is not None and main is not None) else None
    for ln in E.parse_ets(ets_path):
        mid = ln["model"]
        if only is not None and mid not in only: continue
        key = info.get(mid); m = X.load_model(key, root) if key else None
        if not m: missing[mid] = missing.get(mid, 0) + 1; continue
        R = rot_xyz(ln["angle"]); pos = np.array(ln["pos"], float) / 100.0
        V = m["V"].reshape(-1, 3) @ R + pos; N = m["N"].reshape(-1, 3) @ R; T = len(m["V"])
        if G is not None:
            c = (m["lo"] + m["hi"]) / 2; half = (m["hi"] - m["lo"]) / 2; center = (pos + c @ R) * 100.0; axis = np.array([0, 1.0, 0]) @ R; axis /= max(np.linalg.norm(axis), 1e-6)
            L = litbake.bake_instance(V * 100.0, N, center, axis, max(half[0], half[2]) * 100.0, half[1] * 100.0, pos * 100.0, ln["ets_id"], main, G).reshape(T, 3, 3)
        else: L = np.full((T, 3, 3), np.nan)
        tx = np.empty(T, int)
        for i, tn in enumerate(m["texname"]):
            k = "xfile/" + (tn or "none")
            if k not in keyidx:
                keyidx[k] = len(keyidx); M.keys.append(k)
                if tn in m["textures"]: M.textures[k] = m["textures"][tn] * 255.0      # GameMap textures are 0..255
            tx[i] = keyidx[k]
        parts["V"].append(V.reshape(T, 3, 3)); parts["N"].append(N.reshape(T, 3, 3)); parts["UV"].append(m["UV"]); parts["tex"].append(tx); parts["L"].append(L)
        parts["atex"].append(np.full(T, -1)); parts["CA"].append(np.ones((T, 3))); placed += 1
    if placed:
        T = sum(len(p) for p in parts["V"]); cat = {k: np.concatenate(v) for k, v in parts.items()}
        Lfull = np.full((n0 + T, 3, 3), np.nan); Lfull[n0:] = cat["L"]; M.n_room = n0
        M.V = np.concatenate([M.V, cat["V"]]); M.N = np.concatenate([M.N, cat["N"]]); M.UV = np.concatenate([M.UV, cat["UV"]])
        M.C = np.concatenate([M.C, np.ones((T, 3, 3))]); M.tex = np.concatenate([M.tex, cat["tex"]]); M.obj = np.concatenate([M.obj, np.full(T, -1)]); M.smx_id = np.concatenate([M.smx_id, np.full(T, -1)])
        M.atex = np.concatenate([M.atex, cat["atex"]]); M.CA = np.concatenate([M.CA, cat["CA"]]); M.Lets = Lfull
    return placed, missing
