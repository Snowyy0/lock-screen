#!/usr/bin/env python3
"""Validates the exported watch assets and the clock formulas. Runs on any OS (stdlib only)."""
import json, math, os, struct, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
M = os.path.join(ROOT, "Assets", "Models")
fails = []
def check(cond, msg):
    print(("PASS  " if cond else "FAIL  ") + msg)
    if not cond: fails.append(msg)

meta = json.load(open(os.path.join(M, "watch.json")))
raw = open(os.path.join(M, "watch.bin"), "rb").read()
vc, ic, stride = meta["vertexCount"], meta["indexCount"], meta["vertexStride"]
check(len(raw) == vc * stride + ic * 4, "watch.bin size = vertices*32 + indices*4")
check(meta["indexByteOffset"] == vc * stride, "indexByteOffset consistent")
floats = struct.unpack("<%df" % (vc * 8), raw[:vc * stride])
check(all(math.isfinite(x) for x in floats), "all vertex floats finite")
idx = struct.unpack("<%dI" % ic, raw[vc * stride:])
parts = {p["name"]: p for p in meta["parts"]}
need = ["Background", "Dial", "OuterRing", "Numerals", "NumeralLume", "HourMarkers", "HourMarkerLume",
        "MinuteTrack", "HourHand", "MinuteHand", "SecondHand", "CenterPin"]
for n in need: check(n in parts, "part present: " + n)

def verts(p):
    base = p["vertexOffset"]
    return [floats[(base + i) * 8:(base + i) * 8 + 8] for i in range(p["vertexCount"])]
for p in parts.values():
    local = idx[p["indexOffset"]:p["indexOffset"] + p["indexCount"]]
    check(max(local) < p["vertexCount"] and p["indexCount"] % 3 == 0, "indices valid: " + p["name"])

# hands: pivot at the exact centre, rest pose points to 12 (+Y), nested lengths and layers
ext = {}
for n in ("HourHand", "MinuteHand", "SecondHand"):
    v = verts(parts[n]); ys = [a[1] for a in v]; xs = [a[0] for a in v]; zs = [a[2] for a in v]
    ext[n] = max(ys)
    check(abs(sum(xs) / len(xs)) < 0.02, n + " symmetric about the pivot axis (x≈0)")
    check(max(ys) > 0 and min(ys) < 0, n + " has a counter-weight tail behind the pivot")
    check(parts[n]["pivot"][:2] == [0.0, 0.0], n + " pivot xy = (0,0)")
    check(min(zs) > 0.03, n + " floats above the dial (z=%.3f..%.3f)" % (min(zs), max(zs)))
check(ext["HourHand"] < ext["MinuteHand"] and ext["SecondHand"] > 0.5, "hour < minute length, second hand present (%s)" % {k: round(v, 3) for k, v in ext.items()})
check(parts["HourHand"]["animation"] == "hour" and parts["MinuteHand"]["animation"] == "minute" and parts["SecondHand"]["animation"] == "second", "animation tags")
d = verts(parts["Dial"]); check(abs(max(math.hypot(a[0], a[1]) for a in d) - 1.02) < 0.01, "dial radius ≈ 1.02")

# clock formulas (mirror of ClockController.swift)
def angles(h, m, s):
    return ((h % 12) + m / 60 + s / 3600) * 30, (m + s / 60) * 6, s * 6
cases = {(0, 0, 0): (0, 0, 0), (12, 0, 0): (0, 0, 0), (3, 0, 0): (90, 0, 0), (6, 30, 0): (195, 180, 0),
         (9, 15, 30): (277.75, 93, 180), (23, 59, 59): (359.9916667, 359.9, 354)}
for k, e in cases.items():
    got = angles(*k)
    check(all(abs(a - b) < 1e-3 for a, b in zip(got, e)), "clock %s -> %s" % (k, tuple(round(x, 3) for x in got)))
print("\n%d failure(s)" % len(fails)); sys.exit(1 if fails else 0)
