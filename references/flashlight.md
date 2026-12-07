# Leon flashlight - rules found by the user in-game (UHD)
A Leon flashlight is a Light Entry Type 6 (spot + quadratic) attached to Leon. It ONLY works when ALL of these hold:
1. **Position X,Y,Z = 0,0,0** (bytes 0x04..0x0F). Any other value -> no flashlight at all.
2. **Direction Z = 1** (floats @0x2C/0x30/0x34 = 0, 0, 1). Z = 0 (or a zero vector) -> no flashlight. X and Y are expected to be 0. (Slightly tilted directions, like the 0.125/-0.03/0.89 in the user's r103 file, are untested.)
3. **Parent = 1** (byte 0x1C).
4. **Part number** (u16 @0x22) chooses the origin of the light: **0 = head, 4 = waist**. Fix for "the light comes from below / the waist": set Part number 0.
The flashlight can be at ANY entry index; it only has to be in GROUP 0 (mods keep just group 0; anything in other groups is ignored). Putting it near the front is sensible because an object only takes the first 8 covering lights in LIT order (not verified that this matters for the flashlight).
Other fields of the working reference (the flashlight entry of the user's 0000.LIT, which he happens to keep at index 0): Active 7, Type 6, SubType 0, mask 0x73, radius 40000, colour FFFFFF, intensity 20.5, Parent ID 0, Sub 0, priority 3, cone 15 deg, edge 4096.
Tutorial note: cone 20 deg is tiny, 90 normal, 180 huge; keep direction values within +-1.
Note: the ORIGINAL game has no flashlight; its Parent-1 spots (radius 7000-23000, offsets from Leon) are fill lights.

## Tools
- `make_lit.py flash --entries single|multi --range --width --power --color [--origin head|waist] [--affects leon,enemies,stage,items,ashley]` always satisfies rules 1-3.
- `make_lit.py flashcheck file.LIT [--entry N]` lists each rule as ERROR / WARN / INFO (ERROR = will not work). It also finds a BROKEN flashlight (a narrow long-range type 6, or a Parent-1 spot at 0,0,0 / pointing forward) even when Parent/position/direction are wrong.
- `make_lit.py flashfix file.LIT --out new.LIT [--origin head|waist] [--entry N]` fixes rules 1-3 (and Part if --origin given), keeps everything else.
- `lint` runs the same check on every flashlight candidate in group 0 (reported as WARN "if this is Leon's flashlight"), and says when flashlight-like lights are only in other groups (no effect) or when none is found in group 0.
- Typical user complaints -> answer: "no flashlight at all" -> run flashcheck (position / direction / parent); "light comes from the waist" -> `--origin head` or Part number 0; "doesn't light the room/enemies/Ashley" -> mask (below).

## Light Mask (ModelReach, byte 0x03) - user-tested table
bits: 0x01 Leon | 0x02 enemies | 0x04 ? | 0x08 ? | 0x10 Stage + ETM + 3D effects (SEE) | 0x20 ITM models (items) | 0x40 Ashley | 0x80 same as without it (bit 7 ignored: 80=00, 90=10, A0=20, B0=30, C0=40, D0=50, E0=60, F0=70).
Examples: 00 nothing; 01 Leon; 02 enemies; 03 Leon+enemies; 10 SEE; 11 SEE+Leon; 13 SEE+Leon+enemies; 20 ITM; 30 SEE+ITM; 33 SEE+ITM+Leon+enemies; 40 Ashley; 43 Ashley+Leon+enemies; 50 SEE+Ashley; 53 SEE+Ashley+Leon+enemies; 60 ITM+Ashley; 70 SEE+ITM+Ashley; 73 everything (SEE+ITM+Ashley+Leon+enemies). Bits 0x04 and 0x08 do nothing known (05 = 01, 0C = 08 ...).
Python: `relit.mask("leon","enemies","stage")`, `relit.mask_words(0x53)`.
Multi mode masks: 0x30 (stage+ETM+3D effects+ITM), 0x42 (Ashley+enemies), 0x01 (Leon).
