"""mapcli.py - command line glue for map commands (mapinfo / maprender / mapplan / new)."""
import os, sys, json, struct
import numpy as np
from PIL import Image
import rmap, mapview as MV, etsbuild as B, etslights as E, relit as R

def pick(files, kind, explicit, stem=None):
    if explicit: return explicit
    c = files.get(kind, [])
    if stem:
        for p in c:
            if os.path.splitext(os.path.basename(p))[0].lower().startswith(stem): return p
    return c[0] if c else None

def resolve(a):
    src = a.src if hasattr(a, "src") else a.map
    f = rmap.find_files(src)
    smd = pick(f, "smd", getattr(a, "smd", None)); stem = os.path.splitext(os.path.basename(smd))[0].lower() if smd else None
    return dict(files=f, smd=smd, smx=pick(f, "smx", getattr(a, "smx", None), stem), pack=pick(f, "pack", getattr(a, "pack", None), stem),
                ets=pick(f, "ets", getattr(a, "ets", None), stem), lit=pick(f, "lit", getattr(a, "lit", None), stem))

def info(a):
    r = resolve(a); f = r["files"]
    print("files found: SMD %d, SMX %d, pack %d, ETS %d, LIT %d, other %d" % tuple(len(f[k]) for k in ("smd", "smx", "pack", "ets", "lit", "other")))
    if not r["smd"]: print("no .SMD found (a .udas archive is not read yet)"); return
    M = rmap.build_map(r["smd"], r["smx"], r["pack"]); s = M.smd; lo, hi = rmap.bounds(M)
    print("\nSMD %s: magic 0x%04X, %d placement lines, %d BIN models (%d used), %d triangles" % (os.path.basename(r["smd"]), s["magic"], len(s["lines"]), len(s["bins"]), len({l.bin_id for l in s["lines"]}), len(M.V)))
    print("bounds (editor units = game/100): x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f   size %.1f x %.1f x %.1f" % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]))
    if len(M.V):
        fl = B.floor_level(M); print("main floor y ~ %.2f, height to top %.1f" % (fl, hi[1] - fl))
    print("TPL textures: %d  (%d with pixels in the pack)%s" % (len(s["tpl"]), sum(1 for k in M.keys if k in M.textures), "" if r["pack"] else "  - no .pack given: untextured tints"))
    print("SMX entries: %d" % len(M.smx)); [print("  note:", n) for n in M.notes]
    if r["ets"]:
        nm = E.names(); lines = E.parse_ets(r["ets"]); import collections
        c = collections.Counter(l["model"] for l in lines); print("\nETS %s: %d models: %s" % (os.path.basename(r["ets"]), len(lines), ", ".join("%dx %s" % (v, nm.get(k, "0x%X" % k)) for k, v in c.most_common(8))))
    if r["lit"]:
        g, ents = R.parse_lit(r["lit"])[0]; import lint
        print("\nLIT %s group 0: fog type %d, %d lights" % (os.path.basename(r["lit"]), g[8], len(ents))); print(lint.explain(r["lit"]).split("\n", 1)[1][:1500])

def ets_markers(ets_path):
    out = []
    if not ets_path: return out, {}
    nm = E.names(); pos = {}
    for l in E.parse_ets(ets_path):
        pos[l["ets_id"]] = l["pos"]; lab = "%d %s" % (l["ets_id"], nm.get(l["model"], "?").split(" ")[0][:8])
        col = (255, 170, 60) if l["model"] in E.RECIPES else (120, 200, 255)
        out.append((tuple(np.array(l["pos"]) / 100.0), lab, col))
    return out, pos

def render(a, r=None, M=None):
    r = r or resolve(a); W, H = [int(x) for x in a.size.lower().split("x")]
    M = M or rmap.build_map(r["smd"], r["smx"], r["pack"])
    for n in M.notes: print("note:", n, file=sys.stderr)
    lights = None; main = None; markers, epos = ets_markers(r["ets"])
    cams, (lo, hi, size) = MV.make_cams(M, W, H)
    if a.cam:
        eye = tuple(float(x) for x in a.cam.split(",")); look = tuple(float(x) for x in a.look.split(",")) if a.look else tuple((lo + hi) / 2)
        cams = {"custom": MV.Camera(eye, look, W=W, H=H)}
    views = list(cams) if a.views == "auto" else [v for v in a.views.split(",")]
    if a.cam: views = ["custom"]
    leon = tuple(float(x) for x in a.leon.split(",")) if a.leon else None
    ims = []
    for v in views:
        cam = cams[v]
        if r["lit"]:
            main_b, ents = R.parse_lit(r["lit"])[0]; main = bytes(main_b); lights, skipped = MV.world_lights(ents, epos, cam, leon)
            if skipped: print("note: %d light(s) skipped (ETS-bound without an .ETS, or other parent)" % skipped, file=sys.stderr)
        cut = (lo[1] + 0.75 * size[1]) if v == "top" else None
        Mv = M; mk = markers
        if r["ets"] and not getattr(a, "no_ets_models", False):
            import copy, etsgeo, xmodels
            Mv = copy.copy(M); Mv.keys = list(M.keys); Mv.textures = dict(M.textures); Mv.Lets = None; Mv.n_room = len(M.V)
            placed, missing = etsgeo.add_ets_models(Mv, r["ets"], main, lights, getattr(a, "xfile", None) or xmodels.XFILE)
            if v == views[0]:
                print("ETS models placed: %d%s" % (placed, ("  (no model for ETS id: %s)" % ", ".join("0x%02X x%d" % kv for kv in sorted(missing.items()))) if missing else ""), file=sys.stderr)
            if placed: mk = [x for x in markers if x[2] == (255, 170, 60)] if False else []
        ims.append(MV.render(Mv, cam, lights, main, [] if a.no_markers else mk, not a.no_tex, cut, a.detail if lights is not None else None, a.exposure, a.min_ambient, a.flipv, leon=leon, max_tris=getattr(a, "max_tris", 120000), label="%s%s" % (v, " (lit by %s)" % os.path.basename(r["lit"]) if r["lit"] else "")))
    if len(ims) == 1: ims[0].save(a.out)
    else:
        cols = 2; rows = (len(ims) + 1) // 2; sheet = Image.new("RGB", (W * cols, H * rows))
        for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * W, (i // cols) * H))
        sheet.save(a.out)
    print("wrote", a.out)

def plan(a):
    r = resolve(a); M = rmap.build_map(r["smd"], r["smx"], r["pack"])
    spec = {"name": a.name, "main": {"preset": a.preset, "density": a.density} if a.preset or a.density else {}, "auto": {"lamps": {"count": a.lamps, "spacing": a.spacing, "kind": a.kind, "drop": a.drop}}}
    if a.flashlight: spec["flashlight"] = {"entries": "single"}
    _build(spec, a.out_dir, M, r, True)

def new(a):
    spec = json.load(open(a.spec)); M = None; r = None
    if a.map: r = resolve(a); M = rmap.build_map(r["smd"], r["smx"], r["pack"])
    _build(spec, a.out_dir, M, r, not a.no_preview)

def _build(spec, out_dir, M, r, preview):
    lit, ets, rep = B.build(spec, out_dir, M); print("\n".join(rep))
    if preview and M is not None:
        class A: pass
        b = A(); b.src = None; b.smd = r["smd"]; b.smx = r["smx"]; b.pack = r["pack"]; b.ets = ets; b.lit = lit; b.views = "auto"; b.cam = None; b.look = None; b.size = "960x540"
        b.out = os.path.join(out_dir, "preview.png"); b.no_tex = False; b.flipv = False; b.detail = 4.0; b.exposure = 0.0; b.min_ambient = 0.06; b.leon = None; b.no_markers = False
        r2 = dict(r); r2["ets"] = ets; r2["lit"] = lit; render(b, r2, M)

def run(a):
    {"mapinfo": info, "maprender": render, "mapplan": plan, "new": new}[a.cmd](a)
