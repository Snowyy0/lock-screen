"""Builds KelvoClock.exe with the C# compiler that ships inside Windows. Nothing to install.  python build.py"""
import json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(H, "..", "assets"); O = os.path.join(H, "dist"); os.makedirs(O, exist_ok=True)
FW = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
m = json.load(open(A + "/faces.json")); res = []
with open(O + "/faces.txt", "w") as f:
    for face, i in m["faces"].items():
        for k in ("hour", "minute", "second"):
            print(face, k, *i[k]["box"], i[k]["pad"], *i["shadowOffset"], file=f)
        for p in sorted(os.listdir(f"{A}/{face}")):
            if p.endswith(".png"): res.append(f'/resource:"{os.path.join(A, face, p)}","{face}/{p}"')
res += [f'/resource:"{O}\\faces.txt","faces.txt"', f'/resource:"{H}\\Settings.xaml","Settings.xaml"']
args = ["/nologo", "/optimize+", "/target:winexe", "/platform:anycpu", f'/out:"{O}\\KelvoClock.exe"', f'/win32manifest:"{H}\\app.manifest"']
if os.path.exists(H + "/kelvo.ico"): args.append(f'/win32icon:"{H}\\kelvo.ico"')
if "/win32icon" in " ".join(args): args.append(f'/resource:"{H}\\kelvo.ico","kelvo.ico"')
args += [f'/r:"{FW}\\WPF\\{d}.dll"' for d in ("PresentationCore", "PresentationFramework", "WindowsBase", "UIAutomationTypes", "UIAutomationProvider")] + [f'/r:"{FW}\\System.Xaml.dll"', "/r:System.dll", "/r:System.Xml.dll"]
open(O + "/build.rsp", "w", encoding="utf-8").write("\n".join(args + res + [f'"{H}\\{c}.cs"' for c in ("Program", "ClockView", "Settings")]))
sys.exit(subprocess.call([FW + r"\csc.exe", "/noconfig", "@" + O + "\\build.rsp"]))
