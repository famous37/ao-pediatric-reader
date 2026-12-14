#!/usr/bin/env python3
"""Presentation-only AO-style navigation; verified source site is immutable."""
import sys, os, re, html, json, shutil, hashlib, posixpath
from pathlib import Path
from urllib.parse import urlsplit, unquote
from collections import defaultdict
from bs4 import BeautifulSoup

REGIONS=[('proximal-humerus','Проксимальний відділ плечової кістки','Proximal humerus'),('humeral-shaft','Діафіз плечової кістки','Humeral shaft'),('distal-humerus','Дистальний відділ плечової кістки','Distal humerus'),('proximal-forearm','Проксимальний відділ передпліччя','Proximal forearm'),('forearm-shaft','Діафізи кісток передпліччя','Forearm shaft'),('distal-forearm','Дистальний відділ передпліччя','Distal forearm'),('proximal-femur','Проксимальний відділ стегнової кістки','Proximal femur'),('femoral-shaft','Діафіз стегнової кістки','Femoral shaft'),('distal-femur','Дистальний відділ стегнової кістки','Distal femur'),('proximal-tibia','Проксимальний відділ великогомілкової кістки','Proximal tibia'),('tibial-shaft','Діафізи кісток гомілки','Tibial shaft'),('distal-tibia-fibula','Дистальний відділ кісток гомілки','Distal tibia and fibula')]
NAMES={r:(u,e) for r,u,e in REGIONS}
SRC='https://surgeryreference.aofoundation.org/orthopedic-trauma/pediatric-trauma'
E=lambda s:html.escape(str(s),quote=True)
T=lambda lang,u,e:u if lang=='uk' else e

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def soup(p):return BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser')
def rel(page,target):return posixpath.relpath(target,posixpath.dirname(page) or '.')
def local(page,href):
    u=urlsplit(href)
    if u.scheme or u.netloc or not u.path:return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(page),unquote(u.path)))
def region_page(r,lang):return f'navigation/{lang}/{r}.html'
def home(lang):return 'ua/index.html' if lang=='uk' else 'en/index.html'
def search_page(lang):return 'ua/fulltext-v100.html' if lang=='uk' else 'en/search.html'
def name(r,lang):return NAMES[r][0 if lang=='uk' else 1]
def alt(p,lang):
    p=p.removesuffix('.uk.html').removesuffix('.html')
    return p+('.uk.html' if lang=='uk' else '.html')
def a(page,target,label,cls=''):
    return f'<a class="{E(cls)}" href="{E(rel(page,target))}">{E(label)}</a>'
def write(root,p,s):
    dest=root/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(s,encoding='utf-8')
def title(node):return node.get_text(' ',strip=True) if node else ''
def top(page,lang,other):
    return '<div class="sr-top"><div class="sr-top-inner">'+a(page,home(lang),'AO Pediatric','sr-brand')+'<span class="sr-top-sub">'+E(T(lang,'Дитяча травматологія','Pediatric trauma'))+'</span><nav aria-label="'+T(lang,'Основна навігація','Main navigation')+'">'+a(page,home(lang),T(lang,'Анатомія','Anatomy'))+a(page,f'navigation/{lang}/topics.html',T(lang,'Загальні принципи','Principles'))+a(page,search_page(lang),T(lang,'Пошук','Search'))+a(page,other,'EN' if lang=='uk' else 'UA','sr-language')+'</nav></div></div>'
def crumb(page,lang,items):
    return '<nav class="sr-crumb" aria-label="'+T(lang,'Шлях навігації','Breadcrumb')+'">'+a(page,home(lang),T(lang,'Головна','Home'))+''.join('<span aria-hidden="true">›</span>'+ (a(page,p,l) if p else '<span aria-current="page">'+E(l)+'</span>') for p,l in items)+'</nav>'
def steps(page,lang,r=None,card=None,stage=1):
    vals=[(home(lang),T(lang,'Анатомія','Anatomy')),(region_page(r,lang) if r else None,T(lang,'Діагноз','Diagnosis')),(card['links'][lang][1] if card else None,T(lang,'Показання','Indications')),(card['links'][lang][1]+'#ao-treatment-options' if card else None,T(lang,'Лікування','Treatment'))]
    out=[]
    for i,(p,l) in enumerate(vals,1):
        cl='sr-step'+(' sr-active' if i==stage else '')
        # Anchor exists on every mapped indication page; use a plain label when unavailable.
        if p:
            path,sep,frag=p.partition('#'); href=rel(page,path)+(sep+frag if sep else '')
            out.append(f'<a class="{cl}" href="{E(href)}"'+(' aria-current="step"' if i==stage else '')+f'><b>{i}</b>{E(l)}</a>')
        else:out.append(f'<span class="{cl}"><b>{i}</b>{E(l)}</span>')
    return '<nav class="sr-steps" aria-label="'+T(lang,'Клінічний маршрут','Clinical pathway')+'">'+''.join(out)+'</nav>'
def footer(lang):
    return '<footer class="sr-footer">'+E(T(lang,'Українська редакція AO Pediatric. Незалежне клінічне рецензування не завершено; звіряйте клінічно значущі рішення з оригіналом.','AO Pediatric Ukrainian edition. Independent clinical review is pending; consult the original for clinical decisions.'))+' · <a href="'+SRC+'">AO Surgery Reference</a></footer>'
def shell(page,lang,label,body,other):
    return '<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+E(label)+' | AO Pediatric</title><link rel="stylesheet" href="'+rel(page,'navigation/reader.css')+'"></head><body class="sr-nav-page">'+top(page,lang,other)+'<main class="sr-container">'+body+'</main>'+footer(lang)+'</body></html>'
def heading(label,desc=''):
    return '<div class="sr-heading"><h1>'+E(label)+'</h1>'+('<p>'+E(desc)+'</p>' if desc else '')+'</div>'

def schematic(page,lang):
    # Original, deliberately schematic navigation graphic, not a diagnostic illustration.
    pts=[(77,95),(66,128),(55,164),(48,178),(39,211),(30,246),(120,222),(123,273),(126,323),(127,340),(130,390),(132,438)]
    lines='<g fill="none" stroke="#8198a5" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"><path d="M78 94L55 165L30 246 M172 94L195 165L220 246 M120 222L126 323L132 438 M130 222L145 323L152 438"/><path stroke-width="6" d="M55 165L39 246 M195 165L211 246 M126 323L119 438 M145 323L139 438 M78 94L125 108L172 94 M125 73V213"/><path stroke-width="4" d="M95 112Q125 130 155 112 M91 128Q125 146 159 128 M89 144Q125 163 161 144 M94 161Q125 181 156 161 M100 179Q125 196 150 179"/><path fill="#d9e3e8" stroke-width="3" d="M99 202Q88 226 112 234L125 219L138 234Q162 226 151 202Z"/><ellipse fill="#d9e3e8" stroke-width="3" cx="125" cy="47" rx="27" ry="33"/><path stroke-width="5" d="M30 246L19 261 M220 246L231 261 M132 438L112 448 M152 438L172 448"/></g>'
    spots=[]
    for i,((r,_,_), (x,y)) in enumerate(zip(REGIONS,pts),1):
        spots.append(f'<a href="{E(rel(page,region_page(r,lang)))}" aria-label="{E(name(r,lang))}"><title>{E(name(r,lang))}</title><circle cx="{x}" cy="{y}" r="13"/><text x="{x}" y="{y+4}">{i}</text></a>')
    return '<svg class="sr-skeleton" viewBox="0 0 250 466" xmlns="http://www.w3.org/2000/svg" aria-label="'+T(lang,'Схема вибору анатомічної ділянки','Anatomical region selector')+'" role="group">'+lines+''.join(spots)+'</svg>'

def home_html(page,lang):
    def group(rows,offset,label):
        return '<div class="sr-limb"><h2>'+E(label)+'</h2>'+''.join('<a class="sr-region" href="'+E(rel(page,region_page(r,lang)))+'"><b>'+str(i)+'</b><span>'+E(name(r,lang))+'</span><span aria-hidden="true">›</span></a>' for i,(r,_,_) in enumerate(rows,offset))+'</div>'
    search='<form class="sr-search" action="'+rel(page,search_page(lang))+'" method="get"><label class="sr-only" for="sr-q">'+T(lang,'Пошук','Search')+'</label><input id="sr-q" type="search" name="q" placeholder="'+T(lang,'Перелом, код AO/OTA, методика…','Fracture, AO/OTA code, technique…')+'" required maxlength="300"><input type="hidden" name="lang" value="'+lang+'"><button>'+T(lang,'Знайти','Search')+'</button></form>'
    body=crumb(page,lang,[(None,T(lang,'Дитяча травматологія','Pediatric trauma'))])+steps(page,lang)+heading(T(lang,'Дитяча травматологія','Pediatric trauma'),T(lang,'Оберіть анатомічну ділянку','Select an anatomical region'))+search+'<div class="sr-anatomy">'+group(REGIONS[:6],1,T(lang,'Верхня кінцівка','Upper limb'))+'<div class="sr-figure">'+schematic(page,lang)+'</div>'+group(REGIONS[6:],7,T(lang,'Нижня кінцівка','Lower limb'))+'</div><div class="sr-secondary">'+a(page,f'navigation/{lang}/topics.html',T(lang,'Загальні принципи та базові методики','Principles and basic techniques'),'sr-button')+a(page,'ua/glossary.html',T(lang,'Термінологія','Terminology'),'sr-button')+a(page,'ua/bibliography-v81.html',T(lang,'Література','References'),'sr-button')+'</div>'
    return shell(page,lang,T(lang,'Дитяча травматологія','Pediatric trauma'),body,home('en' if lang=='uk' else 'uk'))

def main():
    source=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();css=Path(sys.argv[3]);assert source.is_dir() and not out.exists() and source!=out
    shutil.copytree(source,out)
    write(out,'navigation/reader.css',css.read_text(encoding='utf-8'))
    # Source paired index: authoritative titles and exact path pairs.
    raw=(source/'ua/fulltext-data.js').read_text(encoding='utf-8');rows=json.loads(raw.split('=',1)[1].strip().removesuffix(';'));assert len(rows)==963
    meta={}; original={}; stagepaths={}; regional=defaultdict(list); topics=[]
    for row in rows:
        uk,en,section,ut,et=row[:5];assert (source/uk).is_file() and (source/en).is_file()
        h=soup(source/uk);head=h.find('header');hrefs=[a.get('href','') for a in head.find_all('a')] if head else []
        origin=next((v for v in hrefs if v.startswith(SRC)),None)
        if origin:
            parts=urlsplit(origin).path.removeprefix(urlsplit(SRC).path).strip('/').split('/')
        elif uk.startswith('pages/pediatric-trauma/'):
            parts=uk.removeprefix('pages/pediatric-trauma/').removesuffix('.uk.html').split('/')
        else:parts=[]
        r=parts[0] if parts and parts[0] in NAMES else None
        # Original source URL is the source of fracture-group relationships.
        key='/'.join(parts[:2]) if r and len(parts)>1 else None
        for lang,path,t in [('uk',uk,ut),('en',en,et)]:
            meta[path]={'lang':lang,'title':t,'r':r,'parts':parts,'other':en if lang=='uk' else uk,'key':key}
            if origin:original[(lang,urlsplit(origin).path.rstrip('/'))]=path
        if r:regional[r].append((uk,en,ut,et,parts))
        else:topics.append((uk,en,ut,et,parts))
    cards=defaultdict(list); cardkeys={}; cardpaths={}; count=0
    for r,_,_ in REGIONS:
        p='catalog/'+r+'.html';h=soup(source/p)
        for c in h.select('article.diagnosis-card'):
            img=c.find('img');anchors=c.select('nav a');assert len(anchors)==2 and img
            targets=[local(p,x['href']) for x in anchors];assert all(targets)
            links={lang:[alt(t,lang) for t in targets] for lang in ('uk','en')}
            assert all(t in meta for ts in links.values() for t in ts), (r,c.get('id'),links)
            code=title(c.find('h2'));code_match=re.match(r'^([\d]{2}[a-z]?-\w(?:/\d+(?:\.\d+)?[A-Za-z]?)?(?:\s+(?:I{1,3}|IV)(?:\s+and\s+IV)?)?)\b',code)
            code=code_match.group(1) if code_match else ''
            def fracture_title(lang):
                target=links[lang][0]; label=meta[target]['title'].strip()
                if label.casefold() in {'визначення','вибір лікування','definition','treatment options'}:
                    label=title(soup(source/target).find('h1'))
                label=re.sub(r'\s*[—–-]\s*(?:визначення|definition)\s*$','',label,flags=re.I).strip()
                assert label and label.casefold() not in {'визначення','definition'},target
                return label
            uk_title=fracture_title('uk');en_title=fracture_title('en');key=meta[links['uk'][0]]['key']
            # Categories match the source regional headings; use only explicit code prefixes/slug.
            k=(c.get('id') or '').lower();g='other'
            group_code=code or img.get('alt','')
            if 'epiphyseal' in k or 'epiphysiolysis' in k or 'epi-metaphyseal' in k or re.search(r'-E(?:/|$)',group_code):g='epi'
            elif 'metaphyseal' in k or re.search(r'-M(?:/|$)',group_code):g='meta'
            elif r in {'humeral-shaft','forearm-shaft','femoral-shaft','tibial-shaft'}:g='shaft'
            if r=='distal-forearm':
                bone='radius' if k.startswith('23r-') else 'ulna' if k.startswith('23u-') else 'both'
                g=g+'-'+bone
            elif r=='proximal-forearm':
                if 'monteggia' in k or 'radial-head-neck-olecranon' in k:g='both'
                else:g=g+('-radius' if k.startswith('21r-') else '-ulna' if k.startswith('21u-') else '-both')
            elif r=='distal-tibia-fibula':
                if k.startswith('distal-tibia-'):g=g+'-tibia'
                elif k.startswith('distal-fibula-'):g=g+'-fibula'
                else:g='ligament'
            elif r=='forearm-shaft':
                if 'monteggia' in k or k.startswith('22u-d-6') or k.startswith('22u-d-21r'):g='both'
                else:g='radius' if k.startswith('22r-') else 'ulna' if k.startswith('22u-') else 'both'
            elif r=='tibial-shaft':g='fibula' if k=='fibula' else 'tibia'
            image=local(p,img['src']);assert image and (source/image).is_file()
            card={'r':r,'id':c.get('id'),'key':key,'group':g,'code':code,'titles':{'uk':uk_title,'en':en_title},'image':image,'links':links};cards[r].append(card);count+=1
            if key:cardkeys[key]=card
            for lang in ('uk','en'):
                for i,t in enumerate(links[lang]):cardpaths[t]=(card,2 if i==0 else 3)
    assert count==121 and len(cardpaths)==484, (count,len(cardpaths))
    # Build new static landing pages and regional fracture cards.
    for lang in ('uk','en'):
        write(out,home(lang),home_html(home(lang),lang))
        for r,_,_ in REGIONS:
            page=region_page(r,lang);other=region_page(r,'en' if lang=='uk' else 'uk');body=crumb(page,lang,[(None,name(r,lang))])+steps(page,lang,r,stage=2)+heading(name(r,lang),T(lang,'Оберіть тип перелому','Select fracture type'))
            groups=[('epi','Епіфізарні та епіметафізарні переломи','Epiphyseal and epimetaphyseal'),('meta','Метафізарні переломи','Metaphyseal'),('shaft','Діафізарні переломи','Diaphyseal'),('other','Інші ушкодження','Other injuries')]
            if r=='distal-forearm':groups=[('meta-both','Метафізарні переломи обох кісток','Metaphyseal both bones'),('meta-radius','Метафізарні переломи променевої кістки','Metaphyseal radius'),('meta-ulna','Метафізарні переломи ліктьової кістки','Metaphyseal ulna'),('epi-both','Епіфізарні переломи обох кісток','Epiphyseal both bones'),('epi-radius','Епіфізарні переломи променевої кістки','Epiphyseal radius'),('epi-ulna','Епіфізарні переломи ліктьової кістки','Epiphyseal ulna')]
            elif r=='proximal-forearm':groups=[('epi-radius','Променева кістка — епіфізарні переломи','Radius, epiphyseal'),('meta-radius','Променева кістка — метафізарні переломи','Radius, metaphyseal'),('meta-ulna','Ліктьова кістка — метафізарні переломи','Ulna, metaphyseal'),('both','Ушкодження обох кісток','Both bone injuries')]
            elif r=='distal-tibia-fibula':groups=[('meta-tibia','Метафіз великогомілкової кістки','Metaphyseal tibia'),('meta-fibula','Метафіз малогомілкової кістки','Metaphyseal fibula'),('epi-tibia','Епіфіз великогомілкової кістки','Epiphyseal tibia'),('epi-fibula','Епіфіз малогомілкової кістки','Epiphyseal fibula'),('ligament','Ушкодження кісточок і зв’язок','Malleolar and ligament injuries')]
            elif r=='forearm-shaft':groups=[('both','Обидві кістки','Both bones'),('radius','Променева кістка','Radius'),('ulna','Ліктьова кістка','Ulna')]
            elif r=='tibial-shaft':groups=[('tibia','Великогомілкова кістка','Tibia'),('fibula','Малогомілкова кістка','Fibula')]
            assert set(c['group'] for c in cards[r]) <= {g[0] for g in groups}, (r,[c['group'] for c in cards[r]])
            body+='<nav class="sr-local-nav" aria-label="'+T(lang,'Розділи модуля','Module sections')+'">'+''.join(f'<a href="#{g}">{E(T(lang,u,e))}</a>' for g,u,e in groups if any(c['group']==g for c in cards[r]))+'<a href="#clinical-resources">'+T(lang,'Клінічні матеріали','Clinical resources')+'</a></nav>'
            for key,u,e in groups:
                cs=[c for c in cards[r] if c['group']==key]
                if not cs:continue
                body+='<section class="sr-section" id="'+key+'"><h2>'+T(lang,u,e)+'</h2><div class="sr-card-grid">'
                for c in cs:
                    definition,indications=c['links'][lang];label=c['titles'][lang];code=c['code']
                    body+='<article class="sr-card"><a class="sr-card-image" href="'+E(rel(page,definition))+'"><img loading="lazy" src="'+E(rel(page,c['image']))+'" alt="'+E(label)+'"></a><div class="sr-card-body">'+('<span class="sr-code">'+E(code)+'</span>' if code and not label.startswith(code) else '')+'<h3>'+a(page,definition,label)+'</h3><div class="sr-card-actions">'+a(page,definition,T(lang,'Визначення','Definition'),'sr-button')+a(page,indications,T(lang,'Вибір лікування','Treatment options'),'sr-button sr-primary')+'</div></div></article>'
                body+='</div></section>'
            body+='<section class="sr-section" id="clinical-resources"><h2>'+T(lang,'Клінічні матеріали','Clinical resources')+'</h2><div class="sr-resource-grid">'
            for seg,u,e in [('further-reading','Анатомія, діагностика та додаткові матеріали','Anatomy, assessment and further reading'),('approach','Хірургічні доступи','Approaches'),('preparation','Підготовка та укладання','Patient preparation')]:
                rr=[x for x in regional[r] if len(x[4])>=3 and x[4][1]==seg];
                if rr:body+='<details class="sr-resource" open><summary>'+T(lang,u,e)+'</summary><ul>'+''.join('<li>'+a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3])+'</li>' for x in rr)+'</ul></details>'
            body+='</div>'+a(page,'pages/pediatric-trauma/'+r+('.uk.html' if lang=='uk' else '.html'),T(lang,'Огляд модуля та автори','Module overview and authors'))+'</section>'
            write(out,page,shell(page,lang,name(r,lang),body,other))
        page=f'navigation/{lang}/topics.html';body=crumb(page,lang,[(None,T(lang,'Загальні принципи','Principles'))])+heading(T(lang,'Загальні принципи','Principles'),T(lang,'Клінічні матеріали та базові техніки','Clinical resources and basic techniques'))
        for seg,u,e in [('further-reading','Основи дитячої травматології','Essentials of pediatric trauma'),('basic-technique','Базові хірургічні техніки','Basic surgical techniques')]:
            rr=[x for x in topics if x[4] and x[4][0]==seg];body+='<section class="sr-section"><h2>'+T(lang,u,e)+'</h2><div class="sr-topic-grid">'+''.join(a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3],'sr-topic') for x in rr)+'</div></section>'
        write(out,page,shell(page,lang,T(lang,'Загальні принципи','Principles'),body,f'navigation/{"en" if lang=="uk" else "uk"}/topics.html'))
    # Landing and old start links remain valid; language route is explicit.
    write(out,'index.html',home_html('index.html','uk'));write(out,'start.html',home_html('start.html','uk'))
    # Preserve source clinical main exactly except an anchor/optional link inserted before it.
    n=0
    for path,m in meta.items():
        p=out/path;old=p.read_text(encoding='utf-8');lang=m['lang'];r=m['r'];card_stage=cardpaths.get(path);card=card_stage[0] if card_stage else cardkeys.get(m['key']);stage=card_stage[1] if card_stage else (4 if card else (2 if r else 1))
        items=[]
        if r:items.append((region_page(r,lang),name(r,lang)))
        if card and stage==4:items.append((card['links'][lang][1],card['titles'][lang]))
        items.append((None,T(lang,'Визначення','Definition') if card_stage and stage==2 else T(lang,'Вибір лікування','Treatment options') if card_stage and stage==3 else m['title']))
        extra=top(path,lang,m['other'])+'<div class="sr-article-nav">'+crumb(path,lang,items)+steps(path,lang,r,card,stage)
        if card:extra+='<nav class="sr-local-nav">'+a(path,card['links'][lang][0],T(lang,'Визначення перелому','Fracture definition'))+a(path,card['links'][lang][1],T(lang,'Методи лікування','Treatment options'))+'</nav>'
        extra+='</div>'
        # Strip only technical header metadata; preserve authors, navigation to source and clinical cautions.
        match=re.search(r'<body\b[^>]*>',old,re.I);assert match,path
        old=old[:match.end()]+extra+old[match.end():]
        old=old.replace('</head>','<link rel="stylesheet" href="'+rel(path,'navigation/reader.css')+'"></head>',1)
        hmatch=re.search(r'<header\b[^>]*>.*?</header>',old,re.S|re.I)
        if hmatch:
            header=BeautifulSoup(hmatch.group(0),'html.parser').header
            for tag in header.find_all(['p','small'],recursive=False):
                tx=title(tag);low=tx.lower()
                if tag.get('class') and 'figure-meta' in tag['class'] or (re.search(r'(\bv\d+\b|\brc\b|локальн(ий|ого) читач|офлайн|наявність ілюстрацій перевірено|українська навігація|локальні файли|illustrations available)',low,re.I) and not re.search(r'автор|editor|author|показан|застереж|contraindicat',low,re.I)):
                    tag.decompose()
            for link in header.select('a'):
                href=link.get('href','');target=local(path,href)
                if target in ['index.html','ua/index.html','supplement/index.html','start.html']:
                    link['href']=rel(path,home(lang));link.string=T(lang,'Анатомія','Anatomy')
                elif 'image-catalog' in href:link.decompose()
            # Remove duplicated home-only links but keep source, paired language, and clinical navigation.
            seen={rel(path,home(lang)),rel(path,m['other'])}
            for link in header.select('a'):
                href=link.get('href','');
                if href in seen:link.decompose()
                else:seen.add(href)
            if r and len(m['parts'])==1:
                l=BeautifulSoup(a(path,region_page(r,lang),T(lang,'Обрати тип перелому','Choose fracture type'),'sr-button sr-primary'),'html.parser').a;header.append(l)
            old=old[:hmatch.start()]+str(header)+old[hmatch.end():]
        if card_stage and stage==3:old=re.sub(r'(<main\b[^>]*>)',r'\1<span id="ao-treatment-options"></span>',old,count=1,flags=re.I)
        # Preserve source clinical main bytes (the only insertion is a navigation anchor).
        original_main=re.search(r'<main\b[^>]*>.*?</main>',p.read_text(encoding='utf-8'),re.S|re.I)
        result_main=re.search(r'<main\b[^>]*>.*?</main>',old,re.S|re.I)
        assert original_main and result_main and original_main.group(0)==result_main.group(0).replace('<span id="ao-treatment-options"></span>',''),path
        old=old.replace('</body>',footer(lang)+'</body>',1)
        write(out,path,old);n+=1
    assert n==1926
    # Keep search behavior, remove purely technical wording on search landing.
    p=out/'ua/fulltext-v100.html';h=soup(p);h.head.append(h.new_tag('link',rel='stylesheet',href='../navigation/reader.css'));h.body.insert(0,BeautifulSoup(top('ua/fulltext-v100.html','uk','en/search.html'),'html.parser'))
    for x in h.select('header > p, #search-form + p.hint'):x.decompose()
    h.select_one('#status').string='Введіть клінічний термін або код класифікації.'
    write(out,'ua/fulltext-v100.html',str(h))
    page='ua/fulltext-v100.js';js=(source/page).read_text(encoding='utf-8')
    js=js.replace('Не вдалося завантажити локальний індекс.','Пошук тимчасово недоступний.').replace('Знайдено ${found.length} пар сторінок. Показано ${shown}.','Знайдено: ${found.length}. Показано: ${shown}.').replace('Індекс готовий: ${index.length} пар сторінок.','Введіть клінічний термін або код класифікації.')
    write(out,page,js)
    # English search interface reuses the same canonical search index.
    p=out/'ua/fulltext-v100.html';h=soup(p)
    for x in h.select('header > nav'):x.decompose()
    write(out,'ua/fulltext-v100.html',str(h))
    h.html['lang']='en'
    h.select_one('.sr-top').replace_with(BeautifulSoup(top('en/search.html','en','ua/fulltext-v100.html'),'html.parser'))
    h.title.string='AO Pediatric · Full-text search'
    labels={'Повнотекстовий пошук':'Full-text search','Клінічний термін, методика або класифікаційний код':'Clinical term, technique or classification code','Наприклад: фізарний місток':'Example: physeal bridge','Мова пошуку':'Search language','Клінічний розділ':'Clinical section','Усі розділи':'All sections','Українська + English':'Ukrainian + English','Українська':'Ukrainian','Знайти':'Search','Очистити':'Clear','Результати пошуку':'Search results','Показати наступні 30 результатів':'Show next 30 results','Введіть клінічний термін або код класифікації.':'Enter a clinical term or classification code.','Для пошуку потрібно увімкнути JavaScript. Зміст доступний без нього.':'Enable JavaScript to search. Anatomical navigation remains available without it.','Робочий переклад. Незалежна клінічна верифікація не завершена. Пошук не відновлює відсутні фрагменти джерела.':'Working translation. Independent clinical review is pending. Search cannot recover missing source passages.'}
    for node in list(h.find_all(string=True)):
        if node.strip() in labels:node.replace_with(labels[node.strip()])
    for node in h.find_all(True):
        for attr in ('placeholder','aria-label'):
            if node.get(attr) in labels:node[attr]=labels[node[attr]]
    for node in h.select('head script[src],head link[href]'):
        attr='src' if node.name=='script' else 'href';v=node[attr]
        if not v.startswith('../'):node[attr]='../ua/'+v.removeprefix('./')
        if v=='fulltext-v100.js':node[attr]='search.js'
    write(out,'en/search.html',str(h))
    # Keep query and filters when changing the search interface language.
    js=(out/'ua/fulltext-v100.js').read_text(encoding='utf-8')
    js=js.replace("const initial=readState", "const switcher=document.querySelector('.sr-language');function updateSwitch(){if(!switcher)return;const u=new URL(switcher.getAttribute('href'),location.href);u.search=stateParams(q.value,l.value,s.value).toString();switcher.href=u.href;}\nconst initial=readState")
    js=js.replace("s.value=initial.section;", "s.value=initial.section;updateSwitch();").replace("function remember(){", "function remember(){updateSwitch();")
    write(out,'ua/fulltext-v100.js',js)
    for u,e in {'Пошук тимчасово недоступний.':'Search is temporarily unavailable.','Знайдено: ':'Found: ','. Показано: ':'. Showing: ','Введіть клінічний термін або код класифікації.':'Enter a clinical term or classification code.','Введіть пошуковий запит.':'Enter a search query.','Мовні версії документа':'Article languages'}.items():js=js.replace(u,e)
    section_names={r:e for r,u,e in REGIONS}
    section_names.update({'further-reading':'Further reading','basic-technique':'Basic techniques'})
    js=js.replace('const index=prepare', 'const sectionNames='+json.dumps(section_names)+';function sectionLabel(key){const row=window.AO_FULLTEXT.find(r=>r[2]===key);const path=row?row[1]:"";const region=Object.keys(sectionNames).find(k=>path.includes("/"+k+"/")||path.endsWith("/"+k+".html"));return region?sectionNames[region]:key;}\nconst index=prepare')
    js=js.replace('o.textContent=name;','o.textContent=sectionLabel(name);').replace('g.textContent=r[2];','g.textContent=sectionLabel(r[2]);')
    write(out,'en/search.js',js)
    # Bibliography: retain primary URL, title, ordering and original anchor ID; omit verification logs.
    page='ua/bibliography-v81.html';h=soup(source/page);refs=h.select('ol > li');assert len(refs)==381
    body=crumb(page,'uk',[(None,'Література')])+heading('Література','Клінічні настанови, дослідження та джерела')+'<ol class="sr-references">'
    for item in refs:
        link=item.find('a',recursive=False);assert link and link.get('href','').startswith(('https://','http://'))
        body+='<li id="'+E(item.get('id',''))+'"><a href="'+E(link['href'])+'" rel="noreferrer">'+E(title(link))+'</a></li>'
    body+='</ol>';write(out,page,shell(page,'uk','Література',body,'en/index.html'))
    page='ua/glossary.html';h=soup(source/page);table=h.find('table');assert table
    body=crumb(page,'uk',[(None,'Термінологія')])+heading('Термінологія EN–UA','Клінічні терміни та їхні українські відповідники')+'<p>Враховуйте клінічний контекст; це редакційний словник, а не офіційний словник AO.</p><div class="sr-table">'+str(table)+'</div>';write(out,page,shell(page,'uk','Термінологія',body,'en/index.html'))
    page='ua/release-v100.html';body=crumb(page,'uk',[(None,'Про редакцію')])+heading('Про українську редакцію')+'<p>Український переклад матеріалів AO Surgery Reference з дитячої травматології. Незалежне клінічне рецензування ще не завершено.</p><p>У деяких статтях джерельний текст показань або деталей ілюстрацій відсутній. Відсутність тексту не означає відсутності клінічних показань. Звіряйте клінічні рішення з актуальним оригіналом.</p><p><a href="'+SRC+'">Оригінал AO Surgery Reference</a> · '+a(page,'ua/bibliography-v81.html','Література')+'</p>';write(out,page,shell(page,'uk','Про редакцію',body,'en/index.html'))
    # Validate new pages, navigation links on all paired articles, and all original image hashes.
    checks=0
    for p in [out/'index.html',out/'start.html',out/'ua/index.html',out/'en/index.html',out/'ua/fulltext-v100.html',out/'en/search.html',out/'ua/bibliography-v81.html',out/'ua/glossary.html',out/'ua/release-v100.html',*out.glob('navigation/*/*.html'),*(out/x for x in meta)]:
        path=p.relative_to(out).as_posix();h=soup(p)
        nodes=h.select('.sr-top a,.sr-article-nav a,.sr-nav-page a,.sr-nav-page img,.sr-nav-page form')
        for x in nodes:
            href=x.get('href') or x.get('src') or x.get('action');target=local(path,href) if href else None
            if target:assert (out/target).is_file(),(path,href,target);checks+=1
    assert sum(len(soup(out/region_page(r,'uk')).select('.sr-card')) for r,_,_ in REGIONS)==121
    assert sum(len(soup(out/region_page(r,'en')).select('.sr-card')) for r,_,_ in REGIONS)==121
    images=[p for p in source.rglob('*') if p.is_file() and p.suffix in {'.png','.svg'}];assert len(images)==5097
    assert all(sha(p)==sha(out/p.relative_to(source)) for p in images)
    report={'paired_articles':n,'regions':len(REGIONS),'fracture_cards':count,'navigation_links_checked':checks,'unchanged_images':len(images),'clinical_main_preserved':True,'source_files':sum(p.is_file() for p in source.rglob('*')),'output_files':sum(p.is_file() for p in out.rglob('*')),'output_bytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file())}
    assert report['output_bytes']<1_000_000_000
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
