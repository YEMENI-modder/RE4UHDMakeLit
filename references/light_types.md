# Light types / attributes (game behaviour from Re4Lit/*.cs, decompiled bio4.exe 1.0.6)
Types: 0 constant | 1 linear | 2 quadratic | 3 spot (dir @2C, cutoff deg @38) | 4 custom (CA0-2 @38/3C/40, CK0-2 @44/48/4C) | 5 parallel (offset @2C, magnitude ~1e6) | 6 spot+quadratic (same params as 3; tutorial: larger range) | 7 local ambient (smooth @2C).
Radius 0 = reaches everything. Each object uses at most the first 8 lights (LIT order) that pass the tests. ModelReach 0x10 = lights room (scroll) objects.
Attributes (byte 2): 1 Flicker (signed byte @70 amount) | 2 Wave (floats @6C centre,@70 range,@74 speed Hz,@78 phase; colour*=sin(phase)*range+centre; phase += speed*2PI/30 per tick) | 3 Spot Rotate (floats @6C/70/74 radians per tick) | 4 Shadow (no movement) | 5 Path | 6 Fade (floats @6C start,@70 speed per tick, kept 0..1) | 7 Shine (rot @6C..74, speed @78..80, drives type 5).
Logic runs 30 ticks per second.
