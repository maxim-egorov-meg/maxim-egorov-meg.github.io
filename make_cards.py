"""Typeset exact UTF-8 poem text into JPEG cards. No generated/rewritten wording."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import numpy as np
import json, hashlib, re

ROOT=Path(__file__).parent
assets=ROOT/'assets/images'
font='/usr/share/fonts/opentype/urw-base35/URWGothic-Book.otf'
bold='/usr/share/fonts/opentype/urw-base35/URWGothic-Demi.otf'
colors=[((3,17,23),(0,128,124),(111,29,79)),((6,12,26),(18,99,150),(105,35,102)),((3,22,25),(0,109,91),(145,58,77)),((13,13,29),(87,55,142),(0,129,137)),((7,18,24),(0,110,138),(130,36,65)),((4,18,19),(8,138,121),(120,53,78))]
GENERATOR_VERSION=8
cmap=TTFont(font).getBestCmap(); cmapb=TTFont(bold).getBestCmap()
ledger=[]
old={x['id']:x for x in json.loads((ROOT/'card_qc.json').read_text())} if (ROOT/'card_qc.json').exists() else {}
sha=lambda b:hashlib.sha256(b).hexdigest()

def fragments(line, f, limit, indent):
    """Visual soft wraps, retaining even the original whitespace in each fragment."""
    if f.getlength(line)<=limit: return [line]
    result=[]; rest=line
    while rest:
        cap=limit-(indent if result else 0)
        if f.getlength(rest)<=cap:
            result.append(rest); break
        candidates=[m.end() for m in re.finditer(r'\s+',rest) if m.end()<len(rest)]
        fit=[k for k in candidates if f.getlength(rest[:k])<=cap]
        if fit: k=max(fit)
        else:
            # Pathological single token: preserve every character rather than clip it.
            k=1
            while k<len(rest) and f.getlength(rest[:k+1])<=cap: k+=1
        result.append(rest[:k]);rest=rest[k:]
    assert ''.join(result)==line
    return result

for p in sorted((ROOT/'poems').glob('*.txt')):
    header,text=p.read_text(encoding='utf-8').split('\n\n',1); text=text.rstrip('\n')
    title=header.splitlines()[0].split(': ',1)[1]; lines=text.split('\n'); n=len(lines)
    assert all(c.isspace() or ord(c) in cmap for c in text),p
    assert all(c.isspace() or ord(c) in cmapb for c in title),p
    previous=old.get(p.stem); target=assets/(p.stem+'-card.jpg')
    if previous and previous.get('generator_version')==GENERATOR_VERSION and previous.get('pixel_check')=='pass' and previous['title']==title and previous['source_sha256']==sha(text.encode()) and target.is_file() and target.with_suffix('.alt').is_file() and previous['jpeg_sha256']==sha(target.read_bytes()):
        ledger.append(previous); continue
    j=int(sha(p.stem.encode())[:8],16)
    # Never split a stanza across columns. A continuous poem stays continuous.
    candidates=[k for k in range(1,n-1) if not lines[k-1].strip() and .30*n<=k<=.70*n]
    if n>28 and candidates:
        split=min(candidates,key=lambda k:abs(k-n/2))
        cols=[list(enumerate(lines[:split])),list(enumerate(lines[split:],split))]
    else: cols=[list(enumerate(lines))]
    size=40 if n<29 else 35
    F=ImageFont.truetype(font,size); T=ImageFont.truetype(bold,52 if n<29 else 46); S=ImageFont.truetype(font,24)
    gap=92; pad=100; indent=round(size*.65); step=round(size*1.52); y0=155
    limit=1140 if len(cols)==1 else 1050
    layouts=[]; widths=[]
    for col in cols:
        y=y0; laid=[]
        for idx,line in col:
            if idx and idx==n-1 and lines[idx-1].strip() and re.fullmatch(r'(?:МЕ\b.*|Максим Егоров,.*|Maxim Egorov,.*|\d[\d. -]{5,})',line): y+=round(step*.55)
            fs=fragments(line,F,limit,indent)
            for k,frag in enumerate(fs):
                laid.append({'source_line':idx,'fragment':k,'text':frag,'dx':indent if k else 0,'y':y})
                y+=step
        layouts.append(laid)
        widths.append(max([F.getlength(l['text'])+l['dx'] for l in laid]+[0]))
    W=12+int(max(960,sum(widths)+gap*(len(cols)-1)+2*pad,T.getlength(title)+2*pad))
    H=max(510,max(max(l['y'] for l in col) for col in layouts)+step+100)
    # Stable palette, softly asymmetric light; no ornamental dash above the title.
    base,c1,c2=map(np.array,colors[j%len(colors)]); yy,xx=np.ogrid[0:H,0:W]
    a=np.exp(-(((xx/W-(.9 if j%2==0 else .12))/.35)**2+((yy/H-.13)/.37)**2))*.48
    b=np.exp(-(((xx/W-(.12 if j%2==0 else .9))/.45)**2+((yy/H-.88)/.46)**2))*.42
    arr=np.clip(base+a[...,None]*(c1-base)+b[...,None]*(c2-base),0,255).astype('uint8')
    im=Image.fromarray(arr); d=ImageDraw.Draw(im)
    d.rounded_rectangle((24,24,W-25,H-25),radius=26,outline=(64,110,116),width=1)
    title_box=d.textbbox((pad,68),title,font=T); assert title_box[2]<=W-pad+1 and title_box[3]<y0
    d.text((pad,68),title,font=T,fill=(245,251,249))
    x=pad; rendered=['']*n; layout=[]; ink_boxes=[title_box]
    for col,w in zip(layouts,widths):
        previous_bottom=title_box[3]
        for l in col:
            text_part=l['text']; px=x+l['dx']; y=l['y']; box=d.textbbox((px,y),text_part,font=F)
            assert box[0]>=pad-3 and box[2]<=W-pad+1 and box[3]<H-70,(p,box,W,H)
            if text_part.strip():
                assert box[1]>=previous_bottom,(p,box,previous_bottom)
                previous_bottom=box[3]; ink_boxes.append(box)
            d.text((px,y),text_part,font=F,fill=(232,246,244))
            rendered[l['source_line']]+=text_part
            layout.append(dict(l,x=px,bbox=list(box)))
        x+=w+gap
    assert '\n'.join(rendered)==text
    blank_rows=[i for i,line in enumerate(lines) if not line.strip()]
    for i in blank_rows:
        before=[l for l in layout if l['source_line']<i and l['text'].strip()]
        after=[l for l in layout if l['source_line']>i and l['text'].strip()]
        if before and after:
            a,b=before[-1],after[0]
            # In same column gap is at least one full baseline; otherwise column starts higher.
            assert b['y']-a['y']>=2*step or b['y']<a['y'],(p,i,a,b)

    attribution='Максим Егоров · Maxim Egorov'
    footer_box=d.textbbox((pad,H-70),attribution,font=S); assert footer_box[2]<W-pad+1 and footer_box[3]<H-24
    d.text((pad,H-70),attribution,font=S,fill=(164,209,204)); ink_boxes.append(footer_box)
    im.save(target,quality=92,optimize=True,subsampling=0)
    with Image.open(target) as jpeg:
        jpeg.load(); assert jpeg.size==(W,H) and jpeg.format=='JPEG'; pixels=np.asarray(jpeg)
    # Verify actual saved raster has visible light strokes inside each non-empty text box.
    for x1,y1,x2,y2 in ink_boxes:
        region=pixels[max(0,int(y1)):int(np.ceil(y2)),max(0,int(x1)):int(np.ceil(x2))]
        assert region.size and np.any(region.min(axis=2)>145),(p,(x1,y1,x2,y2))
    target.with_suffix('.alt').write_text(f'«{title}» — графическая версия полного стихотворения. Максим Егоров.',encoding='utf-8')
    ledger.append(dict(generator_version=GENERATOR_VERSION,id=p.stem,title=title,layout=layout,lines=n,columns=len(cols),width=W,height=H,source_sha256=sha(text.encode()),rendered_text_sha256=sha('\n'.join(rendered).encode()),jpeg_sha256=sha(target.read_bytes()),glyphs='pass',bounds='pass',pixel_check='pass',blank_rows=blank_rows,stanza_gap_check='pass'))
(ROOT/'card_qc.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf-8')
print('QC:',len(ledger),'cards, exact text, glyph coverage, non-overlap, bounds and raster ink')
