from pathlib import Path
from html import escape
import json, shutil, os, re, datetime, xml.etree.ElementTree as ET, base64
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public'
C=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
SITE=(C['site_url'] or os.getenv('SITE_URL','')).rstrip('/')
AUTHOR='Максим Егоров'; LATIN='Maxim Egorov'; STIH='https://stihi.ru/avtor/megorov'
E=lambda s:escape(str(s),quote=True)
CSS=(ROOT/'assets/style.css').read_text(); JS=(ROOT/'assets/theme.js').read_text()
P=[]
for f in sorted((ROOT/'poems').glob('*.txt'),reverse=True):
    header,body=f.read_text(encoding='utf-8').split('\n\n',1); d=dict(line.split(': ',1) for line in header.splitlines()); date=d['Дата']; datetime.date.fromisoformat(date)
    p={'id':f.stem,'title':d['Название'],'date':date,'lang':d.get('Язык','ru'),'source':d.get('Источник',''),'text':body.rstrip('\n'),'images':json.loads(d.get('Изображения','[]'))}
    if not p['images']:
        for suffix in ('jpg','jpeg','png','webp'):
            candidate=ROOT/'assets/images'/(f.stem+'.'+suffix)
            if candidate.is_file():p['images'].append({'file':candidate.name,'alt':p['title']+' — иллюстрация'})
    for i in p['images']:
        assert (ROOT/'assets/images'/i['file']).is_file(), i
    card=ROOT/'assets/images'/(f.stem+'-card.jpg')
    if card.is_file():p['images'].append({'file':card.name,'alt':(card.with_suffix('.alt')).read_text(encoding='utf-8'),'generated':True})
    P.append(p)
P.sort(key=lambda p:(p['date'],p['id']),reverse=True)
if OUT.exists():shutil.rmtree(OUT)
OUT.mkdir();shutil.copytree(ROOT/'assets',OUT/'assets');(OUT/'.nojekyll').touch()
for proof in (ROOT/'verification').glob('*'):
    if proof.is_file() and proof.name!='.gitkeep': shutil.copy2(proof,OUT/proof.name)
def imgsrc(name,preview=False):
    if preview:
        import mimetypes
        return 'data:'+(mimetypes.guess_type(name)[0] or 'image/jpeg')+';base64,'+base64.b64encode((ROOT/'assets/images'/name).read_bytes()).decode()
    return 'assets/images/'+name
def header(preview=False):
    home='#top' if preview else 'index.html';music='#music' if preview else 'music.html'
    return f'<header><a class="name" href="{home}">{AUTHOR}<i>·</i><span lang="en">{LATIN}</span></a><nav aria-label="Навигация"><a href="{music}">Музыка</a><a href="{STIH}">Стихи.ру</a><button type="button" id="theme" aria-label="Светлый фон" title="Светлый фон">☀</button></nav></header>'
EYE='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>'
def contact(preview=False, p=None):
    formid=C.get('formspree_id',''); email=C.get('email',''); a=f'https://formspree.io/f/{E(formid)}' if formid else ''
    topic=p['title'] if p else 'Сайт'; pid=p['id'] if p else 'site'
    fields=f'<input type="hidden" name="page" value="{E(pid)}"><input type="hidden" name="subject" value="{E(topic)}"><label>Сообщение<textarea name="message" required rows="4"></textarea></label><label>E-mail (необязательно)<input type="email" name="email" autocomplete="email"></label>'
    if p and C.get('public_comments') and not C.get('hakanai_public_key'):fields+='<label class="check"><input type="checkbox" name="publish_permission" value="yes">Можно опубликовать отклик (без e-mail)</label>'
    if formid and not preview: form=f'<form method="post" action="{a}">{fields}<button type="submit">Отправить</button><small class="quiet">Сообщение передаётся через <a href="https://formspree.io/legal/privacy-policy/">Formspree</a>. E-mail не публикуется.</small></form>'
    else: form=f'<form>{fields}<button type="button" disabled>Отправить</button><span class="quiet">Форма пока не подключена.</span></form>'
    if not preview and not formid and not email:return ''
    if email and not formid and not preview: return f'<p class="contact"><a href="mailto:{E(email)}">Написать</a></p>'
    return f'<details class="contact"><summary>{"Оставить отклик" if p else "Написать"}</summary>{form}'+(f'<p><a href="mailto:{E(email)}">E-mail</a></p>' if email else '')+'</details>'
def counter(page,preview=False):
    code=C.get('goatcounter_code','')
    if preview:return f'<span class="counter" title="Счётчик пока не подключён">{EYE}<span>—</span></span>'
    if not code:return ''
    return f'<span class="counter" data-counter="{E(page)}" hidden aria-label="Просмотры">{EYE}<span></span></span>'
def footer(page,preview=False):
    return f'<footer><div class="footrow"><span class="footname"><img class="portrait" width="64" height="64" alt="Портрет Максима Егорова" src="{imgsrc("portrait.jpg",preview)}">{AUTHOR} · {LATIN}</span><span class="footlinks">'+('' if preview else '<a href="poems.txt">TXT</a>')+counter('TOTAL',preview)+'</span></div>'+contact(preview)+'</footer>'
def comments(p):
    path=ROOT/'comments'/(p['id']+'.json')
    if not path.is_file():return ''
    data=json.loads(path.read_text(encoding='utf-8'))
    return '<section class="approved" aria-label="Отклики">'+''.join('<div class="reply"><p>'+E(x['text'])+'</p>'+('<small>'+E(x.get('name',''))+'</small>' if x.get('name') else '')+('<p class="author-reply">'+E(x['reply'])+'</p>' if x.get('reply') else '')+'</div>' for x in data)+'</section>'
def public_feedback(p,preview=False):
    key=C.get('hakanai_public_key','')
    if not C.get('public_comments'): return ''
    if preview:
        return '<details class="public-feedback"><summary>Отклики</summary><p class="quiet">Публичные отклики: сервис ещё не подключён.</p><form><label>Имя<input disabled></label><label>Сообщение<textarea disabled></textarea></label><button disabled type="button">Опубликовать</button></form></details>'
    if not key: return contact(False,p)
    return f'<details class="public-feedback"><summary>Отклики</summary><div id="hakanai-connect"></div><script async src="https://connect.hakanai.io/embed.js" data-key="{E(key)}" data-page-id="{E(p["id"])}" data-theme="auto" data-locale="en"></script></details>'
def poem(p,preview=False,standalone=False):
    id=p['id']; title=E(p['title']); date=p['date']; head='h1' if standalone else 'h2'; title=title if standalone else f'<a href="{id}.html">{title}</a>'
    figures=''
    for j,i in enumerate(p['images']):
        src=imgsrc(i['file'],preview); cls='illustration text-image' if i.get('generated') or i['alt'].startswith(('Первоначальн','Графический')) else 'illustration'
        image_html=f'<img class="{cls}" loading="lazy" decoding="async" src="{src}" alt="{E(i["alt"])}">'
        figures+='<figure>'+ (image_html if preview else f'<a href="{src}" target="_blank" rel="noopener">{image_html}</a>')+'</figure>'
    dt=datetime.date.fromisoformat(date).strftime('%d.%m.%Y'); source=f'<a href="{E(p["source"])}">Стихи.ру</a>' if p['source'] else ''
    track=next((x for x in C['tracks'] if x.get('poem_id')==id and x.get('url')),None)
    music=f'<a href="{E(track["url"])}">♪ YouTube Music</a>' if track else ('<a href="music.html">♪ Музыка</a>' if id=='2024-01-21-6675' else '')
    verse='\n\n'.join(f'<p class="stanza">{E(block)}</p>' for block in re.split(r'\n[ \t]*\n',p['text']))
    return f'<article id="{id}" lang="{E(p["lang"])}"><{head}>{title}</{head}><div class="verse">{verse}</div>{figures}<div class="info"><time datetime="{date}">{dt}</time>{source}{music}'+counter(id+'.html',preview)+'</div>'+comments(p)+public_feedback(p,preview)+'</article>'
def music_body(preview=False):
    player=''
    links=''.join(f'<a href="{E(url)}">{E(name)} ↗</a>' for name,url in C['music_platforms'].items() if url)
    rows=[]
    for t in C['tracks']:
        if not t.get('url'):continue
        cover=t.get('cover'); cover_html=f'<img width="64" height="64" class="track-cover" loading="lazy" decoding="async" src="{imgsrc(cover,preview)}" alt="Обложка композиции «{E(t["title"])}»">' if cover else ''
        rows.append(f'<li><a class="track-link" href="{E(t["url"])}">{cover_html}<span class="track-title">{E(t["title"])}</span><span class="track-time">{E(t.get("duration",""))}</span><span class="track-arrow" aria-hidden="true">↗</span></a></li>')
    return '<section id="music" class="music"><h1>Музыка</h1><div class="platforms">'+links+'</div>'+player+'<ul class="tracks" aria-label="Композиции YouTube Music">'+''.join(rows)+'</ul></section>'
def meta(page,title,desc,lang,structured=None,image=None):
    canonical=(SITE+'/' if page=='index.html' else f'{SITE}/{page}') if SITE else ''
    text=f'<title>{E(title)}</title><meta name="description" content="{E(desc)}"><meta name="robots" content="index,follow,max-image-preview:large"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:type" content="website">'
    if canonical:text+=f'<link rel="canonical" href="{E(canonical)}"><meta property="og:url" content="{E(canonical)}">'
    if image and SITE:text+=f'<meta property="og:image" content="{E(SITE+"/assets/images/"+image)}">'
    if structured:text+='<script type="application/ld+json">'+json.dumps(structured,ensure_ascii=False).replace('<','\\u003c')+'</script>'
    return text
def html(page,title,desc,body,lang='ru',structured=None,image=None,preview=False):
    style='<style>'+CSS+'</style>' if preview else '<link rel="stylesheet" href="assets/style.css">';script='<script>'+JS+'</script>' if preview else '<script src="assets/theme.js" defer></script>'
    analytics='';code=C.get('goatcounter_code','')
    if code and not preview:
        endpoint='https://'+code+'.goatcounter.com'; analytics=f'<script data-goatcounter="{E(endpoint)}/count" async src="https://gc.zgo.at/count.js"></script><script>window.addEventListener("load",function(){{if(!window.fetch)return;var els=document.querySelectorAll("[data-counter]");Array.prototype.forEach.call(els,function(el){{fetch({json.dumps(endpoint)}+"/counter/"+encodeURIComponent(el.getAttribute("data-counter")==="TOTAL"?"TOTAL":(window.goatcounter&&window.goatcounter.get_data?window.goatcounter.get_data().p:location.pathname))+".json").then(function(r){{return r.json()}}).then(function(d){{if(d.count!==undefined){{el.lastElementChild.textContent=d.count;el.hidden=false}}}}).catch(function(){{}})}})}})</script>'
    return '<!doctype html><html lang="'+E(lang)+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+meta(page,title,desc,lang,structured,image)+style+'</head><body>'+header(preview)+body+footer(page,preview)+script+analytics+'</body></html>'
def save(name,content):(OUT/name).write_text(content,encoding='utf-8')
who={'@type':'Person','name':AUTHOR,'alternateName':LATIN,'sameAs':[STIH]+[u for u in C['music_platforms'].values() if u]}
for i,p in enumerate(P):
    id=p['id']; page=id+'.html'; name=p['title']; desc=' / '.join([l for l in p['text'].splitlines() if l.strip()][:3]); ld={'@context':'https://schema.org','@type':'CreativeWork','genre':'Poetry','name':name,'author':who,'inLanguage':p['lang'],'datePublished':p['date'],'text':p['text']}
    if p['source']:ld['isBasedOn']=p['source']
    if SITE:
        ld['url']=SITE+'/'+page
        if p['images']:ld['image']=[SITE+'/assets/images/'+x['file'] for x in p['images']]
    prev=f'<a href="{P[i-1]["id"]}.html">← {E(P[i-1]["title"])}</a>' if i else '<span></span>'; nex=f'<a href="{P[i+1]["id"]}.html">{E(P[i+1]["title"])} →</a>' if i<len(P)-1 else '<span></span>'
    save(page,html(page,f'{name} — {AUTHOR} · {LATIN}',desc,'<main class="standalone"><a class="return" href="index.html#toc">← К списку</a>'+poem(p,standalone=True)+'<div class="pager">'+prev+nex+'</div><a class="return" href="index.html#toc">↑ Все тексты</a></main>',p['lang'],ld,next((x['file'] for x in p['images'] if x.get('generated')),p['images'][0]['file'] if p['images'] else None)))
def index_body(preview=False):
    entries=''.join(f'<li><a href="{p["id"]}.html">{E(p["title"])}</a><time datetime="{p["date"]}">{p["date"][:4]}</time></li>' for p in P)
    return '<main id="top" class="catalog"><h1 class="sr">Стихотворения — Максим Егоров · Maxim Egorov</h1><ul id="toc" class="catalog-list">'+entries+'</ul></main>'
save('index.html',html('index.html',AUTHOR+' · '+LATIN+' — стихотворения','Стихотворения Максима Егорова. Поэзия на русском и французском языках.',index_body(),structured={'@context':'https://schema.org','@type':'CollectionPage','name':AUTHOR,'author':who,'hasPart':[{'@type':'CreativeWork','name':p['title'],'url':(SITE+'/' if SITE else '')+p['id']+'.html'} for p in P]}))
save('music.html',html('music.html','Музыка — '+LATIN,'Музыкальные произведения Максима Егорова (MEG).','<main class="standalone"><a class="return" href="index.html">← К списку</a>'+music_body()+'</main>'))
save('poems.txt','\n\n'+'\n\n'.join(f'{p["title"]}\n{p["text"]}\n{p["date"]}\n{p["source"]}' for p in P))
save('poems.json',json.dumps(P,ensure_ascii=False,indent=2))
save('music.json',json.dumps(C['tracks'],ensure_ascii=False,indent=2))
save('robots.txt','User-agent: *\nAllow: /\n'+(f'Sitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/sitemap.txt\n' if SITE else ''))
if SITE: save('d5294d17e4c95f01efbf2d84249ffd40.txt','d5294d17e4c95f01efbf2d84249ffd40')
if SITE:
    ns='http://www.sitemaps.org/schemas/sitemap/0.9'; imns='http://www.google.com/schemas/sitemap-image/1.1';ET.register_namespace('',ns);ET.register_namespace('image',imns); root=ET.Element('{'+ns+'}urlset')
    for page,imgs in [('index.html',[]),('music.html',[{'file':t['cover']} for t in C['tracks'] if t.get('cover')])]+[(p['id']+'.html',p['images']) for p in P]:
        u=ET.SubElement(root,'{'+ns+'}url');ET.SubElement(u,'{'+ns+'}loc').text=SITE+('/' if page=='index.html' else '/'+page)
        for i in imgs:ET.SubElement(ET.SubElement(u,'{'+imns+'}image'),'{'+imns+'}loc').text=SITE+'/assets/images/'+i['file']
    ET.ElementTree(root).write(OUT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
    save('sitemap.txt','\n'.join(u.find('{'+ns+'}loc').text for u in root)+'\n')
if '--preview' in __import__('sys').argv:
    sections=[('home',index_body(True)),('music-page','<main class="standalone"><a class="return" href="index.html">← К списку</a>'+music_body(True)+'</main>')]
    for i,p in enumerate(P):
        prev=f'<a href="{P[i-1]["id"]}.html">← {E(P[i-1]["title"])}</a>' if i else '<span></span>'
        nex=f'<a href="{P[i+1]["id"]}.html">{E(P[i+1]["title"])} →</a>' if i<len(P)-1 else '<span></span>'
        sections.append((p['id'],'<main class="standalone"><a class="return" href="index.html">← К списку</a>'+poem(p,True,True)+'<div class="pager">'+prev+nex+'</div><a class="return" href="index.html">↑ Все тексты</a></main>'))
    body=''.join(f'<div class="preview-page" id="page-{key}">{content}</div>' for key,content in sections)
    preview=html('index.html',AUTHOR+' · '+LATIN,'Стихотворения',body,preview=True)
    preview=preview.replace('href="#top"','href="#page-home"').replace('href="#music"','href="#page-music-page"').replace('href="index.html#toc"','href="#page-home"').replace('href="index.html"','href="#page-home"').replace('href="music.html"','href="#page-music-page"')
    preview=re.sub(r'href="(\d{4}-\d{2}-\d{2}-[^".]+)\.html"',r'href="#page-\1"',preview)
    preview=preview.replace('</head>','<style>.preview-page[hidden]{display:none!important}.preview-page{scroll-margin-top:0}</style></head>')
    preview=preview.replace('</body>', '<script>(function(){var pages=document.querySelectorAll(\'.preview-page\');function show(key){key=key||location.hash.slice(1)||\'page-home\';if(!document.getElementById(key))key=\'page-home\';for(var i=0;i<pages.length;i++){pages[i].hidden=pages[i].id!==key;}if(key!==\'page-music-page\'){var frames=document.querySelectorAll(\'.player iframe\');for(var j=0;j<frames.length;j++){var button=frames[j].parentNode.querySelector(\'.play\');frames[j].remove();if(button)button.hidden=false;}}window.scrollTo(0,0);}document.addEventListener(\'click\',function(e){var a=e.target.closest&&e.target.closest(\'a[href^="#page-"]\');if(!a)return;e.preventDefault();var key=a.getAttribute(\'href\').slice(1);try{location.hash=key}catch(err){}show(key);});window.addEventListener(\'hashchange\',function(){show()});show();})();</script></body>')
    (ROOT.parent/'egorov_preview_v8.html').write_text(preview,encoding='utf-8')
print(f'Built {len(P)} poems, {len(list(OUT.glob("*.html")))} HTML pages')
