#!/usr/bin/env python3
"""make_lit.py - RE4UHDMakeLit command line.
  main    --preset silent_hill [--density dense] [--fog-color R,G,B] [--set field=value] [--mode sop|quad|both] [--png f]
  flash   --entries single|multi [--origin head|waist] [--affects leon,enemies,stage,items,ashley] [--range far] [--width narrow] [--power strong] [--color R,G,B]
  fire    --kind candle|match|oil_lamp|torch|fireplace|campfire [--pos x,y,z | --ets N] [--size small] [--strength dim] [--flicker soft] [--warmth orange] [--glow]
  light   --type 0..7 [--pos x,y,z | --ets N] [--radius R] [--intensity I] [--color R,G,B] [--mask 0x57] [--dir x,y,z] [--cutoff deg]
          [--flicker N | --wave c,r,hz,phase | --rotate rx,ry,rz | --fade start,speed]
  (flash/fire/light) [--into base.LIT --out new.LIT]  append to group 0 of a LIT (Leon flashlights stay at the front: earlier lights are safer from the 8-lights-per-object limit)
  (flash/fire/light) [--video out.mp4 --seconds 4 --slow 0.25]  MP4 of the motion (flicker/wave/rotate/fade/shine)
  video file.LIT --entry N [N..] --out out.mp4   animate lights of an existing LIT
  ets file.ETS [--list] [--kinds ..] [--windows] [--unknown-lights] [--glow] [--lift N] [--into base.LIT --out new.LIT]  lights bound to ETS models
  flashcheck file.LIT [--entry N]   check Leon flashlight rules (position 0, direction 0,0,1, Parent 1, Part)
  flashfix file.LIT --out new.LIT [--origin head|waist] [--entry N]   auto-fix them
  inspect file.LIT | build ... --out new.LIT | fromsop main.txt entry0.txt .. --out new.LIT
"""
import argparse, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relit as R

def tup(s, n=None, cast=float): return tuple(cast(x) for x in s.split(","))
def num(v): return float(v) if v and v.replace(".", "", 1).replace("-", "", 1).isdigit() else v

def parse_sets(items):
    kw = {}
    for s in items or []:
        k, v = s.split("=", 1); kind = R.MAIN_FIELDS[k][1]
        kw[k] = tup(v, cast=int) if kind == "rgb" else (float(v) if kind == "f" else int(v, 0))
    return kw

def main_from_args(a):
    kw = {}; base = None
    if getattr(a, "like", None): base, _nm = R.game_main(a.like); print("# Main Light copied from real game LIT", _nm, "(then your overrides)", file=sys.stderr)
    if a.preset: kw.update(R.FOG_PRESETS[a.preset])
    if a.density: kw["fog_end"] = R.DENSITY_END[a.density]; kw.setdefault("fog_type", 5 if not base else base[8]); kw.setdefault("fog_start", -1024.0)
    if a.fog_color: kw["fog_rgb"] = tup(a.fog_color, cast=int)
    kw.update(parse_sets(a.set)); return R.build_main(base, **kw)

def flash_from_args(a):
    col = tup(a.color, cast=int) if a.color else (255, 255, 255)
    return R.flashlight(num(a.range), num(a.width), num(a.power), col, a.entries, a.flash_attr, a.origin, a.affects.split(',') if a.affects else None)

def add_main(p): p.add_argument("--like", help="copy the Main Light of a real game LIT, e.g. r10c_02 (see calib --rooms)"); p.add_argument("--preset", choices=list(R.FOG_PRESETS)); p.add_argument("--density", choices=list(R.DENSITY)); p.add_argument("--fog-color"); p.add_argument("--set", action="append")
def add_flash(p): [p.add_argument("--" + n) for n in ("range", "width", "power", "color")]; p.add_argument("--origin", default="waist", choices=["head", "waist"], help="Part number: waist=4 (reference), head=0"); p.add_argument("--affects", help="comma list: leon,enemies,stage,items,ashley (single mode; default mask 0x73 = all five)"); p.add_argument("--entries", default="single", choices=["single", "multi"]); p.add_argument("--flash-attr", action="store_true")
def add_out(p): p.add_argument("--mode", default="both"); p.add_argument("--png"); p.add_argument("--into"); p.add_argument("--out"); p.add_argument("--video"); p.add_argument("--seconds", type=float, default=4.0); p.add_argument("--slow", type=float, default=1.0, help="1 = real time, 0.25 = 4x slow motion")

ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
p = sub.add_parser("main"); add_main(p); add_out(p)
p = sub.add_parser("flash"); add_flash(p); add_out(p)
p = sub.add_parser("fire"); add_out(p)
p.add_argument("--kind", default="candle", choices=list(R.FIRE)); p.add_argument("--pos"); p.add_argument("--ets", type=int)
p.add_argument("--size", default="normal"); p.add_argument("--strength", default="normal"); p.add_argument("--flicker", default="normal")
p.add_argument("--warmth"); p.add_argument("--glow", action="store_true"); p.add_argument("--mask", default="0x57")
p = sub.add_parser("light"); add_out(p)
p.add_argument("--type", type=int, required=True); p.add_argument("--pos"); p.add_argument("--ets", type=int); p.add_argument("--radius", type=float, default=3000)
p.add_argument("--intensity", type=float, default=1.0); p.add_argument("--color", default="255,255,255"); p.add_argument("--mask", default="0x57")
p.add_argument("--dir"); p.add_argument("--cutoff", type=float); p.add_argument("--edge", type=float, default=0.0); p.add_argument("--smooth", type=float)
p.add_argument("--flicker", type=int); p.add_argument("--wave"); p.add_argument("--rotate"); p.add_argument("--fade")
p = sub.add_parser("retone"); p.add_argument("src"); p.add_argument("--out", required=True)
p.add_argument("--mood", choices=list(__import__("retone").MOODS)); p.add_argument("--brightness", type=float, default=1.0); p.add_argument("--fog-density")
p.add_argument("--fog-color"); p.add_argument("--tint"); p.add_argument("--warm", type=float, default=0.0); p.add_argument("--light-scale", type=float, default=1.0)
p.add_argument("--include-flashlight", action="store_true"); p.add_argument("--group", type=int, default=0)
p.add_argument("--keep-only-group", action="store_true", help="write only the edited group (what most mods ship)")
p.add_argument("--add-fog", choices=list(R.DENSITY_END), help="rooms WITHOUT fog get one (absolute FogEnd 120k/60k/30k/15k)"); p.add_argument("--only", help="folder mode: glob filter, e.g. 'r1*'")
p = sub.add_parser("lint"); p.add_argument("file"); p.add_argument("--all-groups", action="store_true")
p = sub.add_parser("explain"); p.add_argument("file"); p.add_argument("--all-groups", action="store_true")
p = sub.add_parser("effect"); add_out(p); p.add_argument("--name", required=True, choices=list(__import__("effects").EFFECTS)); p.add_argument("--pos"); p.add_argument("--ets", type=int)
p.add_argument("--size", default="normal"); p.add_argument("--strength", default="normal"); p.add_argument("--color"); p.add_argument("--dir"); p.add_argument("--maskv")
p = sub.add_parser("ets"); add_out(p); p.add_argument("file"); p.add_argument("--list", action="store_true", help="only show what each ETS model would get")
p.add_argument("--kinds", help="comma list: candle,torch,oil_lamp,green_light,unknown_light,window"); p.add_argument("--windows", action="store_true"); p.add_argument("--unknown-lights", action="store_true")
p.add_argument("--vary", type=float, default=0.0, help="natural variation 0..1 (0.25 = like hand-tuned rooms)"); p.add_argument("--seed", type=int, default=1)
p.add_argument("--glow", action="store_true"); p.add_argument("--lift", type=float, help="flame height offset (game units) for every light; default per model is a guess")
p.add_argument("--size", default="normal"); p.add_argument("--strength", default="normal"); p.add_argument("--flicker", default="normal"); p.add_argument("--warmth")
p = sub.add_parser("calib"); p.add_argument("--fog", action="store_true"); p.add_argument("--rooms", action="store_true"); p.add_argument("--model", help="ETS model id like 0x10 or 16")
p = sub.add_parser("flashcheck"); p.add_argument("file"); p.add_argument("--entry", type=int, nargs="+"); p.add_argument("--group", type=int, default=0)
p = sub.add_parser("flashfix"); p.add_argument("file"); p.add_argument("--out", required=True); p.add_argument("--entry", type=int, nargs="+"); p.add_argument("--group", type=int, default=0)
p.add_argument("--origin", choices=["head", "waist"], help="also set Part number: head=0, waist=4")
# ---- map commands
def _mapargs(p):
    p.add_argument("src", help="folder, .zip, or a .SMD file"); p.add_argument("--smd"); p.add_argument("--smx"); p.add_argument("--pack"); p.add_argument("--ets"); p.add_argument("--lit")
p = sub.add_parser("mapinfo"); _mapargs(p)
p = sub.add_parser("maprender"); _mapargs(p); p.add_argument("--views", default="auto", help="auto | comma list of top,corner_a,corner_b,walk"); p.add_argument("--cam"); p.add_argument("--look")
p.add_argument("--size", default="960x540"); p.add_argument("--out", default="map.png"); p.add_argument("--no-tex", action="store_true"); p.add_argument("--flipv", action="store_true")
p.add_argument("--detail", type=float, default=4.0, help="lit renders: max triangle edge (editor units) before subdividing"); p.add_argument("--exposure", type=float, default=1.0, help="lit renders: 1 = as the game (default, clipped), 0 = auto exposure + soft tone curve, else a fixed multiplier")
p.add_argument("--min-ambient", type=float, default=0.06); p.add_argument("--leon", help="x,y,z (editor units): place Parent-1 lights (flashlight) here instead of at the camera"); p.add_argument("--no-markers", action="store_true"); p.add_argument("--no-ets-models", action="store_true", help="do not draw the real ETS models (Xfile set)"); p.add_argument("--xfile", help="folder with etcmodel/ + EtcModelsJson/ (default: the set bundled in assets/xfile)"); p.add_argument("--max-tris", type=int, default=120000)
p = sub.add_parser("mapplan"); _mapargs(p); p.add_argument("--lamps", type=int, default=8); p.add_argument("--spacing", type=float, default=6.0); p.add_argument("--drop", type=float, default=0.5)
p.add_argument("--kind", default="oil_lamp", choices=list(__import__("etsbuild").MODEL_OF)); p.add_argument("--name", default="newroom"); p.add_argument("--out-dir", default="out_room"); p.add_argument("--preset"); p.add_argument("--density"); p.add_argument("--flashlight", action="store_true")
p = sub.add_parser("new"); p.add_argument("--spec", required=True); p.add_argument("--out-dir", default="out_room"); p.add_argument("--map", help="folder/.zip/.SMD: needed for auto lamps and for the preview images"); p.add_argument("--smd"); p.add_argument("--smx"); p.add_argument("--pack"); p.add_argument("--no-preview", action="store_true")
p = sub.add_parser("video"); p.add_argument("file"); p.add_argument("--entry", type=int, nargs="+", required=True); p.add_argument("--group", type=int, default=0)
p.add_argument("--out", required=True); p.add_argument("--seconds", type=float, default=4.0); p.add_argument("--slow", type=float, default=1.0)
p = sub.add_parser("inspect"); p.add_argument("file"); p.add_argument("--mode", default="sop")
p = sub.add_parser("build"); add_main(p); add_flash(p); p.add_argument("--base"); p.add_argument("--out", required=True)
p = sub.add_parser("fromsop"); p.add_argument("files", nargs="+"); p.add_argument("--out", required=True)
a = ap.parse_args()

def finish(ents, a, main_for_png=None):
    if a.into:
        g, old = R.parse_lit(a.into)[0]
        fl = [e for e in old if e[1] == 6 and e[0x1C] == 1]; rest = [e for e in old if not (e[1] == 6 and e[0x1C] == 1)]
        R.write_lit(a.out, [(g, fl + rest + ents)]); print("wrote %s: %d lights (+%d)" % (a.out, len(fl) + len(rest) + len(ents), len(ents)))
    print(R.emit([("entry", e) for e in ents], a.mode))
    if a.png:
        import preview_png; preview_png.render(main_for_png or R.build_main(), ents, a.png)
    if getattr(a, "video", None):
        import preview_video; preview_video.render_video(main_for_png or R.build_main(), ents, a.video, a.seconds, speed=a.slow); print("video:", a.video)

if a.cmd == "main":
    g = main_from_args(a); print(R.emit([("main", g)], a.mode))
    if a.png: import preview_png; preview_png.render(g, None, a.png)
elif a.cmd == "flash": finish(flash_from_args(a), a)
elif a.cmd == "fire":
    pos = tup(a.pos) if a.pos else (0, 0, 0)
    finish(R.fire(a.kind, pos, a.ets, num(a.size), num(a.strength), num(a.flicker), num(a.warmth) if a.warmth else None, a.glow, int(a.mask, 0)), a)
elif a.cmd == "light":
    e = R.light(a.type, tup(a.pos) if a.pos else (0, 0, 0), a.radius, a.intensity, tup(a.color, cast=int), mask=int(a.mask, 0),
                flicker=a.flicker, wave=tup(a.wave) if a.wave else None, rotate=tup(a.rotate) if a.rotate else None,
                fade=tup(a.fade) if a.fade else None, direction=tup(a.dir) if a.dir else None, cutoff=a.cutoff, edge=a.edge,
                smooth=a.smooth, ets=a.ets)
    finish([e], a)
elif a.cmd == "retone":
    import retone, glob, fnmatch, lint as _lint
    fd = a.fog_density; fd = float(fd) if fd and fd.replace(".", "", 1).isdigit() else fd
    kw = dict(mood=a.mood, brightness=a.brightness, fog_density=fd, fog_color=tup(a.fog_color, cast=int) if a.fog_color else None,
              tint=tup(a.tint) if a.tint else None, warm=a.warm, light_scale=a.light_scale, include_flashlight=a.include_flashlight,
              group=a.group, keep_only_group=a.keep_only_group, add_fog=a.add_fog)
    if os.path.isdir(a.src):                      # ---- whole folder (group 0 only unless --group)
        os.makedirs(a.out, exist_ok=True); files = sorted(f for f in glob.glob(os.path.join(a.src, "*")) if f.upper().endswith(".LIT") and (not a.only or fnmatch.fnmatch(os.path.basename(f), a.only)))
        done = 0; errs = 0; first = None
        for f in files:
            out = os.path.join(a.out, os.path.basename(f)); ch = retone.retone(f, out, **kw); done += 1
            before = sum(1 for r in _lint.lint(f, (a.group,)) if r[0] == "ERROR"); after = sum(1 for r in _lint.lint(out, (0 if a.keep_only_group else a.group,)) if r[0] == "ERROR"); errs += max(0, after - before)
            first = first or (os.path.basename(f), ch)
        print("retoned %d LIT file(s) -> %s (group %d%s). New lint errors introduced: %d" % (done, a.out, a.group, " only, other groups dropped" if a.keep_only_group else ", other groups untouched", errs))
        if first: print("example (%s):\n  " % first[0] + "\n  ".join(first[1]))
    else:
        ch = retone.retone(a.src, a.out, **kw)
        print("wrote %s (group %d edited%s)" % (a.out, a.group, ", other groups dropped" if a.keep_only_group else ", other groups untouched")); print("\n".join(ch))
elif a.cmd == "lint":
    import lint, struct
    n = struct.unpack_from("<H", open(a.file, "rb").read(), 0)[0]
    res = lint.lint(a.file, tuple(range(n)) if a.all_groups else (0,))
    for lv, where, msg in sorted(res, key=lambda x: ("ERROR", "WARN", "INFO").index(x[0])): print("%-5s %-22s %s" % (lv, where, msg))
    print("summary: %d error, %d warn, %d info" % tuple(sum(1 for r in res if r[0] == k) for k in ("ERROR", "WARN", "INFO")))
elif a.cmd == "explain":
    import lint, struct
    n = struct.unpack_from("<H", open(a.file, "rb").read(), 0)[0]; print(lint.explain(a.file, tuple(range(n)) if a.all_groups else (0,)))
elif a.cmd == "effect":
    import effects
    o = dict(size=num(a.size), strength=num(a.strength))
    if a.color: o["color"] = tup(a.color, cast=int)
    if a.dir: o["dir"] = tup(a.dir)
    if a.maskv: o["mask"] = int(a.maskv, 0)
    ents = effects.effect(a.name, tup(a.pos) if a.pos else (0, 0, 0), a.ets, **o)
    print("#", a.name, "-", effects.EFFECTS[a.name][1], file=sys.stderr); finish(ents, a)
elif a.cmd == "ets":
    import etslights
    rows, ents = etslights.make(a.file, a.kinds.split(",") if a.kinds else None, a.windows, a.unknown_lights, a.glow, a.lift,
                                num(a.size), num(a.strength), num(a.flicker), num(a.warmth) if a.warmth else None, a.vary, a.seed)
    print(etslights.report(rows)); print("\n%d light(s) generated" % len(ents))
    if ents:
        base = R.parse_lit(a.into)[0][1] if a.into else []
        (n, where), total = etslights.budget(ents, a.file, base)
        print("Light budget: %d lights checked, worst spot is covered by %d lights (%s). %s" % (total, n, where, "OK (limit 8 per object)" if n <= 8 else "OVER the limit of 8 per object: an object only takes the first 8 in LIT order; use --kinds, a smaller --size, or fewer candles."))
    if not a.list and ents: finish(ents, a)
elif a.cmd == "calib":
    import json
    c = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "data", "game_calibration.json")))
    if a.fog:
        print("Real game fog (%d LITs, %d with fog): FogEnd min %.0f p10 %.0f p25 %.0f median %.0f p75 %.0f; types %s" % (c["files"], c["fogged"], *[c["fog_end"][k] for k in ("min", "p10", "p25", "median", "p75")], c["fog_types"]))
        for f in sorted(c["fogs"], key=lambda f: f["end"])[:12]: print("  %-14s type %d start %8.0f end %9.0f fogRGB %s scroll %s tev %d" % (f["file"], f["type"], f["start"], f["end"], f["rgb"], f["scroll"], f["tev"]))
    if a.rooms: print(" ".join(sorted(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "data", "game_main_lights.json"))))))
    if a.model:
        m = str(int(a.model, 0)); P = c["ets_models"].get(m)
        if not P: print("no data for model", a.model, "(models with lights in the game:", ", ".join("0x%X" % int(k) for k in c["ets_models"]) + ")")
        else:
            print("model %s: %d lights, median radius %s intensity %s offsetY %s" % (a.model, P["n"], P["median"]["radius"], P["median"]["intensity"], P["median"]["offY"]))
            for t in P["top"][:6]: print("  %dx type%d attr%d mask 0x%X rgb %s radius %s int %s flicker %s offY %s" % (t["count"], t["type"], t["attr"], t["mask"], t["rgb"], t["radius"], t["intensity"], t["flicker"], t["offY"]))
    print("flicker amounts used in the game (amount: count):", c["flicker_amounts"])
elif a.cmd == "flashcheck" or a.cmd == "flashfix":
    import flashlight
    groups = R.parse_lit(a.file); g, ents = groups[a.group]; idx = a.entry if a.entry else flashlight.candidates(ents)
    if not idx:
        print("no Leon flashlight candidate in group %d (looking for Parent 1 + Type 3/6 at 0,0,0 / pointing forward / long range, or a narrow long-range Type 6). Use --entry N to check a specific entry." % a.group)
        near = [i for i, e in enumerate(ents) if e[0] == 7 and e[1] in (3, 6) and e[0x1C] == 1]
        if near:
            print("\nNear misses - Leon-attached spots (Parent 1, Type 3/6) that were NOT accepted as flashlight candidates; their rule status:")
            for i in near:
                res = flashlight.check(ents[i]); bad = [r for r in res if r[0] in ("ERROR", "WARN")]
                print("  entry %d: %s" % (i, "; ".join("%s: %s" % (r[1], r[2]) for r in bad) if bad else "passes all rules"))
                print("           lights: %s" % [r[2] for r in res if r[1] == "mask"][0].replace("lights: ", ""))
            print("If one of these is meant as the flashlight, run: flashcheck --entry N")
        other = [(gi, flashlight.candidates(e)) for gi, (_g, e) in enumerate(groups) if gi != a.group and flashlight.candidates(e)]
        if other and a.group == 0: print("Flashlight-like lights exist in other groups %s, but ONLY group 0 counts: they will not work." % other)
        sys.exit(0)
    bad = 0
    for i in idx:
        res = flashlight.check(ents[i]); print("== group %d, entry %d ==" % (a.group, i))
        for lv, rule, msg, fixd in res: print("  %-5s %-12s %s%s" % (lv, rule, msg, ("   -> fix: " + fixd) if fixd and lv != "INFO" else "")); bad += lv == "ERROR"
        if a.cmd == "flashfix":
            ents[i], ch = flashlight.fix(ents[i], a.origin); print("  fixed:", ", ".join(ch) if ch else "nothing to change")
    if a.group != 0: print("\nNOTE: only group 0 counts in the game; a flashlight in group %d has no effect." % a.group)
    if a.cmd == "flashfix": groups[a.group] = (g, ents); R.write_lit(a.out, groups); print("wrote", a.out)
    else: print("\n%d error(s). Errors mean the flashlight will not work in game." % bad)
elif a.cmd in ("mapinfo", "maprender", "mapplan", "new"):
    import mapcli; mapcli.run(a)
elif a.cmd == "video":
    import preview_video
    g, ents = R.parse_lit(a.file)[a.group]
    preview_video.render_video(g, [ents[i] for i in a.entry], a.out, a.seconds, speed=a.slow); print("video:", a.out)
elif a.cmd == "inspect":
    for gi, (g, ents) in enumerate(R.parse_lit(a.file)):
        print("=== Group %d (%d lights) ===" % (gi, len(ents))); print(R.emit([("main", g)] + [("entry", e) for e in ents], a.mode))
elif a.cmd == "build":
    g = main_from_args(a); fl = flash_from_args(a); rest = []
    if a.base:
        _, be = R.parse_lit(a.base)[0]; rest = [e for e in be if not (e[1] == 6 and e[0x1C] == 1)]
    R.write_lit(a.out, [(g, fl + rest)]); print("wrote", a.out, "lights:", len(fl) + len(rest))
elif a.cmd == "fromsop":
    g = R.parse_sop_main(open(a.files[0]).read()); es = [R.parse_sop_entry(open(f).read()) for f in a.files[1:]]
    R.write_lit(a.out, [(g, es)]); print("wrote", a.out)
