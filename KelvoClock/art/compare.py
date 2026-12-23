"""Side-by-side check against the reference images: compare.py refA refB out.png"""
import sys
from PIL import Image
from compose import compose
W=Image.new("RGB",(2000,2000),"white")
for i,(face,ref,cx,cy,R,ang) in enumerate([("fine",sys.argv[1],835.5,480,371,(300.3,57.6,216)),("bold",sys.argv[2],835.5,466,460,(300,59.6,217))]):
    r=Image.open(ref).convert("RGB"); h=R*1.04
    W.paste(r.crop((int(cx-h),int(cy-h),int(cx+h),int(cy+h))).resize((1000,1000),3),(0,i*1000))
    W.paste(compose(face,dict(zip(("hour","minute","second"),ang)),1000),(1000,i*1000))
W.save(sys.argv[3])
for i,n in enumerate("AB"):
    a=W.crop((0,i*1000,2000,i*1000+1000)); z=Image.new("RGB",(1800,1800))
    for j,(x,y) in enumerate(((300,250),(620,400))):
        for k in (0,1): z.paste(a.crop((x+k*1000,y,x+300+k*1000,y+300)).resize((900,900),3),(k*900,j*900))
    z.save(sys.argv[3].replace(".png",f"_{n}.png"))
