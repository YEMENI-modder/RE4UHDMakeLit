#!/usr/bin/env python3
"""dev_synth_map.py <outdir> - writes a SYNTHETIC map (SMD + SMX + pack + ETS + LIT) in the real formats, for self-tests only.
Room 20 x 8 x 20 editor units (game units x100), 4 pillars (one BIN, 4 placements), a table, candle + lantern ETS models."""
import struct, os, sys, math
import numpy as np
from PIL import Image

def box(x0, y0, z0, x1, y1, z1, faces="all"):
    """triangle list (corner list) of an axis aligned box, outward normals. returns pos (n,3), nrm (n,3), uv (n,2)"""
    P, N, U = [], [], []
    def quad(a, b, c, d, n):
        for t in ((a, b, c), (a, c, d)):
            for v, uv in zip(t, ((0, 0), (1, 0), (1, 1)) if t[1] is b else ((0, 0), (1, 1), (0, 1))): P.append(v); N.append(n); U.append(uv)
    X = (x0, x1); Y = (y0, y1); Z = (z0, z1)
    quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, 1, 0)) if faces in ("all", "floor") else None     # bottom face drawn as 'floor' (normal up for rooms)
    return np.array(P, float), np.array(N, float), np.array(U, float)

def tri_quads(quads):
    P, N, U = [], [], []
    for q, n in quads:
        a, b, c, d = [np.array(v, float) for v in q]
        for tri, uv in (((a, b, c), ((0, 0), (1, 0), (1, 1))), ((a, c, d), ((0, 0), (1, 1), (0, 1)))):
            for v, t in zip(tri, uv): P.append(v); N.append(n); U.append(t)
    return np.array(P), np.array(N), np.array(U)

def room_quads(W, H, D):   # inside faces, normals point into the room
    return {
        "floor": [(((0, 0, 0), (0, 0, D), (W, 0, D), (W, 0, 0)), (0, 1, 0))],
        "walls": [(((0, 0, 0), (W, 0, 0), (W, H, 0), (0, H, 0)), (0, 0, 1)), (((W, 0, 0), (W, 0, D), (W, H, D), (W, H, 0)), (-1, 0, 0)),
                  (((W, 0, D), (0, 0, D), (0, H, D), (W, H, D)), (0, 0, -1)), (((0, 0, D), (0, 0, 0), (0, H, 0), (0, H, D)), (1, 0, 0))],
        "ceiling": [(((0, H, 0), (W, H, 0), (W, H, D), (0, H, D)), (0, -1, 0))],
    }

def box_quads(x0, y0, z0, x1, y1, z1):   # outward faces
    return [(((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)), (0, -1 + 2, 0)),      # top (normal up)
            (((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)), (0, 0, -1)), (((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 0, 0)),
            (((x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, y0, z1)), (0, 0, 1)), (((x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (x0, y0, z0)), (-1, 0, 0))]

def write_bin(groups, with_color=False):
    """groups: list of (diffuse_index, pos, nrm, uv). Layout like the real BIN (header 0x60, materials, vertex arrays)."""
    mats = b""; allp, alln, allu = [], [], []
    for di, p, n, u in groups:
        strips = struct.pack("<I", 1) + struct.pack("<HH", 5, len(p))
        mats += bytes(11) + bytes([0]) + bytes([di, 0, 0, 0]) + bytes(8) + struct.pack("<II", len(strips), 0) + strips
        # 24-byte material: 11 unk, flag, diffuse, bump, opacity, specular map ... (offsets 11=flag 12=diffuse) -> rebuild exactly
        allp.append(p); alln.append(n); allu.append(u)
    mats = b""
    for di, p, n, u in groups:
        m = bytearray(24); m[11] = 0; m[12] = di
        strips = struct.pack("<I", 1) + struct.pack("<HH", 5, len(p))
        mats += bytes(m) + struct.pack("<II", len(strips), 0) + strips
    P = np.concatenate(allp).astype("<f4"); Nn = np.concatenate(alln).astype("<f4"); U = np.concatenate(allu).astype("<f4")
    hdr_len = 0x60; mat_off = hdr_len; pos_off = mat_off + len(mats); pos_off += (-pos_off) % 16
    nrm_off = pos_off + P.nbytes; uv_off = nrm_off + Nn.nbytes; col_off = uv_off + U.nbytes
    h = struct.pack("<I", 0x60) + struct.pack("<5I", 0, 0x50, col_off if with_color else 0, uv_off, 0)
    h += struct.pack("<BBH", 0, 0, len(groups)) + struct.pack("<I", mat_off) + struct.pack("<HHI", 0, 0x4000 if with_color else 0, 2) + struct.pack("<BBH", 0, 0, 0)
    h += struct.pack("<3I", 0, pos_off, nrm_off) + struct.pack("<HHI", len(P), len(Nn), 0) + bytes(16)
    h = h + bytes(hdr_len - len(h))
    body = h + mats + bytes(pos_off - mat_off - len(mats) - hdr_len + hdr_len - 0) if False else h + mats + bytes(pos_off - (hdr_len + len(mats)))
    body += P.tobytes() + Nn.tobytes() + U.tobytes()
    if with_color: body += (np.tile(np.array([255, 255, 255, 255], "u1"), (len(P), 1))).tobytes()
    return body

def write_smd(path, lines, bins, tpl):
    """lines: list of (pos, ang, scale, bin_id, smx_id)  bins: list of bytes  tpl: list of (w, h, pack_id, tex_id)"""
    L = b""
    for pos, ang, sc, bid, smx in lines:
        L += struct.pack("<9f", *pos, *ang, *sc) + struct.pack("<HBB", bid, 0xFF, smx) + bytes(28) + struct.pack("<I", 0)
    off_bin = 16 + len(L); table = len(bins) * 4 + 4
    blob = b""; offs = []
    for b in bins:
        offs.append(table + len(blob)); blob += b + bytes((-len(b)) % 16)
    binsec = b"".join(struct.pack("<I", o) for o in offs) + struct.pack("<I", 0) + blob
    off_tpl = off_bin + len(binsec); off_tpl += (-off_tpl) % 16
    pad_bin = bytes(off_tpl - off_bin - len(binsec))
    # TPL: [u32 rel][...tpl data]
    rel = 16; t0 = off_tpl + rel
    n = len(tpl); start = 12; table_t = n * 8; imgs = b""; seconds = b""
    img_base = start + table_t; img_size = 36
    sec_base = img_base + n * img_size
    tdata = struct.pack("<III", 0x12345678, n, start)
    tdata += b"".join(struct.pack("<II", img_base + i * img_size, 0) for i in range(n))
    for i, (w, h, pid, tid) in enumerate(tpl):
        tdata += struct.pack("<HHII", w, h, 0, sec_base + i * 8) + struct.pack("<4I", 1, 1, 1, 1) + struct.pack("<f", 0.0) + bytes([0, 0, 0, 0])
    for (w, h, pid, tid) in tpl: tdata += struct.pack("<II", pid, tid)
    tpl_sec = struct.pack("<I", rel) + bytes(rel - 4) + tdata
    head = struct.pack("<HHIII", 0x0040, len(lines), off_bin, off_tpl, 0)
    open(path, "wb").write(head + L + binsec + pad_bin + tpl_sec)

def write_pack(path, pack_id, images):
    n = len(images); off = 8 + 4 * n; offs = []; blob = b""
    import io
    for im in images:
        bio = io.BytesIO(); im.save(bio, "TGA"); d = bio.getvalue()
        offs.append(off + len(blob)); blob += struct.pack("<IIII", len(d), 0xFFFFFFFF, pack_id, 0) + d
    open(path, "wb").write(struct.pack("<II", pack_id, n) + b"".join(struct.pack("<I", o) for o in offs) + blob)

def write_smx(path, entries):
    out = bytes([0x10, len(entries)]) + bytes(14)
    for sid, cull in entries:
        r = bytearray(144); r[0] = sid; r[3] = cull; r[12:15] = bytes([255, 255, 255]); out += bytes(r)
    open(path, "wb").write(out)

def make(outdir):
    os.makedirs(outdir, exist_ok=True)
    W, H, D = 2000, 800, 2000
    rq = room_quads(W, H, D)
    g_room = [(0, *tri_quads(rq["floor"])), (1, *tri_quads(rq["walls"] + rq["ceiling"]))]
    g_pillar = [(1, *tri_quads(box_quads(-50, 0, -50, 50, 800, 50)))]
    g_table = [(0, *tri_quads(box_quads(-100, 0, -60, 100, 80, 60)))]
    bins = [write_bin(g_room), write_bin(g_pillar), write_bin(g_table)]
    lines = [((0, 0, 0), (0, 0, 0), (1, 1, 1), 0, 0)]
    for i, (x, z) in enumerate(((300, 300), (1700, 300), (300, 1700), (1700, 1700))):
        lines.append(((x, 0, z), (0, 0.3 * i, 0), (1, 1, 1), 1, 1))
    lines.append(((1000, 0, 1000), (0, 0, 0), (1, 1, 1), 2, 0))
    write_smd(os.path.join(outdir, "rtest.SMD"), lines, bins, [(64, 64, 0x1234, 0), (64, 64, 0x1234, 1)])
    a = np.zeros((64, 64, 4), "u1"); a[..., 3] = 255
    for y in range(64):
        for x in range(64): a[y, x, :3] = (150, 140, 120) if ((x // 8 + y // 8) % 2) else (90, 80, 70)
    b = np.zeros((64, 64, 4), "u1"); b[..., 3] = 255
    for y in range(64):
        for x in range(64): b[y, x, :3] = (120, 60, 50) if ((y // 8) % 2 or (x + (y // 8) * 4) % 16 < 1) else (150, 90, 70)
    write_pack(os.path.join(outdir, "rtest.pack"), 0x1234, [Image.fromarray(a), Image.fromarray(b)])
    write_smx(os.path.join(outdir, "rtest.SMX"), [(0, 0), (1, 0)])
    # ETS (UHD): header = u32 count + 12 zero bytes, lines 40 bytes, padded with 0xCD
    ets = [(0x10, 0, (950, 80, 1000)), (0x10, 1, (1050, 80, 1000)), (0x0A, 2, (1000, 700, 1000)), (0x14, 3, (100, 250, 1000))]
    body = struct.pack("<I", len(ets)) + bytes(12)
    for m, i, p in ets: body += struct.pack("<HH", m, i) + struct.pack("<3f", 1, 1, 1) + struct.pack("<3f", 0, 0, 0) + struct.pack("<3f", *p) + bytes(0)
    body += bytes(0)
    body += b"\xcd" * ((-len(body)) % 16)
    open(os.path.join(outdir, "rtest_11.ETS"), "wb").write(body)
    return outdir

if __name__ == "__main__":
    print(make(sys.argv[1] if len(sys.argv) > 1 else "/tmp/synth"))
