# Fog presets (End is deliberately denser than the real game; see game_calibration.md)
Real fogged rooms: End min 33k, p25 104k, median 175k. Presets: silent_hill type5 -1024..15000 fog 150,150,148 | dense_white -512..10000 200,200,205 | night_blue -4096..40000 8,12,30 | dark_horror -4096..30000 10,6,6 | blood_red -2048..25000 70,8,8 | clear_day -4096..175000 150,170,190 (tev 2x).
`main --density light|medium|dense|heavy` -> absolute FogEnd 120000/60000/30000/15000. `main --like r10c_02` copies a real room's Main Light. Retone --fog-density multiplies the existing End (light 1.8, medium 1, dense .55, heavy .35).
Mirror fog: relit copies fog values to MirrorFog when you set fog; the real game mostly has MirrorFog type 0.
