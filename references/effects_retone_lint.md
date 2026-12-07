# Effects / Retone / Lint - basis
Effect recipes (all use documented fields): window_cold = Type 6 spot, RGB 150,175,220, r9000, i1.2, cone 35, dir (0.35,-0.75,0.55). moon = Type 5, RGB 60,75,120, i0.8, mask 1. sun_dusk = Type 5 RGB 255,150,90. neon = Type 2 red flicker 70. fluorescent = cool white flicker 22. tv = Type 2 r1800 cold blue flicker 45. spark = r1500 i1.5 flicker 95. alarm_red = Type 3 spot red, Spot Rotate (0,0.105,0) rad/tick = one turn in 60 ticks (2 s). emergency_pulse = red Type 2, Wave centre .5 range .5 1 Hz. Values are starting points, not measured.
Retone moods multiply scroll colour, blend fog colour toward a target, scale FogEnd, tint light colours and scale intensity. Group 0 only unless --group N.
Lint rules are listed in SKILL.md; thresholds (e.g. intensity > 10, flicker > 60, FogEnd < 1000) are heuristics from the original r21a.LIT, which only produces INFO.
Loaded-light limit: an object takes the first 8 covering lights in LIT order (Re4LitLighting).
