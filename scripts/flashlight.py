"""flashlight.py - Leon flashlight rules, checker and auto-fix.
Rules (found by the user in-game, UHD):
  R1 position X,Y,Z must all be 0           (otherwise there is NO flashlight)
  R2 direction must be (0,0,1): Z = 1       (Z = 0 / zero vector -> no flashlight; X,Y expected 0)
  R3 Parent must be 1 (Leon)
  R4 Part number: 0 = head, 4 = waist       (flashlight "comes from below" -> use 0)
The flashlight can sit at ANY index, but ONLY group 0 counts: if it is not in group 0 there is no flashlight.
Light Mask bits (user-tested): 0x01 Leon, 0x02 enemies, 0x10 stage+ETM+3D effects, 0x20 ITM models, 0x40 Ashley,
0x04/0x08 unknown, 0x80 same as 0."""
import struct, math
import relit as R

def _f(e, o): return struct.unpack_from("<f", e, o)[0]

def candidates(ents):
    """Entries that are, or are meant to be, Leon's flashlight (at ANY index of the group). A BROKEN flashlight must still be found, so Parent/position/direction are not required:
      - Parent 1, type 3/6, sitting at 0,0,0 (offset fill spots attached to Leon are normal in the original game)
      - type 6 with a long range (>= 20000) that is either narrow (<= 45 deg) or attached to Leon"""
    out = []
    for i, e in enumerate(ents):
        if e[0] != 7 or e[1] not in (3, 6): continue
        pos = struct.unpack_from("<3f", e, 4)
        if e[0x1C] == 1 and pos == (0.0, 0.0, 0.0): out.append(i)
        elif e[1] == 6 and _f(e, 0x10) >= 20000 and (_f(e, 0x38) <= 45 or e[0x1C] == 1): out.append(i)
    return out

def check(e, first=None):   # `first` is ignored: the flashlight can be at ANY index of group 0
    """-> list of (level, rule, message, fix). level ERROR = the flashlight will not work."""
    r = []
    pos = struct.unpack_from("<3f", e, 4); dv = struct.unpack_from("<3f", e, 0x2C)
    if any(x != 0.0 for x in pos): r.append(("ERROR", "R1 position", "position is (%g, %g, %g); it must be 0,0,0 or there is no flashlight" % pos, "set position 0,0,0"))
    if dv == (0.0, 0.0, 0.0) or dv[2] == 0.0: r.append(("ERROR", "R2 direction", "direction is (%g, %g, %g); Z must be 1 or there is no flashlight" % dv, "set direction 0,0,1"))
    elif dv != (0.0, 0.0, 1.0): r.append(("WARN", "R2 direction", "direction is (%g, %g, %g); the working value is 0,0,1 (X and Y expected 0; tilted values are untested)" % dv, "set direction 0,0,1"))
    if e[0x1C] != 1: r.append(("ERROR", "R3 parent", "Parent is %d; it must be 1 (Leon)" % e[0x1C], "set Parent 1"))
    part = struct.unpack_from("<H", e, 0x22)[0]
    if part == 4: r.append(("INFO", "R4 part", "Part number 4 = the light comes from the WAIST (use 0 for the head)", None))
    elif part == 0: r.append(("INFO", "R4 part", "Part number 0 = the light comes from the HEAD", None))
    else: r.append(("WARN", "R4 part", "Part number %d is not a known value (0 head, 4 waist)" % part, "set Part 0 or 4"))
    if e[1] != 6: r.append(("INFO", "type", "Type %d; the reference flashlight uses Type 6 (spot + quadratic)" % e[1], None))
    if e[0] != 7: r.append(("ERROR", "active", "Active byte is %d (must be 7 = on)" % e[0], "set Active 7"))
    m = e[3]
    if (m & 0x73) == 0: r.append(("ERROR", "mask", "ModelReach 0x%02X lights nothing" % m, "set mask 0x73"))
    else:
        r.append(("INFO", "mask", "lights: " + R.mask_words(m), None))
        if not m & 0x10: r.append(("WARN", "mask", "stage/ETM/3D effects (0x10) not included: the flashlight will not light the room", None))
    c, rad, inten = _f(e, 0x38), _f(e, 0x10), _f(e, 0x18)
    if not (0 < c <= 180): r.append(("ERROR", "cone", "cone angle %g deg is invalid (0..180]" % c, None))
    if rad <= 0: r.append(("ERROR", "range", "radius %g <= 0" % rad, None))
    if inten <= 0: r.append(("ERROR", "intensity", "intensity %g <= 0" % inten, None))
    pid = struct.unpack_from("<H", e, 0x20)[0]
    if pid: r.append(("INFO", "parent id", "ParentID %d (the working reference uses 0)" % pid, None))
    return r

def fix(e, origin=None):
    """Apply R1-R3 (+ Part when origin is given). Returns (new entry, list of what changed)."""
    e = bytearray(e); ch = []
    if any(x != 0.0 for x in struct.unpack_from("<3f", e, 4)): struct.pack_into("<3f", e, 4, 0, 0, 0); ch.append("position -> 0,0,0")
    if struct.unpack_from("<3f", e, 0x2C) != (0.0, 0.0, 1.0): struct.pack_into("<3f", e, 0x2C, 0, 0, 1); ch.append("direction -> 0,0,1")
    if e[0x1C] != 1: e[0x1C] = 1; ch.append("Parent -> 1")
    if e[0] != 7: e[0] = 7; ch.append("Active -> 7")
    if (e[3] & 0x73) == 0: e[3] = 0x73; ch.append("mask -> 0x73")
    if origin is not None:
        part = R.ORIGIN[origin] if isinstance(origin, str) else int(origin)
        if struct.unpack_from("<H", e, 0x22)[0] != part: struct.pack_into("<H", e, 0x22, part); ch.append("Part number -> %d (%s)" % (part, origin))
    return e, ch
