import json,io,time,urllib.request
from PIL import Image,ImageDraw
d=json.load(open('catalog/muallif.json'));L=[(k,a,p) for k in('uz','ar','ru') for a,p in d.get(k,{}).items()]
open('royxat.txt','w').write('\n'.join(f'{i} {k} {a} {p}' for i,(k,a,p) in enumerate(L)))
N=77
for s in range(0,len(L),N):
    S=Image.new('RGB',(11*125,7*165),'white');D=ImageDraw.Draw(S)
    for j,(k,a,p) in enumerate(L[s:s+N]):
        x,y=j%11*125,j//11*165
        try:
            r=urllib.request.urlopen(urllib.request.Request('https://upload.wikimedia.org/wikipedia/'+p,headers={'User-Agent':'kitobxon/1.0 (https://sarvaraq.uz)'}),timeout=30)
            im=Image.open(io.BytesIO(r.read())).convert('RGB');im.thumbnail((120,145));S.paste(im,(x,y+14))
        except Exception as e: D.text((x+5,y+60),str(e)[:18],fill='red')
        D.text((x+2,y),f'{s+j} {k}',fill='black');time.sleep(.25)
    S.save(f'v{s//N}.jpg',quality=80)
