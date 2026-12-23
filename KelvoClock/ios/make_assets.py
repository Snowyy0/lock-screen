"""Builds the iOS asset catalogs from ../assets: the app icon and small widget layers (widgets have a tight memory limit)."""
import json, os, shutil
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(H, "..", "assets"); INFO = {"author": "xcode", "version": 1}
def write(p, o): os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(o, open(p, "w"), indent=1)
icon = f"{H}/App/Assets.xcassets"; write(f"{icon}/Contents.json", {"info": INFO})
write(f"{icon}/AppIcon.appiconset/Contents.json", {"images": [{"filename": "AppIcon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}], "info": INFO})
Image.open(f"{H}/AppIcon.png").convert("RGB").save(f"{icon}/AppIcon.appiconset/AppIcon.png")
cat = f"{H}/Widgets/Assets.xcassets"; write(f"{cat}/Contents.json", {"info": INFO}); K = 1000 / 2560
for face in ("fine", "bold"):
    for f in sorted(os.listdir(f"{A}/{face}")):
        n = f[:-4]
        if n.startswith("second") or not f.endswith(".png"): continue
        d = f"{cat}/{face}-{n}.imageset"
        write(f"{d}/Contents.json", {"images": [{"filename": f, "idiom": "universal"}], "info": INFO})
        im = Image.open(f"{A}/{face}/{f}").convert("RGBa"); im.resize((max(1, round(im.width*K)), max(1, round(im.height*K))), Image.LANCZOS).convert("RGBA").save(f"{d}/{f}")
shutil.copy(f"{A}/faces.json", f"{H}/Widgets/faces.json")
