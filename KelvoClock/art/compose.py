"""Reference compositor: stacks the layers exactly as the apps do. compose.py face H M S out.png [px]"""
import json, os, sys
from PIL import Image
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
def compose(face, angles, px=2560, A=A):
    m = json.load(open(A + "/faces.json")); f = m["faces"][face]; S = 2560; k = S/(2*m["half"])
    im = Image.new("RGBA", (S, S), (253, 253, 253, 255)); L = lambda n: Image.open(f"{A}/{face}/{n}.png").convert("RGBA")
    pr = L("print"); im.alpha_composite(Image.merge("RGBA", [Image.new("L", (S, S), 8)]*3 + [pr.getchannel("A")]))
    im.alpha_composite(L("relief")); im.alpha_composite(L("markers"))
    def place(n, box, a, off=(0, 0), pad=0):
        g = L(n); c = Image.new("RGBA", (S, S)); c.paste(g, (round(S/2 + (box[0]-pad)*k), round(S/2 - (box[3]+pad)*k)))
        c = c.rotate(-a, Image.BICUBIC, translate=(off[0]*k, off[1]*k)); im.alpha_composite(c)
    n = m["lightSteps"]
    for h in ("hour", "minute", "second"):
        b, a = f[h]["box"], angles[h]
        place(h+"_shadow", b, a, f["shadowOffset"], f[h]["pad"]); place(f"{h}_{round(a/360*n) % n:02d}", b, a)
    return im.convert("RGB").resize((px, px), Image.LANCZOS)
if __name__ == "__main__":
    H, M, S = map(float, sys.argv[2:5]); ma = M*6 + S*.1
    compose(sys.argv[1], dict(hour=H*30 + ma/12, minute=ma, second=S*6), int((sys.argv[6:] or [2560])[0])).save(sys.argv[5])
