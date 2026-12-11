from PIL import Image, ImageDraw
import json, sys
P="assets/characters/parts/"
m=json.load(open(P+"parts.json"))
def combo(b,h,hc,e,n,mo,bl):
    can=Image.new("RGBA",tuple(m["canvas"]))
    for f in [f"body-{b:02d}",f"blush-{bl:02d}",f"nose-{n:02d}",f"mouth-{mo:02d}",f"eyes-{e:02d}",f"hair-{h:02d}-{hc}"]:
        can.alpha_composite(Image.open(P+f+".png"))
    return can
combos=[(i, [0,1,2,4,5,7,8,9,10,11,3,6][i], ["choco","black","dark","milk","ash","rose"][i%6], i%6, i%4, i%6, i%3) for i in range(12)]
W,H=m["canvas"]; out=Image.new("RGBA",(W*6,H*2),(40,30,46,255))
for k,c in enumerate(combos):
    out.alpha_composite(combo(*c),((k%6)*W,(k//6)*H))
out.save(sys.argv[1] if len(sys.argv)>1 else "/tmp/combos.png")
