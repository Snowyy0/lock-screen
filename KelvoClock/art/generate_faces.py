"""Generates every layer of the Kelvo Clock faces from geometry (no photos, no fonts).

Units: 1000 = outer radius of the minute track, origin = hand pivot, y up.
Run:  python generate_faces.py [quick]  -> ../assets/<face>/*.png + faces.json
Rebrand: change WORDMARK / LINE_* below (letters must exist in SLAB / SANS).
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter as gf

WORDMARK, LINE_TOP = "KELVO", "FIELD AUTOMATIC"
LINE_MODEL, LINE_1, LINE_2 = "HIGHLAND", "DRAWN FOR EVERYDAY TIME", "HOUR MINUTE SECOND"
FOOT_L, FOOT_R = "EVERY", "HOUR"

HALF, SIZE, SS = 1040, 2560, 3
PPU = SIZE / (2 * HALF)
LIGHT = np.array([-.22, .975])
STEPS = int(os.environ.get("KELVO_STEPS", 36))
OUT = os.environ.get("KELVO_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

# Measured from the two reference images, normalised to the minute-track radius.
FACES = {
 "fine": dict(
  tick_h=(66, 25), tick_m=(63, 6), baton=(752, 240, 62), rim=9.5, mh=13, mb=6,
  tri=(879, 613, 226), num=(226, 202, 754), nbevel=14, nh=15,
  nine=((163,116,615,283), (191,392,615,552), 501), three=(144, 93, 195, 135, 186, 440),
  star=(488, 138), word=(370, 64, 426), top=(297, 42, 595), model=(338, 42, 346),
  l1=(408, 31, 580), l2=(460, 30, 430), foot=(962, 27), tw=5.9,
  hour=dict(tip=532, c=310, r=97, ring=11.5, spoke=11.5, tipw=78, win=(482, 416, 29), shaft=(98, 46, 61), hub=73),
  minute=dict(tip=879, sh=756, w=65, win=(157, 752, 41), hub=59),
  second=dict(tip=765, c=576, r=51, ring=10, w=11.5, tail=287, paddle=True, hub=46, pin=15),
  mshadow=(4, 15, 11, .34), hshadow=(9, 42, 19, .25)),
 "bold": dict(
  tick_h=(70, 28), tick_m=(64, 8), baton=(764, 254, 78), rim=15, mh=16, mb=8.5,
  tri=(876, 600, 252), num=(250, 216, 757), nbevel=19, nh=20,
  nine=((220,175,565,260), (215,425,565,520), 455), three=(155, 120, 190, 150, 190, 425),
  star=(492, 140), word=(369, 67, 454), top=(287, 42, 617), model=(320, 47, 392),
  l1=(393, 31, 630), l2=(446, 31, 470), foot=(960, 28), tw=6.6,
  hour=dict(tip=561, c=318, r=103, ring=15, spoke=13, tipw=88, win=(502, 426, 30), shaft=(98, 48, 63), hub=79),
  minute=dict(tip=882, sh=760, w=66, win=(157, 754, 43), hub=61),
  second=dict(tip=765, c=561, r=50, ring=11, w=12.5, tail=220, paddle=False, hub=49, pin=19),
  mshadow=(1, 5, 5, .22), hshadow=(4, 14, 9, .24)),
}

# ---------- geometry helpers ----------
def arc(cx, cy, rx, ry, a0, a1, n=96):
    a = np.radians(np.linspace(a0, a1, n)); return list(zip(cx + rx*np.cos(a), cy + ry*np.sin(a)))
def rr(x0, y0, x1, y1, tl, tr, br, bl):
    """Rounded rect, y down, one radius per corner."""
    p = []
    p += arc(x0+tl, y0+tl, tl, tl, 180, 270) if tl else [(x0, y0)]
    p += arc(x1-tr, y0+tr, tr, tr, 270, 360) if tr else [(x1, y0)]
    p += arc(x1-br, y1-br, br, br, 0, 90) if br else [(x1, y1)]
    p += arc(x0+bl, y1-bl, bl, bl, 90, 180) if bl else [(x0, y1)]
    return p
def rot(pts, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return [(x*c + y*s, -x*s + y*c) for x, y in pts]       # clockwise, y up

class Cv:
    """Supersampled mask canvas over a unit-space box, snapped to final pixels."""
    def __init__(s, x0, y0, x1, y1):
        f = lambda v: int(np.floor(v*PPU)); c = lambda v: int(np.ceil(v*PPU))
        s.px = (f(x0), f(y0), c(x1), c(y1))
        s.w, s.h = s.px[2]-s.px[0], s.px[3]-s.px[1]
        s.box = tuple(v/PPU for v in s.px)
    def mask(s): return Image.new("L", (s.w*SS, s.h*SS), 0)
    def pt(s, p): k = PPU*SS; return [(x*k - s.px[0]*SS, s.px[3]*SS - y*k) for x, y in p]
    def poly(s, im, p, v=255): ImageDraw.Draw(im).polygon(s.pt(p), fill=v)
    def disc(s, im, x, y, r, v=255): s.poly(im, arc(x, y, r, r, 0, 360, 240), v)

def down(a):
    h, w = a.shape[:2]; return a.reshape(h//SS, SS, w//SS, SS, *a.shape[2:]).mean((1, 3))

# ---------- solid shapes ----------
# Every part is a height map z(x, y) in dial units, seen from straight above. Shading comes only from that
# height: surface normals pick a reflection from a simple studio, and taller parts shade what sits below them.
def dome(t): t = np.clip(t, 0, 1); return np.sqrt(np.clip(1 - (1-t)**2, 0, 1))

def solid(M, W=None, H=14., B=6., roof=None):
    """Rounded metal body of height H and edge radius B; W is the sunk window that holds a domed lume fill."""
    k = PPU*SS; soft = lambda m: gf(edt(m).astype(np.float32), 1.6)/k                      # smoothing hides the pixel steps of slanted edges
    d = soft(M)
    if W is None or not W.any(): z = H*dome(d/B)
    else:
        z = H*np.minimum(dome(d/B), .45 + .55*dome(soft(~W)/(B*.8)))
        dl = soft(W)
        z = np.where(W, H*(.34 + .30*dome(dl/max(min(dl.max(), 26.), 1))), z)
    if roof is not None: z = np.where(roof, np.minimum(4 + .50*d, H*1.25), z)          # two flat facets meeting in a ridge
    return z.astype(np.float32)

class Lit:
    """Normals and occlusion of one solid, kept so that re-lighting it for another angle is cheap."""
    def __init__(s, z, M, W=None, soft=1.):
        k = PPU*SS; z = gf(z, soft*SS*.75); gy, gx = np.gradient(z, 1/k); n = np.sqrt(gx*gx + gy*gy + 1)
        s.z, s.M, s.W = z, M, W; s.nx, s.ny, s.nz = -gx/n, gy/n, 1/n
        s.ao = np.clip((gf(z, 4*k) - z)/9, 0, 1)
    def shade(s, L, flat=.90, dim=1.):
        a = s.nx*L[0] + s.ny*L[1]
        # studio: bright softbox on the light side, white overhead, dark floor on the far side with a little dial bounce
        v = np.interp(a, [-1, -.86, -.62, -.34, -.12, 0, .10, .34, .66, .88, 1], [.40, .26, .12, .34, .68, flat, .965, 1., .93, .66, .50])
        side = np.sqrt(np.clip(1 - s.nz**2 - a*a, 0, 1)); v = v*(1 - .42*np.clip(side - .25, 0, 1))
        h, w = v.shape; v = v + np.linspace(.015, -.02, h)[:, None]*L[1]
        v = np.where(s.nz < .985, v*dim, v)
        if s.W is not None:
            k = PPU*SS; sh = np.zeros_like(v)
            for t in (2, 4, 6, 8, 11):                               # shadow the metal frame throws onto the lume
                dx, dy = int(round(-L[0]*t*k)), int(round(L[1]*t*k))
                sh = np.maximum(sh, np.clip((np.roll(s.z, (dy, dx), (0, 1)) - s.z - t*.55)/3, 0, 1))
            fill = np.clip(.972 + .16*a - .13*gf(sh, .8*k) - .42*s.ao, 0, 1)
            v = np.where(s.W, fill, v)
        return np.clip(v, 0, 1)

def rgba(v, M, warm=0.):
    tint = np.array([-.004, -.005, .007]) * 1.
    c = np.clip(v[..., None] + tint*(4*v*(1-v) + .35)[..., None], 0, 1)
    a = M.astype(float); p = down(c*a[..., None]); a = down(a)
    return np.dstack([p / np.maximum(a, 1e-6)[..., None], a])

def save(arr, path):
    Image.fromarray((np.clip(arr, 0, 1)*255 + .5).astype(np.uint8), "RGBA").save(path)
def alpha_img(a): return np.dstack([np.ones(a.shape + (3,)), a])

# ---------- elements ----------
def baton_pts(w, r0, r1): return [(-w/2, r0), (w/2, r0), (w/2, r1), (-w/2, r1)]

def numeral(cv, f, n, cx, cy):
    w, h, _ = f["num"]; W, H = (785, 675) if n != 3 else (565, 485)
    def tr(p):
        q = [((x/W - .5)*w, (.5 - y/H)*h) for x, y in p]
        if n == 6: q = [(-x, -y) for x, y in q]
        return [(x+cx, y+cy) for x, y in q]
    im = cv.mask()
    add = lambda p: cv.poly(im, tr(p)); cut = lambda p: cv.poly(im, tr(p), 0)
    if n in (6, 9):
        c, s, term = f["nine"]
        add(rr(0, 0, W, H, 190, 190, 190, 190))
        add([(0, term), (200, term), (200, H-190), (0, H-190)])
        cut([(-9, s[1]-195), (0, s[1]-195)] + arc(195, s[1]-195, 195, 195, 180, 90) + [(195, term), (-9, term)])
        cut([(150, s[1]), (s[0]+30, s[1]), (s[0]+30, term), (150, term)])
        cut(rr(s[0], s[1], s[2], s[3], 0, 12, 48, 48)); cut(rr(*c, 46, 46, 46, 46))
    else:
        term, c0, c1, step, bar, right = f["three"]; R = 125; mid = H/2
        up = arc(R, R, R, R, 180, 270) + arc(W-R-4, R, R, R, 270, 360) + arc(W-R-4, mid-R+22, R, R-22, 0, 52)
        up += [(W-88, mid)]
        o = up + [(x, H-y) for x, y in up[::-1]]
        add([(0, term)] + o + [(0, H-term)])
        hole = [(-9, term), (step, term)] + arc(step+34, c0+34, 34, 34, 180, 270) + arc(right-42, c0+42, 42, 42, 270, 360) \
             + arc(right-42, c1-42, 42, 42, 0, 90) + [(bar, c1), (bar, mid+1), (-9, mid+1)]
        cut(hole); cut([(x, H-y) for x, y in hole])
    return np.asarray(im) > 127

def markers(f, night=False):
    day = np.zeros((SIZE, SIZE, 4)); ngt = day.copy(); lum = np.zeros((SIZE, SIZE))
    def put(cv, M, W, H, B, dim=1.):
        x, y = cv.px[0] + SIZE//2, SIZE//2 - cv.px[3]
        s = (slice(y, y+cv.h), slice(x, x+cv.w))
        v = Lit(solid(M, W, H, B), M, W).shade(LIGHT, dim=dim); e = rgba(v, M); a = e[..., 3:]
        day[s] = np.where(a > day[s][..., 3:], e, day[s])
        g = edt(M) > B*.6*PPU*SS if W is None else W
        ngt[s] = np.where(a > ngt[s][..., 3:], rgba(np.where(g, .03, .025 + .10*v), M), ngt[s])
        lum[s] = np.maximum(lum[s], down(g.astype(float)))
    r, L, w = f["baton"]; rim = f["rim"]
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        P = rot(baton_pts(w, r-L/2, r+L/2), 30*h); I = rot(baton_pts(w-2*rim, r-L/2+rim, r+L/2-rim), 30*h)
        xs, ys = zip(*P); cv = Cv(min(xs)-4, min(ys)-4, max(xs)+4, max(ys)+4)
        m, i = cv.mask(), cv.mask(); cv.poly(m, P); cv.poly(i, I)
        put(cv, np.asarray(m) > 127, np.asarray(i) > 127, f["mh"], f["mb"])
    t, b, w = f["tri"]; cv = Cv(-w/2-4, b-4, w/2+4, t+4); m, i = cv.mask(), cv.mask()
    cv.poly(m, [(-w/2, t), (w/2, t), (0, b)])
    H = t-b; side = np.hypot(H, w/2); inr = w*H/(w + 2*side); k = 1 - rim/inr; cy = t - inr
    cv.poly(i, [(x*k, cy + (y-cy)*k) for x, y in [(-w/2, t), (w/2, t), (0, b)]])
    put(cv, np.asarray(m) > 127, np.asarray(i) > 127, f["mh"], f["mb"])
    w, h, r = f["num"]
    for n, x, y in ((3, r, 0), (6, 0, -r), (9, -r, 0)):
        cv = Cv(x-w/2-4, y-h/2-4, x+w/2+4, y+h/2+4)
        put(cv, numeral(cv, f, n, x, y), None, f["nh"], f["nbevel"])
    dx, dy, bl, op = f["mshadow"]
    sh = gf(np.roll(day[..., 3], (round(dy*PPU), round(dx*PPU)), (0, 1)), bl*PPU)*op
    a = day[..., 3]; A = a + sh*(1-a)
    day = np.dstack([day[..., :3]*(a/np.maximum(A, 1e-6))[..., None], A])
    return day, ngt, glow(lum)

def glow(l): return np.clip(np.maximum(l, .0) + (1-l)*(.38*gf(l, 9*PPU) + .22*gf(l, 26*PPU)), 0, 1)

def hand_masks(f, kind):
    h = f[kind]
    if kind == "hour":
        cv = Cv(-120, -96, 120, h["tip"]+14); m, i = cv.mask(), cv.mask()
        c, r, s0, sw, so = h["c"], h["r"], *h["shaft"]
        q = r*.93; tw = h["tipw"]/2; yb = c + np.sqrt(max(r*r - tw*tw, 0)) - 4
        cv.poly(m, [(-tw, yb), (0, h["tip"]), (tw, yb)])
        neck = [(so/2, s0-4), (so/2*.80, s0-14), (so/2*.72, 60), (so/2*.78, 40)]
        cv.poly(m, [(-x, y) for x, y in neck] + [(-20, 0), (20, 0)] + neck[::-1] + [(so/2, c), (-so/2, c)])
        cv.disc(m, 0, c, r); cv.disc(m, 0, 0, h["hub"])
        a, b, hw = h["win"]; cv.poly(i, [(-hw, b), (0, a), (hw, b)])
        cv.poly(i, [(-sw/2, s0), (sw/2, s0), (sw/2, c), (-sw/2, c)])
        cv.disc(i, 0, c, r, 0); cv.disc(i, 0, c, r-h["ring"])
        sp = h["spoke"]/2
        for a in (60, 180, 300):
            cv.poly(i, [(x, y+c) for x, y in rot([(-sp, 0), (sp, 0), (sp, r-4), (-sp, r-4)], a)], 0)
        tipy = h["win"][0] - 6
    elif kind == "minute":
        cv = Cv(-90, -84, 90, h["tip"]+14); m, i = cv.mask(), cv.mask(); w = h["w"]/2
        side = [(w*.42, 40), (w*.46, 70), (w*.62, 104), (w*.88, 138), (w, 152), (w, h["sh"])]
        cv.poly(m, side + [(0, h["tip"])] + [(-x, y) for x, y in side[::-1]]); cv.disc(m, 0, 0, h["hub"])
        a, b, ww = h["win"]; cv.poly(i, [(-ww/2, a), (ww/2, a), (ww/2, b), (-ww/2, b)]); tipy = b
    else:
        cv = Cv(-66, -h["tail"]-24, 66, h["tip"]+12); m, i = cv.mask(), cv.mask(); w = h["w"]/2
        cv.poly(m, [(-w, -h["tail"]+4), (w, -h["tail"]+4), (w*.95, h["c"]), (w*.45, h["tip"]), (-w*.45, h["tip"]), (-w*.95, h["c"])])
        cv.disc(m, 0, h["c"], h["r"]); cv.disc(i, 0, h["c"], h["r"]-h["ring"])
        t = h["tail"]
        if h["paddle"]: cv.poly(m, [(-w, -t+88), (-14, -t+58), (-14, -t+8), (14, -t-8), (14, -t+58), (w, -t+88)])
        else: cv.disc(m, 0, -t, 21)
        cv.disc(m, 0, 0, h["hub"]); tipy = None
    return cv, np.asarray(m) > 127, np.asarray(i) > 127, tipy

def hand(f, kind, step, cache):
    if kind not in cache:
        cv, M, W, tipy = hand_masks(f, kind); h = f[kind]; k = PPU*SS; hh, ww = M.shape
        X, Y = np.meshgrid((np.arange(ww) + cv.px[0]*SS)/k, ((cv.px[3]*SS) - np.arange(hh))/k)
        roof = None if kind == "second" else ((Y > tipy) | ((Y < h["win"][0]) & (Y > 60) if kind == "minute" else np.zeros_like(M))) & ~W
        z = solid(M, W, dict(hour=12, minute=12, second=6.5)[kind], dict(hour=6, minute=6, second=5)[kind], roof)
        R = np.hypot(X, Y); hub = h["hub"]                                  # turned hub: rounded shoulder, low dome
        c = 15*dome((hub - R)/8) + 3*dome((hub - R)/hub)
        if kind == "second": p = h["pin"]; c = np.where(R < p+3, 11, c); c = np.where(R < p, 11 + 9*dome((p - R)/p), c)
        z = np.where(R < hub, np.maximum(c, 0), z)
        cache[kind] = cv, M, W, Lit(z, M, W & (R >= hub))
    cv, M, W, lit = cache[kind]
    a = np.radians(-step*360/STEPS); c, s = np.cos(a), np.sin(a)
    return cv, M, W, lit.shade(np.array([LIGHT[0]*c + LIGHT[1]*s, -LIGHT[0]*s + LIGHT[1]*c]))      # the light as seen in the hand's own frame

# ---------- lettering: single-stroke capitals drawn here, so no font licence is involved ----------
def _o(w, y0=0, y1=1, a0=0, a1=360): return arc(w/2, (y0+y1)/2, w/2, (y1-y0)/2, a0, a1, 40)
SANS = {
 "A": (.72, [[(0,0),(.36,1),(.72,0)], [(.13,.33),(.59,.33)]]),
 "C": (.68, [arc(.36,.5,.36,.5,52,308,40)]),
 "D": (.66, [[(0,0),(0,1),(.3,1)] + arc(.3,.5,.36,.5,90,-90) + [(0,0)]]),
 "E": (.52, [[(.52,1),(0,1),(0,0),(.52,0)], [(0,.52),(.46,.52)]]),
 "F": (.50, [[(.5,1),(0,1),(0,0)], [(0,.5),(.44,.5)]]),
 "G": (.71, [arc(.36,.5,.36,.5,52,360,44)[:-1] + [(.71,.48),(.40,.48)]]),
 "H": (.64, [[(0,0),(0,1)], [(.64,0),(.64,1)], [(0,.52),(.64,.52)]]),
 "I": (0., [[(0,0),(0,1)]]),
 "L": (.48, [[(0,1),(0,0),(.48,0)]]),
 "M": (.80, [[(0,0),(0,1),(.4,.28),(.8,1),(.8,0)]]),
 "N": (.66, [[(0,0),(0,1),(.66,0),(.66,1)]]),
 "O": (.74, [_o(.74)]),
 "R": (.60, [[(0,0),(0,1),(.32,1)] + arc(.32,.74,.26,.26,90,-90) + [(0,.48)], [(.30,.48),(.60,0)]]),
 "S": (.56, [arc(.28,.74,.26,.26,28,270) + arc(.28,.25,.28,.25,90,-152)]),
 "T": (.62, [[(0,1),(.62,1)], [(.31,1),(.31,0)]]),
 "U": (.64, [[(0,1),(0,.32)] + arc(.32,.32,.32,.32,180,360) + [(.64,1)]]),
 "V": (.68, [[(0,1),(.34,0),(.68,1)]]),
 "W": (1.0, [[(0,1),(.25,0),(.5,.94),(.75,0),(1,1)]]),
 "Y": (.66, [[(0,1),(.33,.46),(.66,1)], [(.33,.46),(.33,0)]]),
}
def slab(ch):
    """Wide slab capitals: heavy stems, thin serifs."""
    s, t, j = .23, .085, .10
    box = lambda x0, y0, x1, y1: [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    if ch == "K": return 1.16, [box(j,0,j+s,1), box(0,0,s+2*j,t), box(0,1-t,s+2*j,1), [(j+s,.36),(j+s,.50),(.80,1),(.92,1)],
                                [(.44,.56),(.60,.66),(1.06,0),(.78,0)], box(.68,1-t,1.08,1), box(.66,0,1.16,t)], []
    if ch == "E": return 1.02, [box(j,0,j+s,1), box(0,0,1.0,t), box(0,1-t,.97,1), box(j+s,.465,.70,.55), box(.66,.36,.715,.655),
                                [(.93,0),(1.02,0),(1.02,.31),(.96,.31)], [(.91,1),(.98,1),(.98,.70),(.92,.70)]], []
    if ch == "L": return .98, [box(j,0,j+s,1), box(0,0,.96,t), box(0,1-t,s+2*j,1), [(.86,0),(.98,0),(.98,.36),(.92,.36)]], []
    if ch == "V": return 1.16, [[(.09,1),(.36,1),(.68,.24),(.60,0),(.52,0)], [(.52,0),(.62,0),(1.05,1),(.94,1)], box(0,1-t,.46,1), box(.80,1-t,1.16,1)], []
    if ch == "O": return 1.14, [_o(1.14, -.015, 1.015)], [arc(.57,.5,.32,.43,0,360,60)]
    raise KeyError(ch)

def dial_print(f):
    cv = Cv(-HALF, -HALF, HALF, HALF); cv.w = cv.h = SIZE; cv.px = (-SIZE//2, -SIZE//2, SIZE//2, SIZE//2)
    im = cv.mask(); D = ImageDraw.Draw(im); k = PPU*SS
    for i in range(60):
        if i in (29, 31): continue
        L, w = f["tick_h"] if i % 5 == 0 else f["tick_m"]
        cv.poly(im, rot(baton_pts(w, 1000-L, 1000), 6*i))
    def stroke(p, w):
        q = cv.pt(p); D.line(q, fill=255, width=max(1, round(w*k)), joint="curve")
    def text(s, y, cap, width, tw):
        h = cap - tw; wd = [.34 if c == " " else SANS[c][0] for c in s]
        sx = 1.2; gap = (width - tw - sum(wd)*h*sx)/(len(s)-1); x = -width/2 + tw/2
        for c, w in zip(s, wd):
            if c != " ":
                for st in SANS[c][1]: stroke(_ext([(x + a*h*sx, y - h/2 + b*h) for a, b in st], tw), tw)
            x += w*h*sx + gap
    def _ext(p, w):                                          # square stroke ends
        p = list(p)
        for a, b in ((0, 1), (-1, -2)):
            d = np.subtract(p[a], p[b]); n = np.hypot(*d); 
            if n > 1e-6 and np.hypot(*np.subtract(p[0], p[-1])) > 1e-3: p[a] = tuple(np.add(p[a], d/n*w*.45))
        return p
    r, cap, width = f["word"]; g = [slab(c) for c in WORDMARK]; sx = 1.14
    gap = (width - sum(w for w, *_ in g)*cap*sx)/(len(g)-1); x = -width/2
    for w, add, cut in g:
        T = lambda p: [(x + a*cap*sx, r - cap/2 + b*cap) for a, b in p]
        for p in add: cv.poly(im, T(p))
        for p in cut: cv.poly(im, T(p), 0)
        x += w*cap*sx + gap
    y, cap, w = f["top"]; text(LINE_TOP, y, cap, w, f["tw"])
    y, cap, w = f["model"]; text(LINE_MODEL, -y, cap, w, f["tw"])
    y, cap, w = f["l1"]; text(LINE_1, -y, cap, w, f["tw"]*.78)
    y, cap, w = f["l2"]; text(LINE_2, -y, cap, w, f["tw"]*.78)
    y, H = f["star"]                                         # own emblem: a four-point compass star
    star = [p for i in range(4) for p in rot([(0, H/2), (H*.085, H*.085)], 90*i)]
    cv.poly(im, [(a*.88, b+y) for a, b in star])
    cv.poly(im, [(a*.42, b*.42+y) for a, b in rot(star, 45)])
    r, cap = f["foot"]; tw = f["tw"]*.72; h = cap-tw           # curved footer, either side of the 6 o'clock tick
    for s, a0, a1 in ((FOOT_L, 9.6, 2.7), (FOOT_R, -2.7, -9.6)):
        wd = [SANS[c][0]*h for c in s]; tot = np.radians(abs(a0-a1))*r; gap = (tot-tw-sum(wd))/(len(s)-1); u = tw/2
        for c, w in zip(s, wd):
            mid = np.degrees((u + w/2)/r); th = a0 - mid
            for st in SANS[c][1]:
                stroke(rot(_ext([(a*h - w/2, b*h - h/2 - r) for a, b in st], tw), th), tw)
            u += w + gap
    return down(np.asarray(im) > 127)

def relief(f, pr):
    """Neutral light and shade that lifts the printed parts off the dial, whatever colour they are tinted."""
    z = gf(pr, 1.3); gy, gx = np.gradient(z); a = (-gx*LIGHT[0] + gy*LIGHT[1])*3.2
    hi = np.clip(a, 0, 1)*pr*.55; lo = np.clip(-a, 0, 1)*pr*.45
    y, H = f["star"]; cv = Cv(-H*.5, y-H*.55, H*.5, y+H*.55); m = cv.mask(); q = cv.mask()          # the star is cut in facets
    for i in range(4):
        for sgn in (1, -1):
            p = [(x*.88, b+y) for x, b in rot([(0, 0), (0, H/2), (sgn*H*.085, H*.085)], 90*i)]
            n = np.array(rot([(sgn*.98, .17)], 90*i)[0]); d = float(n @ LIGHT); cv.poly(m if d > 0 else q, p, int(abs(d)*150))
    s = (slice(SIZE//2 - cv.px[3], SIZE//2 - cv.px[1]), slice(SIZE//2 + cv.px[0], SIZE//2 + cv.px[2]))
    hi[s] = down(np.asarray(m)/255.)*pr[s]; lo[s] = down(np.asarray(q)/255.)*pr[s]
    sh = gf(np.roll(pr, (round(5*PPU), round(1.5*PPU)), (0, 1)), 3.2*PPU)*.30*(1 - pr); al = np.clip(hi + lo + sh, 0, 1)
    c = hi/np.maximum(hi + lo + sh, 1e-6); return np.dstack([c, c, c, al])

KINDS = ("hour", "minute", "second")

def job(a):
    name, what, lo, hi = a; f = FACES[name]; d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True); cache = {}
    if what == "print": pr = dial_print(f); save(alpha_img(pr), f"{d}/print.png"); save(relief(f, pr), f"{d}/relief.png")
    elif what == "markers":
        day, ngt, lum = markers(f)
        save(day, f"{d}/markers.png"); save(ngt, f"{d}/markers_night.png"); save(alpha_img(lum), f"{d}/markers_lume.png")
    else:
        for st in range(lo, hi):
            cv, M, W, v = hand(f, what, st, cache); save(rgba(v, M), f"{d}/{what}_{st:02d}.png")
            if st: continue
            p = int(round(PAD*PPU)); a = np.pad(down(M.astype(float)), p)
            save(rgba(np.where(W, .03, .03 + .13*v), M), f"{d}/{what}_night.png")
            save(np.dstack([np.zeros(a.shape + (3,)), gf(a, f["hshadow"][2]*PPU)*f["hshadow"][3]]), f"{d}/{what}_shadow.png")
            save(alpha_img(glow(np.pad(down(W.astype(float)), p))), f"{d}/{what}_lume.png")
    return a

PAD = 90
def main(quick=False):
    """quick: only the light steps needed for the 10:09:36 comparison."""
    from concurrent.futures import ProcessPoolExecutor
    man = dict(half=HALF, lightSteps=STEPS, faces={}); jobs = []
    for name, f in FACES.items():
        info = {k: dict(box=[round(v, 5) for v in hand_masks(f, k)[0].box], pad=int(round(PAD*PPU))/PPU) for k in KINDS}
        man["faces"][name] = dict(info, shadowOffset=f["hshadow"][:2])
        jobs += [(name, "print", 0, 0), (name, "markers", 0, 0)]
        for k in KINDS:
            c = {"hour": 30, "minute": 6, "second": 22}[k]
            jobs += [(name, k, 0, 1), (name, k, c, c+1)] if quick else [(name, k, i, min(i+9, STEPS)) for i in range(0, STEPS, 9)]
    os.makedirs(OUT, exist_ok=True); json.dump(man, open(os.path.join(OUT, "faces.json"), "w"), indent=1)
    with ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 2)) as ex:
        for _ in ex.map(job, jobs): pass

if __name__ == "__main__": main("quick" in sys.argv)
