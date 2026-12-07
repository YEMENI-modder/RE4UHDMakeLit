"""effects.py - ready-made light effects. Every effect is built from documented fields only (no guessed flags)."""
import relit as R

def _num(t, v): return float(v) if isinstance(v, (int, float)) else t[v]
def E(pos, ets, o, type_, rad, inten, rgb, **kw):
    r = rad * _num(R.SIZE, o.get("size", "normal")); i = inten * _num(R.STRENGTH, o.get("strength", "normal"))
    col = o.get("color") or rgb; mask = o.get("mask", kw.pop("mask", 0x57)); kw.pop("mask", None)
    return R.light(type_, pos, r, i, col, mask=mask, ets=ets, **kw)

def _window(pos, ets, o): return [E(pos, ets, o, 6, 9000, 1.2, (150, 175, 220), direction=o.get("dir") or (0.35, -0.75, 0.55), cutoff=35.0)]
def _moon(pos, ets, o): return [E(pos, ets, o, 5, 0, 0.8, (60, 75, 120), direction=o.get("dir") or (-0.4, 0.7, -0.3), mask=0x01)]
def _sun_dusk(pos, ets, o): return [E(pos, ets, o, 5, 0, 1.0, (255, 150, 90), direction=o.get("dir") or (0.8, 0.25, 0.5), mask=0x01)]
def _neon(pos, ets, o): return [E(pos, ets, o, 2, 3500, 0.9, (255, 40, 60), flicker=70)]
def _fluor(pos, ets, o): return [E(pos, ets, o, 2, 5500, 0.9, (215, 235, 225), flicker=22)]
def _tv(pos, ets, o): return [E(pos, ets, o, 2, 1800, 0.5, (170, 200, 255), flicker=45)]
def _spark(pos, ets, o): return [E(pos, ets, o, 2, 1500, 1.5, (210, 225, 255), flicker=95)]
def _alarm(pos, ets, o): return [E(pos, ets, o, 3, 9000, 1.5, (255, 25, 15), direction=o.get("dir") or (0, 0, 1), cutoff=30.0, rotate=(0.0, 0.105, 0.0))]
def _pulse(pos, ets, o): return [E(pos, ets, o, 2, 6000, 1.0, (255, 30, 30), wave=(0.5, 0.5, 1.0, 0.0))]

EFFECTS = {
 "window_cold":   (_window, "cold bluish light through a window (spot, no motion)"),
 "moon":          (_moon, "moonlight: parallel light, Leon only (mask 0x01 like the original sky lights); set --mask 0x57 to also light the room"),
 "sun_dusk":      (_sun_dusk, "low orange sun: parallel light, Leon only"),
 "neon":          (_neon, "broken neon sign: red point light, strong flicker"),
 "fluorescent":   (_fluor, "failing fluorescent tube: cool white, medium flicker"),
 "tv":            (_tv, "TV / monitor glow: small cold-blue point light, flicker"),
 "spark":         (_spark, "electric spark: tiny very bright bluish-white, extreme flicker"),
 "alarm_red":     (_alarm, "rotating red alarm beacon: spot + Spot Rotate (one turn ~2 s)"),
 "emergency_pulse": (_pulse, "slow red pulse (wave, 1 Hz)"),
}
def effect(name, pos=(0, 0, 0), ets=None, **o): return EFFECTS[name][0](pos, ets, o)
