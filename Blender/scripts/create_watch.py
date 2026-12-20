"""
Builds the complete luxury-watch scene in Blender and exports every asset the
macOS screensaver needs.

Run headless:
    blender -b -P Blender/scripts/create_watch.py -- [--no-render] [--no-export-extra]

Units: dial radius = 1.0.  The watch faces +Z (camera looks down -Z), 12 o'clock = +Y.
All hands rest pointing at 12 and are parented to WatchRoot with their pivot on the Z axis.

Outputs
  Blender/WatchScene.blend
  Blender/exports/LuxuryWatch.{fbx,glb,usdz}      (best effort, per exporter availability)
  Assets/Models/watch.json + watch.bin             (what the Metal renderer loads)
  Assets/Textures/leather_*.png                    (via leather_textures.py)
  Blender/exports/preview.png                      (Cycles preview render)

Everything is original geometry: no fonts, no trademarked logos. The dial print
"AURELIA" is a fictional brand.
"""
import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

TEX_DIR = os.path.join(ROOT, "Assets", "Textures")
MODEL_DIR = os.path.join(ROOT, "Assets", "Models")
EXPORT_DIR = os.path.join(ROOT, "Blender", "exports")
for d in (TEX_DIR, MODEL_DIR, EXPORT_DIR):
    os.makedirs(d, exist_ok=True)

LEATHER_TILE = 3.4      # world units covered by one leather texture tile
LEATHER_Z = -0.30       # leather surface height (case bottom rests on it)
HAND_Z = {"HourHand": 0.040, "MinuteHand": 0.075, "SecondHand": 0.110,
          "HourHandLume": 0.040, "MinuteHandLume": 0.075, "SecondHandLume": 0.110}

# --------------------------------------------------------------------------- utils


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
    return (*lin, 1.0)


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def make_material(name, color, metallic, roughness, extra=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = roughness
    for k, v in (extra or {}).items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    return m


def make_materials():
    mats = {}
    mats["steel"] = make_material("PolishedSteel", "#E4E6E8", 1.0, 0.11)   # silver aluminium
    mats["dial"] = make_material("WhiteDial", "#FFFFFF", 0.0, 0.6,
                                 {"Specular IOR Level": 0.2, "Emission Strength": 0.40, "Emission Color": (1, 1, 1, 1)})
    mats["ink"] = make_material("DialInk", "#0B0B0D", 0.0, 0.35)
    mats["bluesteel"] = make_material("TemperedBlueSteel", "#1B4FA3", 1.0, 0.20)
    mats["lume"] = make_material("AppliedLume", "#FFFFFF", 0.0, 0.45,
                                 {"Emission Strength": 0.12, "Emission Color": (1, 1, 1, 1)})

    # plain white studio background (matches the reference image)
    mats["leather"] = make_material("PaperWhite", "#FFFFFF", 0.0, 1.0,
                                    {"Emission Strength": 0.85, "Emission Color": (1, 1, 1, 1)})
    return mats


def finish_mesh(bm, name, mat, parent, location=(0, 0, 0), sharp_deg=32, bevel=0.0):
    """Recalc normals, optionally bevel every edge, mark hard edges by angle, make object."""
    if bevel > 0:
        try:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=4, profile=0.6, affect="EDGES", clamp_overlap=True)
        except Exception as e:  # overlapping prisms can upset the bevel; fall back to sharp edges
            print("bevel skipped for", name, e)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lim = math.radians(sharp_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < lim
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    ob.location = location
    ob.parent = parent
    return ob


def lathe(profile, seg=160, flute=0.0):
    """Revolve (r, z) profile (closed loop) about Z. Returns bmesh."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            v = bm.verts.new((0, 0, z))
            rings.append([v] * seg)
        else:
            ring = []
            for i in range(seg):
                a = 2 * math.pi * i / seg
                rr = r * (1 + flute * (1 if i % 2 == 0 else 0))
                ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
            rings.append(ring)
    n = len(profile)
    for k in range(n):
        a, b = rings[k], rings[(k + 1) % n]
        for i in range(seg):
            j = (i + 1) % seg
            vs = []
            for v in (a[i], a[j], b[j], b[i]):
                if v not in vs:
                    vs.append(v)
            if len(vs) >= 3:
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
    return bm


def add_prism(bm, poly, z0, z1):
    """Extrude a convex 2D polygon [(x,y)...] between z0 and z1."""
    lo = [bm.verts.new((x, y, z0)) for x, y in poly]
    hi = [bm.verts.new((x, y, z1)) for x, y in poly]
    n = len(poly)
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))


def stroke(p0, p1, w):
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# --------------------------------------------------------------------------- dial furniture
# Layout follows the supplied reference: white dial, applied 3-6-9 numerals, triangle at 12,
# baton indices, bold 5-minute ticks, silver hands with lume inlays. All geometry is original.
NUM_R = 0.745          # numeral / marker centre radius
NUM_H = 0.19
STROKE_W = 0.044


def arc_pts(cx, cy, r, a0, a1, n=16):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def add_ribbon(bm, pts, w, z0, z1, closed=False):
    """Extruded constant-width ribbon along a polyline: one clean closed solid, no overlaps."""
    n = len(pts)
    L, R = [], []
    for i in range(n):
        a_ = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        b_ = pts[(i + 1) % n] if (closed or i < n - 1) else pts[i]
        tx, ty = b_[0] - a_[0], b_[1] - a_[1]
        d = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / d * w / 2, tx / d * w / 2
        L.append((pts[i][0] + nx, pts[i][1] + ny))
        R.append((pts[i][0] - nx, pts[i][1] - ny))
    Lb = [bm.verts.new((x, y, z0)) for x, y in L]; Rb = [bm.verts.new((x, y, z0)) for x, y in R]
    Lt = [bm.verts.new((x, y, z1)) for x, y in L]; Rt = [bm.verts.new((x, y, z1)) for x, y in R]
    segs = n if closed else n - 1
    for i in range(segs):
        j = (i + 1) % n
        bm.faces.new((Lt[i], Lt[j], Rt[j], Rt[i]))
        bm.faces.new((Rb[i], Rb[j], Lb[j], Lb[i]))
        bm.faces.new((Lb[i], Lb[j], Lt[j], Lt[i]))
        bm.faces.new((Rt[i], Rt[j], Rb[j], Rb[i]))
    if not closed:
        bm.faces.new((Lb[0], Rb[0], Rt[0], Lt[0]))
        bm.faces.new((Rb[-1], Lb[-1], Lt[-1], Rt[-1]))


def chaikin(pts, closed=False, it=2):
    for _ in range(it):
        out = []
        n = len(pts)
        rng = range(n) if closed else range(n - 1)
        if not closed:
            out.append(pts[0])
        for i in rng:
            p, q = pts[i], pts[(i + 1) % n]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        if not closed:
            out.append(pts[-1])
        pts = out
    return pts


def digit_curves(d):
    """Centre-lines (pts, closed) for the wide, bold, squarish 3 / 6 / 9 of the reference.
    Box: x in [-0.105, 0.105], y in [0, NUM_H]; stroke width STROKE_W."""
    sgn = lambda v: 1.0 if v >= 0 else -1.0
    loop = [(0.078 * sgn(math.cos(t)) * abs(math.cos(t)) ** (2 / 3.2),
             0.123 + 0.040 * sgn(math.sin(t)) * abs(math.sin(t)) ** (2 / 3.2))
            for t in [2 * math.pi * i / 40 for i in range(40)]]
    nine = [(loop, True),
            (chaikin([(0.078, 0.123), (0.084, 0.070), (0.056, 0.030), (0.0, 0.022), (-0.064, 0.034)]), False)]
    if d == 9:
        return nine
    if d == 6:
        return [([(-x, NUM_H - y) for x, y in pts], cl) for pts, cl in nine]
    three = chaikin([(-0.068, 0.162), (0.0, 0.170), (0.060, 0.146), (0.066, 0.118), (0.022, 0.104),
                     (-0.010, 0.101), (0.032, 0.094), (0.080, 0.070), (0.084, 0.040), (0.0, 0.022), (-0.070, 0.040)], False, 2)
    return [(three, False)]       # one continuous stroke: no overlapping shells


def shrink(poly, k):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in poly]


def place(poly, cx, cy, rot=0.0):
    c, s_ = math.cos(rot), math.sin(rot)
    return [(c * x - s_ * y + cx, s_ * x + c * y + cy) for x, y in poly]


def ring_polys(cx, cy, r_out, r_in, n=28):
    out = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        out.append([(cx + r_out * math.cos(a0), cy + r_out * math.sin(a0)),
                    (cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)),
                    (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)),
                    (cx + r_in * math.cos(a0), cy + r_in * math.sin(a0))])
    return out


def disc_poly(cx, cy, r, n=20):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def numeral_curves():
    """list of (pts, closed) for 3-6-9, already positioned on the dial."""
    out = []
    for d, (cx, cy) in ((3, (NUM_R, 0)), (6, (0, -NUM_R + 0.01)), (9, (-NUM_R, 0))):
        for pts, cl in digit_curves(d):
            out.append(([(x + cx, y + cy - NUM_H / 2) for x, y in pts], cl))
    return out


def marker_shapes():
    """triangle at 12 and radial batons at 1,2,4,5,7,8,10,11 (reference proportions)."""
    steel, lume = [], []
    tri = [(-0.108, 0.85), (0.108, 0.85), (0.0, 0.59)]
    steel.append(tri)
    lume.append([(-0.082, 0.828), (0.082, 0.828), (0.0, 0.655)])
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        th = math.radians(90 - h * 30)
        cx, cy = 0.735 * math.cos(th), 0.735 * math.sin(th)
        rot = th - math.pi / 2
        steel.append(place(rect(-0.037, -0.130, 0.037, 0.130), cx, cy, rot))
        lume.append(place(rect(-0.024, -0.117, 0.024, 0.117), cx, cy, rot))
    return steel, lume


# --------------------------------------------------------------------------- hands (silver, lume inlay)
def hand_shapes(name):
    """returns (steel_polys, lume_polys) in local XY; +Y = toward 12 at rest (reference proportions)."""
    steel, lume, ribbons = [], [], []
    if name == "HourHand":      # Mercedes: tapered stem, thin open ring with 3 spokes, short pointer
        steel.append([(-0.036, -0.12), (0.036, -0.12), (0.027, 0.22), (-0.027, 0.22)])
        ribbons.append(([(0.092 * math.cos(2 * math.pi * i / 48), 0.29 + 0.092 * math.sin(2 * math.pi * i / 48)) for i in range(48)], True, 0.017))
        for ang in (90, 210, 330):
            t = math.radians(ang)
            steel.append(stroke((0, 0.29), (0.090 * math.cos(t), 0.29 + 0.090 * math.sin(t)), 0.016))
        ptr = [(-0.030, 0.385), (0.030, 0.385), (0.0, 0.50)]
        steel.append(ptr)
        lume.append(shrink(ptr, 0.5))
    elif name == "MinuteHand":  # narrow steel shaft, wider lume section near the tip
        steel.append(rect(-0.026, -0.14, 0.026, 0.46))
        tip = [(-0.040, 0.40), (0.040, 0.40), (0.040, 0.78), (0.0, 0.86), (-0.040, 0.78)]
        steel.append(tip)
        lume.append([(-0.024, 0.43), (0.024, 0.43), (0.024, 0.755), (0.0, 0.815), (-0.024, 0.755)])
    else:                       # second: thin needle, lume lollipop near the tip, short flared tail
        steel.append(rect(-0.0035, -0.17, 0.0035, 0.64))
        ribbons.append(([(0.038 * math.cos(2 * math.pi * i / 40), 0.55 + 0.038 * math.sin(2 * math.pi * i / 40)) for i in range(40)], True, 0.016))
        steel.append(rect(-0.011, -0.24, 0.011, -0.15))
        lume.append(disc_poly(0, 0.55, 0.030, 24))
    return steel, lume, ribbons


# --------------------------------------------------------------------------- scene build

def build():
    clear_scene()
    mats = make_materials()
    root = bpy.data.objects.new("WatchRoot", None)
    root.empty_display_type = "PLAIN_AXES"
    bpy.context.scene.collection.objects.link(root)
    parts = {}

    # ---- case (with crown) ----
    case_profile = [(0, -0.30), (1.30, -0.30), (1.38, -0.22), (1.38, -0.04), (1.34, -0.005), (0, -0.005)]
    bm = lathe(case_profile, 192)
    crown = lathe([(0, 1.36), (0.07, 1.36), (0.10, 1.40), (0.10, 1.55), (0.07, 1.585), (0, 1.585)], 48, flute=0.05)
    rot = Matrix.Rotation(math.radians(90), 4, "Y")      # crown axis -> +X
    bmesh.ops.transform(crown, matrix=Matrix.Translation((0, 0, -0.14)) @ rot, verts=crown.verts)
    tmp = bpy.data.meshes.new("tmp")
    crown.to_mesh(tmp)
    crown.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
    parts["WatchCase"] = finish_mesh(bm, "WatchCase", mats["steel"], root)

    # ---- bezel: concentric stepped rings ----
    bez = [(1.02, 0.0), (1.02, 0.085), (1.05, 0.112), (1.09, 0.112), (1.105, 0.128), (1.17, 0.128),
           (1.185, 0.112), (1.215, 0.112), (1.235, 0.100), (1.30, 0.100), (1.33, 0.072), (1.335, 0.03),
           (1.32, 0.0)]
    parts["Bezel"] = finish_mesh(lathe(bez, 256), "Bezel", mats["steel"], root, sharp_deg=28)

    # ---- dial ----
    parts["Dial"] = finish_mesh(lathe([(0, -0.004), (1.02, -0.004), (1.02, 0.0), (0, 0.0)], 192),
                                "Dial", mats["dial"], root)

    # ---- outer ring: slim polished flange at the dial edge ----
    parts["OuterRing"] = finish_mesh(lathe([(0.995, 0.0), (0.995, 0.0006), (1.02, 0.0006), (1.02, 0.0)], 192),
                                     "OuterRing", mats["dial"], root)

    # ---- minute track: thin ticks, bold 5-minute ticks (reference style) ----
    bm = bmesh.new()
    for m in range(60):
        major = m % 5 == 0
        w = 0.021 if major else 0.007
        r0 = 0.905 if major else 0.925
        r1 = 0.975
        a = math.radians(90 - m * 6)
        c, s = math.cos(a), math.sin(a)
        poly = [(c * r - s * dx, s * r + c * dx) for r, dx in ((r0, -w / 2), (r1, -w / 2), (r1, w / 2), (r0, w / 2))]
        add_prism(bm, poly, 0.0, 0.003)
    parts["MinuteTrack"] = finish_mesh(bm, "MinuteTrack", mats["ink"], root, sharp_deg=60)

    # ---- applied 3-6-9 numerals (steel) + lume inlay ----
    bm = bmesh.new()
    for pts, cl in numeral_curves():
        add_ribbon(bm, pts, STROKE_W, 0.0, 0.026, cl)
    parts["Numerals"] = finish_mesh(bm, "Numerals", mats["steel"], root, sharp_deg=50, bevel=0.0065)
    bm = bmesh.new()
    for pts, cl in numeral_curves():
        add_ribbon(bm, pts, STROKE_W * 0.5, 0.026, 0.0295, cl)
    parts["NumeralLume"] = finish_mesh(bm, "NumeralLume", mats["lume"], root, sharp_deg=50, bevel=0.0018)

    # ---- triangle + baton indices (HourMarkers) ----
    st, lu = marker_shapes()
    bm = bmesh.new()
    for poly in st:
        add_prism(bm, poly, 0.0, 0.026)
    parts["HourMarkers"] = finish_mesh(bm, "HourMarkers", mats["steel"], root, sharp_deg=60, bevel=0.0065)
    bm = bmesh.new()
    for poly in lu:
        add_prism(bm, poly, 0.026, 0.0295)
    parts["HourMarkerLume"] = finish_mesh(bm, "HourMarkerLume", mats["lume"], root, sharp_deg=60, bevel=0.002)

    # ---- dial print (original brand) ----
    parts["DialPrint"] = make_dial_print(mats["ink"], root)

    # ---- hands (steel body + lume inlay objects, same pivot/layer) ----
    for name in ("HourHand", "MinuteHand", "SecondHand"):
        st, lu, rb = hand_shapes(name)
        bm = bmesh.new()
        for i, poly in enumerate(st):
            add_prism(bm, poly, 0.0, 0.022 - 0.0004 * (i % 3))     # avoid coplanar tops where pieces overlap
        for pts, cl, w in rb:
            add_ribbon(bm, pts, w, 0.0, 0.0215, cl)
        parts[name] = finish_mesh(bm, name, mats["steel"], root, location=(0, 0, HAND_Z[name]), sharp_deg=25, bevel={"HourHand": 0.0045, "MinuteHand": 0.0055, "SecondHand": 0.0018}[name])
        bm = bmesh.new()
        for poly in lu:
            add_prism(bm, poly, 0.022, 0.0252)
        parts[name + "Lume"] = finish_mesh(bm, name + "Lume", mats["lume"], root,
                                           location=(0, 0, HAND_Z[name]), sharp_deg=25, bevel=0.0015)
    # ---- centre pin ----
    pin = [(0, 0.0), (0.050, 0.0), (0.050, 0.130), (0.040, 0.145), (0.018, 0.156), (0, 0.158)]
    parts["CenterPin"] = finish_mesh(lathe(pin, 64), "CenterPin", mats["steel"], root)

    # ---- leather background ----
    bm = bmesh.new()
    half = 12.0
    vs = [bm.verts.new((x, y, LEATHER_Z)) for x, y in ((-half, -half), (half, -half), (half, half), (-half, half))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, v in zip(f.loops, vs):
        loop[uv].uv = (v.co.x / LEATHER_TILE, v.co.y / LEATHER_TILE)
    me = bpy.data.meshes.new("Background")
    bm.to_mesh(me); bm.free()
    bg = bpy.data.objects.new("Background", me)
    bpy.context.scene.collection.objects.link(bg)
    me.materials.append(mats["leather"])
    me.polygons.foreach_set("use_smooth", [True])
    parts["Background"] = bg
    return root, parts, mats


def make_dial_print(mat, parent):
    bm = bmesh.new()
    for text, y, size in (("WATCH", 0.335, 0.098), ("AUTOMATIC", 0.262, 0.044), ("EXPEDITION", -0.335, 0.066), ("AUTOMATIC MOVEMENT", -0.410, 0.036), ("EDITION ONE", -0.455, 0.036)):
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.extrude = 0.0015
        cu.bevel_depth = 0.0012 if size > 0.05 else 0.0006
        cu.space_character = 1.0 + (0.25 if size < 0.05 else 0.1)
        ob = bpy.data.objects.new("txt", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(Matrix.Translation((0, y, 0.0015)))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    return finish_mesh(bm, "DialPrint", mat, parent, sharp_deg=60)


# --------------------------------------------------------------------------- preview scene

def setup_preview(parts):
    sc = bpy.context.scene
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.lens_unit = "FOV"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(20)
    cam.location = (0, 0, 7.3)       # dial fills ~79% of frame height, like the reference
    sc.collection.objects.link(cam)
    sc.camera = cam
    for nm, loc, size, e in (("Key", (-5, 5, 6.5), 4.0, 550), ("Fill", (6, -2, 5), 5.0, 150),
                              ("Rim", (3, 6, 3.0), 2.0, 300)):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size, size * 0.6
        ld.energy = e
        lo = bpy.data.objects.new(nm, ld)
        lo.location = loc
        d = Vector((0, 0, 0)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    nt = w.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in list(nt.nodes):
        if n.type == "BACKGROUND":
            nt.nodes.remove(n)
    white = nt.nodes.new("ShaderNodeBackground"); white.inputs["Color"].default_value = (1, 1, 1, 1)
    white.inputs["Strength"].default_value = 1.0
    grey = nt.nodes.new("ShaderNodeBackground"); grey.inputs["Color"].default_value = (0.20, 0.21, 0.23, 1)
    grey.inputs["Strength"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ma = nt.nodes.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = 0.55; ma.inputs[2].default_value = 0.5
    nt.links.new(sep.outputs["X"], ma.inputs[0])
    mb = nt.nodes.new("ShaderNodeMath"); mb.operation = "MULTIPLY_ADD"
    mb.inputs[1].default_value = 0.35
    nt.links.new(sep.outputs["Y"], mb.inputs[0]); nt.links.new(ma.outputs["Value"], mb.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.15, (0.03, 0.03, 0.035, 1)
    cr.elements[1].position, cr.elements[1].color = 0.95, (0.10, 0.10, 0.11, 1)
    e = cr.elements.new(0.42); e.color = (0.10, 0.10, 0.11, 1)
    e = cr.elements.new(0.50); e.color = (0.22, 0.23, 0.25, 1)
    e = cr.elements.new(0.62); e.color = (1.0, 1.0, 1.0, 1)
    e = cr.elements.new(0.78); e.color = (0.06, 0.06, 0.07, 1)
    nt.links.new(mb.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], grey.inputs["Color"])
    grey.inputs["Strength"].default_value = 1.3
    nt.links.new(grey.outputs["Background"], mix.inputs[1])      # reflections / lighting: studio gradient
    nt.links.new(white.outputs["Background"], mix.inputs[2])     # what the camera sees: pure white
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    sc.world = w
    try:
        sc.render.engine = "CYCLES"
    except TypeError:
        pass
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    for nm, deg in (("HourHand", 10 * 30 + 10 * 0.5), ("MinuteHand", 10 * 6 + 35 * 0.1), ("SecondHand", 35 * 6)):
        for suffix in ("", "Lume"):
            parts[nm + suffix].rotation_euler.z = -math.radians(deg)   # preview pose only; export used rest pose
    sc.render.filepath = os.path.join(EXPORT_DIR, "preview.png")
    sc.view_settings.view_transform = "Standard"


# --------------------------------------------------------------------------- Metal mesh export
MAT_ID = {"steel": 0, "dial": 1, "ink": 2, "bluesteel": 3, "leather": 4, "lume": 5}
ANIM = {"HourHand": "hour", "MinuteHand": "minute", "SecondHand": "second",
        "HourHandLume": "hour", "MinuteHandLume": "minute", "SecondHandLume": "second"}
ORDER = ["Background", "Dial", "OuterRing", "MinuteTrack", "Numerals", "NumeralLume",
         "DialPrint", "HourMarkers", "HourMarkerLume", "HourHand", "HourHandLume", "MinuteHand", "MinuteHandLume",
         "SecondHand", "SecondHandLume", "CenterPin"]


def export_metal(parts):
    dg = bpy.context.evaluated_depsgraph_get()
    verts_bin, idx_bin, meta_parts = bytearray(), bytearray(), []
    vtotal = itotal = 0
    for name in ORDER:
        ob = parts[name]
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(ob.matrix_world)           # bake world transform at rest pose
        me.calc_loop_triangles()
        normals = me.corner_normals
        uvl = me.uv_layers.active
        table, idx, vb = {}, [], bytearray()
        for tri in me.loop_triangles:
            for li in tri.loops:
                v = me.vertices[me.loops[li].vertex_index].co
                n = normals[li].vector
                uv = uvl.data[li].uv if uvl else (0.0, 0.0)
                key = (round(v.x, 6), round(v.y, 6), round(v.z, 6), round(n.x, 4), round(n.y, 4), round(n.z, 4),
                       round(uv[0], 5), round(uv[1], 5))
                i = table.get(key)
                if i is None:
                    i = len(table)
                    table[key] = i
                    vb += struct.pack("<8f", v.x, v.y, v.z, n.x, n.y, n.z, uv[0], uv[1])
                idx.append(i)
        mat_key = next(k for k, v in MAT_ID.items() if ob.data.materials and ob.data.materials[0].name ==
                       {"steel": "PolishedSteel", "dial": "WhiteDial", "lume": "AppliedLume", "ink": "DialInk",
                        "bluesteel": "TemperedBlueSteel", "leather": "PaperWhite"}[k])
        meta_parts.append(dict(name=name, material=MAT_ID[mat_key], materialName=mat_key,
                               vertexOffset=vtotal, vertexCount=len(table),
                               indexOffset=itotal, indexCount=len(idx),
                               animation=ANIM.get(name), pivot=[0.0, 0.0, HAND_Z.get(name, 0.0)]))
        verts_bin += vb
        idx_bin += struct.pack("<%dI" % len(idx), *idx)
        vtotal += len(table)
        itotal += len(idx)
        bpy.data.meshes.remove(me)
    meta = dict(version=1, vertexStride=32, vertexCount=vtotal, indexCount=itotal,
                indexType="uint32", leatherTile=LEATHER_TILE, leatherZ=LEATHER_Z,
                dialRadius=1.0, caseRadius=1.38, handRestDirection=[0, 1, 0],
                handLengths={"HourHand": 0.50, "MinuteHand": 0.86, "SecondHand": 0.64},
                parts=meta_parts)
    with open(os.path.join(MODEL_DIR, "watch.bin"), "wb") as f:
        f.write(bytes(verts_bin))
        f.write(bytes(idx_bin))
    meta["indexByteOffset"] = len(verts_bin)
    with open(os.path.join(MODEL_DIR, "watch.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("exported watch.bin: %d verts, %d indices" % (vtotal, itotal))


def export_extra():
    base = os.path.join(EXPORT_DIR, "LuxuryWatch")
    attempts = (
        ("fbx", lambda: bpy.ops.export_scene.fbx(filepath=base + ".fbx", path_mode="COPY", embed_textures=True)),
        ("glb", lambda: bpy.ops.export_scene.gltf(filepath=base + ".glb", export_format="GLB")),
        ("usdz", lambda: bpy.ops.wm.usd_export(filepath=base + ".usdz")),
    )
    for nm, fn in attempts:
        try:
            fn()
            print("exported", nm)
        except Exception as e:  # exporter may be disabled
            print("export", nm, "failed:", e)


def main():
    root, parts, mats = build()
    export_metal(parts)
    for n in ('WatchCase', 'Bezel'):
        parts[n].hide_render = True
    setup_preview(parts)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "Blender", "WatchScene.blend"))
    if "--no-export-extra" not in ARGS:
        export_extra()
    if "--no-render" not in ARGS:
        bpy.ops.render.render(write_still=True)


main()
