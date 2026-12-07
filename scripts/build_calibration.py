#!/usr/bin/env python3
"""build_calibration.py <folder with game *.LIT and *.ETS> -> assets/data/game_calibration.json + game_main_lights.json
Re-run when the user provides newer/other game LIT+ETS files."""
import glob, os, sys, struct, json, collections
import relit as R, etslights as E

def med(v): v = sorted(v); return v[len(v) // 2]
def pct(v, p): v = sorted(v); return v[min(len(v) - 1, int(len(v) * p))]

def main(folder, outdir):
    fl = lambda e, o: struct.unpack_from("<f", e, o)[0]
    rooms = collections.defaultdict(lambda: {"lit": [], "ets": []})
    for f in glob.glob(os.path.join(folder, "*")):
        b = os.path.basename(f)
        if b.upper().endswith(".LIT"): rooms[b.split("_")[0]]["lit"].append(f)
        elif b.upper().endswith(".ETS"): rooms[b.split("_")[0]]["ets"].append(f)
    mains = {}; fog = []; models = collections.defaultdict(list); fl_amounts = collections.Counter(); nlit = 0
    for room, d in rooms.items():
        idm = {}
        for f in d["ets"]:
            for l in E.parse_ets(f): idm.setdefault(l["ets_id"], set()).add(l["model"])
        for f in d["lit"]:
            g, ents = R.parse_lit(f)[0]; nlit += 1; mains[os.path.basename(f)[:-4]] = bytes(g).hex()
            if g[8]: fog.append(dict(file=os.path.basename(f), type=g[8], start=fl(g, 12), end=fl(g, 16), rgb=list(g[0x14:0x17]), scroll=list(g[0:3]), tev=g[0x40]))
            for e in ents:
                if e[0] != 7: continue
                if e[2] == 1 and e[1] == 2: fl_amounts[e[0x70]] += 1
                if e[0x1C] == 3:
                    ms = idm.get(struct.unpack_from("<H", e, 0x20)[0])
                    if ms and len(ms) == 1: models[next(iter(ms))].append(e)
    prof = {}
    for m, es in models.items():
        k = lambda e: dict(type=e[1], attr=e[2], mask=e[3], rgb=list(e[0x14:0x17]), radius=round(fl(e, 0x10)), intensity=round(fl(e, 0x18), 2),
                           flicker=e[0x70] if e[2] == 1 else 0, off=[round(x) for x in struct.unpack_from("<3f", e, 4)])
        rows = [k(e) for e in es]
        prof[str(m)] = dict(n=len(rows), median=dict(radius=med([r["radius"] for r in rows]), intensity=med([r["intensity"] for r in rows]),
                            offY=med([r["off"][1] for r in rows])),
                            top=[dict(count=c, **json.loads(s)) for s, c in collections.Counter(json.dumps({x: r[x] for x in ("type", "attr", "mask", "rgb", "radius", "intensity", "flicker")} | {"offY": r["off"][1]}, sort_keys=True) for r in
                                                                  [dict(r, radius=round(r["radius"], -2), intensity=round(r["intensity"], 1), off=[0, round(r["off"][1], -1), 0]) for r in rows]).most_common(8)])
    ends = [f["end"] for f in fog]
    cal = dict(files=nlit, fogged=len(fog), fog_end=dict(min=min(ends), p10=pct(ends, .1), p25=pct(ends, .25), median=med(ends), p75=pct(ends, .75)),
               fog_types=dict(collections.Counter(f["type"] for f in fog)), flicker_amounts=dict(fl_amounts.most_common(10)), ets_models=prof, fogs=fog)
    os.makedirs(outdir, exist_ok=True)
    json.dump(cal, open(os.path.join(outdir, "game_calibration.json"), "w"), indent=1)
    json.dump(mains, open(os.path.join(outdir, "game_main_lights.json"), "w"))
    print("rooms", len(rooms), "lit", nlit, "fogged", len(fog), "fog end", cal["fog_end"], "models", sorted(prof))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "data"))
