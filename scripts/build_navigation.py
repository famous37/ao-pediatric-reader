#!/usr/bin/env python3
"""Presentation-only AO-style navigation; verified source site is immutable."""
import sys, os, re, html, json, shutil, hashlib, posixpath, gzip
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qsl, urlencode, urlunsplit
from concurrent.futures import ThreadPoolExecutor
import zlib
from struct import unpack
from urllib.request import Request, urlopen
from collections import defaultdict
from functools import lru_cache
from bs4 import BeautifulSoup

# Editorial spelling is a whitelist of reviewed forms. It is not a global
# replacement rule for Russian-derived spellings or instrumental/genitive cases.
LEX=json.loads(Path(__file__).with_name('editorial-terms.json').read_text(encoding='utf-8'))
SPELLING={form['from']+suffix:form['to']+suffix for form in LEX['orthography'] for suffix in form['endings']}
UA_WORD=re.compile(r'\b[А-ЩЬЮЯІЇЄҐа-щьюяіїєґ]+\b')
def ui_spelling(text):
    def correct(m):
        w=m[0]
        if w.islower():return SPELLING.get(w,w)
        if w.istitle() and w.lower() in SPELLING:return SPELLING[w.lower()].capitalize()
        return w
    return UA_WORD.sub(correct,text)


def method_labels(doc):
    """A per-page dictionary for uncomplicated UI labels, not clinical text."""
    labels={}
    for node in doc.select('main > article > h2, main > article img[alt]'):
        if node.find_parent(lang='en') or node.get('lang')=='en':continue
        if node.name=='img':
            old=node.get('alt')
            # A separately reviewed replacement supersedes a bad source alt.
            if old and old.startswith('Редакційний візуальний опис (UA): '):continue
        elif len(node.contents)==1 and node.string is not None:
            old=str(node.string)
        else:continue
        if not old:continue
        new=ui_spelling(old)
        if new!=old:
            assert re.findall(r'[0-9]+|[°%±≤≥]',new)==re.findall(r'[0-9]+|[°%±≤≥]',old)
            labels[old]=new
    return labels

def searchable_uk(h):
    """Extract only the user-facing UA article. Do not include English alt
    inventories, translation-process labels or build metadata in snippets."""
    main=h.find('main')
    if not main:return ''
    # The display script already rejects demonstrably incorrect source alts.
    # Exclude those same technical records from *search*, not HTML or EN data.
    if 'Некоректний вихідний альтернативний опис' in main.get_text():
        for tag in main.select('p.ua-caption'):
            content=tag.get_text(' ',strip=True)
            if (tag.select_one('.ua-caption-label') and
                    content.endswith('не використовувати як клінічний підпис.]') and
                    '[Некоректний вихідний альтернативний опис:' in content and
                    not tag.select_one('a,img,table,[data-clinical-warning]')):
                tag.decompose()
        for tag in main.select('aside.ua-editorial > p'):
            if tag.string and re.fullmatch(r'Деякі вихідні alt-описи помилково стосуються [^.]+\. Позначено під відповідними рисунками; графічні файли не замінено\.',str(tag.string)):
                tag.decompose()
    # Remove only the provenance clause. Remaining safety guidance stays searchable.
    for tag in main.select('aside.editorial-note'):
        if not tag.string:continue
        text=str(tag.string)
        clinical=re.sub(r'^Редакційна примітка: Один альтернативний підпис джерела помилково стосується доступу [^.;]+; оригінальний атрибут збережено\.\s*','',text)
        if clinical and clinical!=text:tag.string.replace_with(clinical)
    for item in main.select('script,style,.ua-source-alt,.ua-caption-label,.ua-figcaption-label,[class^="ua-graphic-localization-"],[hidden]'):
        item.decompose()
    return ' '.join(main.stripped_strings)

def glossary_markup(table):
    # Preserve the existing glossary. Only its Ukrainian equivalents use the
    # edition's spelling. Do not reclassify fluoroscopy, CT or MRI.
    for cell in table.select('tbody tr td:nth-of-type(2)'):
        for node in list(cell.find_all(string=True)):
            if node.parent.name not in ('code','script','style') and not node.find_parent(lang='en'):
                node.replace_with(ui_spelling(str(node)))
    for cell in table.select('thead th'):cell['scope']='col'
    rows=[]
    for item in LEX['imaging']:
        rows.append('<tr><th scope="row" lang="en">'+E(item['en'])+'</th><td>'+E(item['preferred'])+'</td><td>'+E(item['standard'])+'</td></tr>')
    return ('<details class="sr-resource sr-imaging"><summary>Пулюївська термінологія</summary>'
        '<p>У цьому виданні «пулюївський» ужито як редакційний відповідник «рентґенівський». '
        'Назви КТ, МРТ і флюороскопії не змінюємо. Обстеження, знімок, випромінювання та опромінення мають різне значення.</p>'
        '<div class="sr-table" tabindex="0" role="region" aria-label="Назви методів і зображень"><table>'
        '<thead><tr><th scope="col">Англійською</th><th scope="col">У виданні</th><th scope="col">Усталений відповідник</th></tr></thead>'
        '<tbody>'+''.join(rows)+'</tbody></table></div></details>')

REGIONS=[('proximal-humerus','Проксимальний відділ плечової кістки','Proximal humerus'),('humeral-shaft','Діяфіз плечової кістки','Humeral shaft'),('distal-humerus','Дистальний відділ плечової кістки','Distal humerus'),('proximal-forearm','Проксимальний відділ передпліччя','Proximal forearm'),('forearm-shaft','Діяфізи кісток передпліччя','Forearm shaft'),('distal-forearm','Дистальний відділ передпліччя','Distal forearm'),('proximal-femur','Проксимальний відділ стегнової кістки','Proximal femur'),('femoral-shaft','Діяфіз стегнової кістки','Femoral shaft'),('distal-femur','Дистальний відділ стегнової кістки','Distal femur'),('proximal-tibia','Проксимальний відділ великогомілкової кістки','Proximal tibia'),('tibial-shaft','Діяфізи кісток гомілки','Tibial shaft'),('distal-tibia-fibula','Дистальний відділ кісток гомілки','Distal tibia and fibula')]
NAMES={r:(u,e) for r,u,e in REGIONS}
SRC='https://surgeryreference.aofoundation.org/orthopedic-trauma/pediatric-trauma'
E=lambda s:html.escape(str(s),quote=True)
CYRILLIC=re.compile('[А-Яа-яІіЇїЄєҐґ]')
T=lambda lang,u,e:u if lang=='uk' else e

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def soup(p):return BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser')
UI_CSS=''
UI_VERSION='dev'
search_js=''
# Previously published asset URLs remain valid for cached HTML in embedded readers.
COMPAT_VERSIONS=('6aba86d49bc7','1c3d026a67b2','79eb0bd1df9a','f48288c9ff56','9a27ca9aaf0d','ca58449e53c3','5ff9ba3c7f5d','7d221ecb945c','a57556b702f4','2ce5286af728','590313708837','b8db0fac7ef1','f6ec61abde3a','746fc4a74c5d','fa7730f1138d','8f8d6fb935a5')
def rel(page,target):return posixpath.relpath(target,posixpath.dirname(page) or '.')
def asset(page,filename):
    stem,ext=filename.rsplit('.',1)
    return rel(page,f'navigation/{stem}.{UI_VERSION}.{ext}')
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
def href_to(page,target):
    path,sep,frag=target.partition('#')
    return rel(page,path)+(sep+frag if sep else '')
def a(page,target,label,cls='',current=None):
    state=f' aria-current="{E(current)}"' if current else ''
    return f'<a class="{E(cls)}" href="{E(href_to(page,target))}"{state}>{E(label)}</a>'
def fracture_anchor(card):
    return 'fracture-'+card['links']['en'][0].rsplit('/',1)[-1].removesuffix('.html')
def diagnosis_page(r,lang,card=None):
    return region_page(r,lang)+('#'+fracture_anchor(card) if card else '')
def resource_subgroup(parts):
    if len(parts)<3 or parts[1]!='further-reading':return None
    slug=parts[-1]
    if slug in {'clinical-evaluation','radiological-evaluation','clinical-assessment','radiological-assessment','patient-assessment'}:return 'assessment'
    if slug=='complications-and-technical-failures':return 'complications'
    return None
def write(root,p,s):
    dest=root/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(s,encoding='utf-8')
def title(node):return node.get_text(' ',strip=True) if node else ''
def top(page,lang,other):
    return '<div class="sr-top"><div class="sr-top-inner">'+a(page,home(lang),'AO Pediatric','sr-brand')+'<span class="sr-top-sub">'+E(T(lang,'Дитяча травматологія','Pediatric trauma'))+'</span><nav aria-label="'+T(lang,'Основна навігація','Main navigation')+'">'+a(page,home(lang),T(lang,'Анатомія','Anatomy'))+'<a href="'+E(rel(page,f'navigation/{lang}/topics.html'))+'" aria-label="'+T(lang,'Загальні принципи','Principles')+'"><span class="sr-nav-full">'+T(lang,'Загальні принципи','Principles')+'</span><span class="sr-nav-short" aria-hidden="true">'+T(lang,'Принципи','Principles')+'</span></a>'+a(page,search_page(lang),T(lang,'Пошук','Search'))+a(page,other,'EN' if lang=='uk' else 'UA','sr-language')+'</nav><div class="sr-theme"><button type="button" data-theme="light" aria-label="'+T(lang,'Світла тема','Light theme')+'" title="'+T(lang,'Світла тема','Light theme')+'"><span aria-hidden="true">☀</span></button><button type="button" data-theme="dark" aria-label="'+T(lang,'Темна тема','Dark theme')+'" title="'+T(lang,'Темна тема','Dark theme')+'"><span aria-hidden="true">☾</span></button></div></div></div><script defer src="'+E(asset(page,'theme.js'))+'"></script>'
def back_link(page,lang,target):
    return a(page,target,T(lang,'Назад','Back'),'sr-back sr-button')
def nav_row(page,lang,target,items):
    return '<div class="sr-nav-row">'+(back_link(page,lang,target) if target else '')+crumb(page,lang,items)+'</div>'
def crumb(page,lang,items):
    return '<nav class="sr-crumb" aria-label="'+T(lang,'Шлях до розділу','Breadcrumb')+'">'+a(page,home(lang),T(lang,'Головна','Home'))+''.join('<span aria-hidden="true">›</span>'+ (a(page,p,l) if p else '<span aria-current="page">'+E(l)+'</span>') for p,l in items)+'</nav>'
def steps(page,lang,r=None,card=None,stage=1):
    vals=[(home(lang),T(lang,'Анатомія','Anatomy')),(diagnosis_page(r,lang,card) if r else None,T(lang,'Діягноз','Diagnosis')),(card['links'][lang][1] if card else None,T(lang,'Вибір лікування','Treatment options')),(page if card and stage==4 else None,T(lang,'Методика','Technique'))]
    out=[]
    for i,(p,l) in enumerate(vals,1):
        cl='sr-step'+(' sr-active' if i==stage else ' sr-completed' if i<stage else '')
        # Anchor exists on every mapped indication page; use a plain label when unavailable.
        if p:
            path,sep,frag=p.partition('#'); href=rel(page,path)+(sep+frag if sep else '')
            out.append(f'<a class="{cl}" href="{E(href)}"'+(' aria-current="step"' if i==stage else '')+f'><b>{i}</b><span class="sr-step-label">{E(l)}</span></a>')
        else:out.append(f'<span class="{cl}"'+(' aria-current="step"' if i==stage else ' aria-disabled="true"')+f'><b>{i}</b><span class="sr-step-label">{E(l)}</span></span>')
    return '<div class="sr-route-width"><nav class="sr-steps" aria-label="'+T(lang,'Клінічний маршрут','Clinical pathway')+'">'+''.join(out)+'</nav></div>'
def footer(lang,page=None):
    return '<footer class="sr-footer"><span>AO Pediatric</span> · <a href="'+SRC+'">AO Surgery Reference</a>'+(' · '+a(page,T(lang,'ua/release-v100.html','en/about.html'),T(lang,'Про редакцію','About the edition')) if page else '')+'</footer>'
def theme_boot(page):
    root=rel(page,'.')+'/'
    return '<meta name="color-scheme" content="light"><meta name="theme-color" content="#f4f8f7"><style>html{color-scheme:light;color-scheme:only light;background:#f4f8f7}html[data-ao-theme=dark]{color-scheme:dark;background:#111f29}html[data-ao-theme=light] body{background-color:#f4f8f7;color:#173442}html[data-ao-theme=dark] body{background-color:#111f29;color:#e9f2f2}html.sr-booting:not(.sr-ui-ready)::after{content:"";position:fixed;inset:0;margin:auto;width:30px;height:30px;border:3px solid #9aadb65c;border-top-color:#08718d;border-radius:50%;box-sizing:border-box;pointer-events:none;z-index:2147483646;animation:sr-early-spin .85s linear infinite,sr-early-show .16s .18s both}html[data-ao-theme=dark].sr-booting::after{border-top-color:#92d7e7}@keyframes sr-early-spin{to{transform:rotate(360deg)}}@keyframes sr-early-show{from{opacity:0}to{opacity:1}}@media(prefers-reduced-motion:reduce){html.sr-booting::after{animation:none}}</style><script>(function(){var r=new URL('+json.dumps(root)+',location.href).href;function pref(k,a){var v;try{v=localStorage.getItem(k);if(a.indexOf(v)>=0)return v}catch(e){}try{v=sessionStorage.getItem(k);if(a.indexOf(v)>=0)return v}catch(e){}return null}var t=pref("ao-pediatric-theme:"+r,["light","dark"])==="dark"?"dark":"light",m=pref("ao-pediatric-model:"+r,["boy","girl"]),h=document.documentElement;h.dataset.aoTheme=t;h.dataset.srPreferredModel=m==="girl"?"girl":"boy";h.style.colorScheme=t==="light"?"only light":"dark";h.style.backgroundColor=t==="dark"?"#111f29":"#f4f8f7";document.querySelector("meta[name=color-scheme]").content=t;document.querySelector("meta[name=theme-color]").content=h.style.backgroundColor;h.classList.add("sr-booting");try{if(window.frameElement&&window.frameElement.classList.contains("sr-fullscreen-frame"))h.classList.add("sr-fullscreen-child")}catch(e){}window.addEventListener("load",function(){h.classList.remove("sr-booting")},{once:true});setTimeout(function(){h.classList.remove("sr-booting")},10000);})();</script>'
def boot_legacy_head(html,page):
    """Place UTF-8 declaration and explicit theme before styles on archived HTML."""
    boot=theme_boot(page)
    head=re.search(r'<head\b[^>]*>',html,re.I)
    if not head:
        body=re.search(r'<body\b[^>]*>',html,re.I)
        if not body:return html
        return html[:body.start()]+'<head><meta charset="utf-8">'+boot+'</head>'+html[body.start():]
    end=re.search(r'</head\s*>',html[head.end():],re.I)
    if not end:return html[:head.end()]+'<meta charset="utf-8">'+boot+html[head.end():]
    stop=head.end()+end.start()
    inner=html[head.end():stop]
    inner=re.sub(r'<meta\b[^>]*\bcharset\s*=[^>]*>', '',inner,flags=re.I)
    inner=re.sub(r'<meta\b(?=[^>]*\bname\s*=\s*["\x27]?(?:theme-color|color-scheme)\b)[^>]*>', '',inner,flags=re.I)
    return html[:head.end()]+'<meta charset="utf-8">'+boot+inner+html[stop:]
def shell(page,lang,label,body,other,tail='',body_class=''):
    # Inline the full stylesheet on anatomy landing pages: they remain usable even
    # when a stale service/CDN cache or embedded browser fails to load CSS.
    inline='<style data-sr-fallback>'+UI_CSS+'</style>'
    return '<!doctype html><html lang="'+lang+'" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>'+E(label)+' | AO Pediatric</title>'+theme_boot(page)+'<link rel="stylesheet" href="'+asset(page,'reader.css')+'">'+inline+'</head><body class="sr-nav-page'+(' '+body_class if body_class else '')+'">'+top(page,lang,other)+'<main class="sr-container">'+body+'</main>'+footer(lang,page)+tail+'</body></html>'
def pack_search_index(rows):
    """Content-addressed, lossless JSON transport. The old JS stays available."""
    assert rows and all(len(row)==7 for row in rows)
    columns=[]
    for field in range(7):
        pool={}
        refs=[]
        for row in rows:
            # Split after punctuation, never at decimal points; the delimiter is
            # exactly one plain space and is restored byte-for-byte on decoding.
            parts=re.split(r'(?<=[.!?;:]) ',row[field]) if field>=5 else [row[field]]
            if field>=5:assert all(v==v.strip() and v for v in parts)
            refs.append([pool.setdefault(x,len(pool)) for x in parts])
        items=list(pool)
        assert all(' '.join(items[i] for i in refs[n])==row[field] for n,row in enumerate(rows))
        columns.append((items,refs))
    raw=json.dumps(columns,ensure_ascii=False,separators=(',',':')).encode()
    payload=gzip.compress(raw,compresslevel=6,mtime=0)
    assert gzip.decompress(payload)==raw
    return 'navigation/fulltext.'+hashlib.sha256(raw).hexdigest()[:16]+'.bin',payload

def search_html(page,lang,packed_index):
    L=lambda u,e:T(lang,u,e)
    config={'packedIndex':packed_index,'root':rel(page,'.')+'/','general':L('Загальні принципи та базові техніки','Principles and basic techniques'),'regions':[[r,name(r,lang)] for r,_,_ in REGIONS],
        'labels':{'prompt':L('Введіть клінічний термін, назву методики або код класифікації.','Enter a clinical term, technique or classification code.'),'none':L('Нічого не знайдено. Спробуйте коротший запит або інший розділ.','No results. Try a shorter query or another region.'),'found':L('Знайдено: {n}. Показано: {shown}.','Found: {n}. Showing: {shown}.'),'unavailable':L('Пошук тимчасово недоступний.','Search is temporarily unavailable.')}}
    body=nav_row(page,lang,None,[(None,L('Пошук','Search'))])+heading(L('Повнотекстовий пошук','Full-text search'),L('Пошук у всіх клінічних статтях: діягнози, класифікації, доступи та методики.','Search all clinical articles: diagnoses, classifications, approaches and techniques.'))
    body+=('<form id="search-form" class="sr-search-form" role="search"><div class="sr-field sr-field-query"><label for="query">'+L('Клінічний термін, методика або класифікаційний код','Clinical term, technique or classification code')+'</label>'
        '<input id="query" type="search" autocomplete="off" maxlength="300" placeholder="'+L('Наприклад: Salter–Harris, ESIN, 13-M/3.1','Example: Salter–Harris, ESIN, 13-M/3.1')+'"></div>'
        '<div class="sr-field"><label for="section-filter">'+L('Анатомічна ділянка','Anatomical region')+'</label><select id="section-filter"><option value="">'+L('Усі ділянки','All regions')+'</option></select></div>'
        '<select id="language" hidden aria-hidden="true" tabindex="-1"><option value="uk">uk</option><option value="en">en</option></select>'
        '<div class="sr-search-actions"><button type="submit" class="sr-button sr-primary">'+L('Знайти','Search')+'</button><button id="clear" type="button" class="sr-button">'+L('Очистити','Clear')+'</button></div></form>'
        '<p id="status" class="sr-search-status" role="status" aria-live="polite">'+E(config['labels']['prompt'])+'</p><noscript><p>'+L('Для пошуку потрібен JavaScript. Анатомічна навігація працює і без нього.','Enable JavaScript to search. Anatomical navigation works without it.')+'</p></noscript>'
        '<section id="results" class="sr-search-results" aria-label="'+L('Результати пошуку','Search results')+'"></section><button id="more" type="button" class="sr-button sr-search-more" hidden>'+L('Показати ще','Show more')+'</button>')
    tail=('<script type="application/json" id="sr-search-config">'+json.dumps(config,ensure_ascii=False).replace('<','\\u003c')+'</script>'
        '<script src="'+E(asset(page,'search-meta.js')+'?index='+packed_index.split('.')[1])+'"></script><script src="'+E(asset(page,'search.js'))+'"></script>')
    other='en/search.html' if lang=='uk' else 'ua/fulltext-v100.html'
    return shell(page,lang,L('Пошук','Search'),body,other,tail,'sr-search-page')
def redirect_html(page,target,label,lang='uk',script=''):
    href=E(rel(page,target))
    return ('<!doctype html><html lang="'+lang+'" translate="no"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
        '<title>'+E(label)+' | AO Pediatric</title>'+theme_boot(page)+'<link rel="canonical" href="'+href+'"><meta http-equiv="refresh" content="0;url='+href+'">'
        '<script>'+(script or 'location.replace('+json.dumps(rel(page,target))+'+location.hash);')+'</script></head>'
        '<body><p><a href="'+href+'">'+E(label)+'</a></p></body></html>')
LEGACY_REDIRECTS={'catalog/index.html':'ua/index.html','fulltext-search.html':'ua/fulltext-v100.html','supplement/index.html':'ua/index.html','missing-content.html':'ua/index.html','image-catalog-v14.html':'image-catalog.html'}
CATALOG_EN_REFERRER=r'(/\/(en|navigation\/en)\//.test(r)||(/\/(pages|supplement)\//.test(r)&&!/\.uk\.html/.test(r)))'
LEGACY_HOME_LINKS={'index.html','start.html','ua/index.html','supplement/index.html','catalog/index.html'}
def catalog_ids(cards):
    """Exact old diagnosis IDs to canonical card hashes; do not infer from titles."""
    mappings={}
    for region,group in cards.items():
        keyed={card['id']:fracture_anchor(card) for card in group}
        assert len(keyed)==len(group) and all(k and re.fullmatch('[a-zA-Z0-9_-]+',k) for k in keyed), region
        mappings[region]=keyed
    return mappings

def retarget_verified_cards(raw,cards,source):
    """Repair the legacy eight-section directory only on exact paired AO identities."""
    start,end=raw.index('<main>'),raw.index('</main>')+len('</main>')
    dom=BeautifulSoup(raw[start:end],'html.parser')
    sections=dom.select('main > section')
    assert len(sections)==8
    seen=set()
    def check_pair(route,origin):
        assert re.fullmatch(r'(?:pages|supplement)/[a-z0-9_./-]+\.html',route) and '..' not in route
        for lang in ('uk','en'):
            page=source/alt(route,lang)
            assert page.is_file() and page.resolve().is_relative_to(source.resolve()),route
            primary=soup(page).find('a',href=lambda v:v and v.startswith(SRC+'/'))
            assert primary and primary['href']==origin,(route,origin)
    for section in sections:
        source_link,diagnosis=section.select('p > a')
        match=re.fullmatch(r'catalog/([a-z-]+)\.html#([A-Za-z0-9_-]+)',diagnosis['href'])
        assert match,diagnosis['href']
        region,slug=match.groups()
        card,=[c for c in cards[region] if c['id']==slug]
        base=SRC+'/'+region+'/'+slug
        definition,option=card['links']['en']
        assert source_link['data-original-href']==base and source_link['href']==option
        check_pair(definition,base+'/definition')
        check_pair(option,base)
        diagnosis['href']=diagnosis_page(region,'uk',card)
        diagnosis.string='Картка діягнозу'
        source_link['href']=card['links']['uk'][1]
        source_link.string='Вибір лікування'
        section.h2.string=card['titles']['uk']
        for item in section.select('ul > li'):
            links=item.select('a')
            entry=links[0];target=entry['href'];origin=entry['data-original-href']
            assert origin.startswith(base+'/') and origin not in seen,origin
            assert all(a['href']==target for a in links)
            check_pair(target,origin);seen.add(origin)
            # Remove only known stale availability markers; never strip clinical text.
            assert len(links)==1 and item.get_text(strip=True).endswith('відсутня локально') or (
                len(links)==2 and title(links[1])=='Локальна стаття')
            label=str(item.contents[0]).strip().removesuffix(' —').strip()
            assert label and all(el.name=='a' for el in item.find_all(recursive=False))
            item.clear()
            article=dom.new_tag('a',href=alt(target,'uk'))
            article.string=ui_spelling(label);item.append(article)
            item.append(' · ')
            entry['href']=origin;entry['rel']='noopener noreferrer';entry.string='Джерело AO'
            item.append(entry)
    assert len(seen)==34
    return raw[:start]+str(dom.main)+raw[end:]

def unify_legacy_pages(out,cards,source):
    """Superseded archive pages redirect; remaining editorial pages get the reader shell."""
    mappings=catalog_ids(cards)
    for r,_,_ in REGIONS:
        for suffix in ('.html','.uk.html'):
            page='catalog/'+r+suffix
            if not (out/page).is_file():continue
            uk_target=rel(page,region_page(r,'uk'));en_target=rel(page,region_page(r,'en'))
            # Clinical links into the archive carry the reader language in their referrer.
            detect='false' if suffix=='.uk.html' else CATALOG_EN_REFERRER
            aliases=json.dumps(mappings[r],separators=(',',':'))
            script=('var r=document.referrer,en='+detect+',ids='+aliases+',old=location.hash.slice(1);'
                    'var dest=Object.prototype.hasOwnProperty.call(ids,old)?"#"+ids[old]:location.hash;'
                    'location.replace((en?'+json.dumps(en_target)+':'+json.dumps(uk_target)+')+dest);')
            write(out,page,redirect_html(page,region_page(r,'uk'),name(r,'uk'),'uk',script))
    for page,target in LEGACY_REDIRECTS.items():
        if (out/page).is_file():write(out,page,redirect_html(page,target,'AO Pediatric'))
    wrapped=[]
    for p in sorted([*out.glob('ua/evidence-*.html'),*out.glob('ua/source-lacunae-*.html'),out/'verified-treatments.html',out/'external-resources.html',out/'image-catalog.html']):
        if not p.is_file():continue
        page=p.relative_to(out).as_posix();old=p.read_text(encoding='utf-8')
        if 'class="sr-top"' in old:continue
        if page=='verified-treatments.html':old=retarget_verified_cards(old,cards,source)
        m=re.search(r'<body\b[^>]*>',old,re.I);assert m,page
        hm=re.search(r'<header\b[^>]*>.*?</header>',old,re.S|re.I)
        if hm:
            header=BeautifulSoup(hm.group(0),'html.parser').header
            for link in header.select('a'):
                if local(page,link.get('href','')) in LEGACY_HOME_LINKS or local(page,link.get('href','')) in LEGACY_REDIRECTS or (local(page,link.get('href','')) or '').startswith('catalog/'):link.decompose()
            for nav in header.select('nav'):
                if not nav.find('a'):nav.decompose()
                else:
                    for t in list(nav.find_all(string=True,recursive=False)):
                        if not t.strip(' ·|\n\t'):t.extract()
                    nav['class']=nav.get('class',[])+['sr-legacy-links']
            old=old[:hm.start()]+str(header)+old[hm.end():]
            m=re.search(r'<body\b[^>]*>',old,re.I)
        body_tag=m.group(0)
        body_tag=re.sub(r'class="([^"]*)"',r'class="\1 sr-legacy-page"',body_tag) if 'class="' in body_tag else body_tag[:-1]+' class="sr-legacy-page">'
        old=old[:m.start()]+body_tag+top(page,'uk',home('en'))+'<div class="sr-article-nav">'+nav_row(page,'uk',None,[(None,title(BeautifulSoup(old,'html.parser').find('h1')) or 'AO Pediatric')])+'</div>'+old[m.end():]
        old=re.sub(r'(<meta\b[^>]*\bname=["\']viewport["\'][^>]*>)',lambda x:re.sub(r'\bcontent=["\'][^"\']*["\']','content="width=device-width,initial-scale=1,viewport-fit=cover"',x.group(0),count=1),old,count=1,flags=re.I)
        # Boot before the first stylesheet, including legacy resource pages.
        old=re.sub(r'<html\b[^>]*>', '<html lang="uk" translate="no">',old,count=1,flags=re.I)
        old=boot_legacy_head(old,page)
        head_extra=('' if re.search(r'name=["\']viewport',old) else '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">')+'<link rel="stylesheet" href="'+asset(page,'reader.css')+'">'
        if re.search(r'</head>',old,re.I):old=re.sub(r'</head>',lambda x:head_extra+x.group(0),old,count=1,flags=re.I)
        else:
            m=re.search(r'<body\b[^>]*>',old,re.I);old=old[:m.start()]+head_extra+old[m.start():]
        old=old.replace('</body>',footer('uk',page)+'</body>',1) if '</body>' in old else old+footer('uk',page)
        assert 'class="sr-top"' in old and 'reader.' in old,page
        write(out,page,old);wrapped.append(out/page)
    return wrapped
def heading(label,desc=''):
    return '<div class="sr-heading"><h1>'+E(label)+'</h1>'+('<p>'+E(desc)+'</p>' if desc else '')+'</div>'

def schematic(page,lang):
    # Original vector anatomical orientation drawing; not a diagnostic image.
    # Anterior view, bilateral long bones, distinct epiphyses, separated callouts.
    skull='<path d="M200 22 C165 22 149 44 151 75 Q151 93 163 105 L170 120 Q182 133 200 134 Q218 133 230 120 L237 105 Q249 93 249 75 C251 44 235 22 200 22Z"/><path class="sr-bone-detail" d="M164 78 Q178 65 190 78 L187 94 Q174 98 165 89Z M236 78 Q222 65 210 78 L213 94 Q226 98 235 89Z M200 84 L194 104 L206 104Z M178 112 Q200 119 222 112 M181 120 Q200 129 219 120 M190 113V122 M200 115V125 M210 113V122"/>'
    axial='<path d="M194 135 Q200 131 206 135 L209 250 L205 306 L195 306 L191 250Z"/><path d="M195 159 Q200 151 205 159 L207 210 L200 229 L193 210Z"/>'
    for y in range(140,300,10):axial+=f'<path class="sr-bone-detail" d="M193 {y} Q200 {y+4} 207 {y}"/>'
    # One side is mirrored, including scapula, clavicle, paired forearm/leg bones and phalanges.
    left='<path d="M194 153 Q177 142 157 146 Q137 144 121 155 L116 162 Q140 155 156 157 Q179 154 194 161Z"/><path d="M126 161 Q144 150 166 163 L155 205 Q136 196 125 178Z"/><path class="sr-bone-detail" d="M132 168L157 165L151 194"/>'
    for i in range(10):
        y=163+i*10;edge=145-max(0,5-abs(i-4))*5;end=192 if i<7 else 183-(i-7)*5
        left+=f'<path class="sr-rib" d="M193 {y} Q{edge+13} {y-9} {edge} {y+9} Q{edge-2} {y+23} {end} {y+30}"/>'
    left+='<path d="M117 161 Q105 158 101 172 Q98 182 107 190 L102 214 L90 251 Q86 261 91 270 Q100 278 108 269 L115 263 Q118 258 110 251 L122 198 Q129 185 129 176 Q127 164 117 161Z"/><path class="sr-bone-detail" d="M106 187 Q116 193 126 187 M91 257 Q102 262 114 256"/><path d="M92 272 Q84 266 81 275 L73 301 L54 337 Q51 344 58 349 L65 351 Q70 347 68 340 L86 302 L98 282 Q102 274 92 272Z"/><path d="M106 274 Q101 268 97 278 L90 305 L77 343 Q74 351 81 353 Q88 353 89 346 L99 306 L111 282 Q114 275 106 274Z"/><path class="sr-bone-detail" d="M57 339L67 343 M79 343L89 346 M83 280L94 284"/>'
    left+='<g><path d="M56 350 L66 353 L63 362 L53 361Z M70 353 L80 355 L77 364 L66 363Z M52 363 L62 365 L59 372 L49 371Z M65 365 L75 366 L73 374 L62 372Z"/>'
    for j in range(5):
        x=48+j*7;y=371+abs(j-2)*2;dx=-9+j*2;left+=f'<path class="sr-small-bone" d="M{x} {y} l{dx} 16 m0 4 l{dx/2} 9 m0 3 l{dx/3} 5"/>'
    left+='</g>'
    left+='<path d="M194 277 Q172 259 155 267 Q138 271 141 289 Q145 307 159 318 L170 332 Q179 337 191 324 L200 311 L194 302 Q179 314 171 309 Q162 303 165 292 Q175 285 194 291Z"/><path class="sr-bone-detail" d="M151 277Q172 271 187 281 M168 316Q181 324 189 313"/><path d="M160 311 Q151 305 145 313 Q140 320 146 329 L157 335 L151 352 L146 381 L140 414 Q136 425 143 434 Q152 441 161 434 Q169 430 165 420 L168 387 L174 352 L177 335 Q182 329 177 322 Q171 316 165 321Z"/><path class="sr-bone-detail" d="M147 325Q160 335 174 327 M141 421Q152 428 165 421"/><path d="M143 438 Q151 431 159 438 L161 449 Q153 457 145 449Z"/><path d="M145 454 Q136 451 134 460 L131 484 L126 530 L121 553 Q119 563 129 567 L139 565 Q143 560 139 552 L144 520 L151 480 L156 461 Q155 454 145 454Z"/><path d="M163 454 Q169 452 171 460 L164 490 L155 528 L149 557 Q151 565 144 568 Q138 568 140 558 L147 526 L155 489 L159 461Z"/><path class="sr-bone-detail" d="M134 462L153 465 M122 555L139 557 M141 558L149 560"/>'
    left+='<path d="M127 570 Q138 566 144 573 L143 584 L129 589 L113 586 L108 580Z M114 588 L128 591 L121 600 L108 596Z M130 589 L139 588 L139 600 L128 602Z"/>'
    for j in range(5):
        x=110+j*6;y=600+abs(j-2);dx=-8+j*2;left+=f'<path class="sr-small-bone" d="M{x} {y} l{dx} 10 m0 3 l{dx/2} 5"/>'
    bones='<g class="sr-bones">'+skull+axial+left+'<g transform="translate(400 0) scale(-1 1)">'+left+'</g></g>'
    # Callouts are deliberately offset, so elbow/knee pairs do not overlap.
    pts=[(117,176,53,151),(107,221,53,206),(100,261,53,254),(91,283,53,299),(77,316,36,345),(68,348,36,391),(239,322,332,309),(245,378,332,366),(248,426,332,420),(252,462,332,468),(260,512,332,520),(266,562,332,574)]
    spots=[]
    for i,((r,_,_), (x,y,cx,cy)) in enumerate(zip(REGIONS,pts),1):
        spots.append(f'<a href="{E(rel(page,region_page(r,lang)))}" aria-label="{E(name(r,lang))}" class="sr-hotspot"><title>{E(name(r,lang))}</title><path class="sr-leader" d="M{x} {y} L{cx} {cy}"/><circle class="sr-target" cx="{x}" cy="{y}" r="4"/><circle class="sr-hit" cx="{cx}" cy="{cy}" r="21"/><circle class="sr-marker" cx="{cx}" cy="{cy}" r="17"/><text x="{cx}" y="{cy+5}">{i}</text></a>')
    return '<svg class="sr-skeleton" viewBox="0 0 400 630" xmlns="http://www.w3.org/2000/svg" aria-label="'+T(lang,'Скелет: вибір анатомічної ділянки','Skeleton: anatomical region selector')+'" role="group"><defs><linearGradient id="sr-bone" x1="0" x2="1" y1="0" y2="0"><stop stop-color="#d4dee2"/><stop offset=".48" stop-color="#fffdf5"/><stop offset="1" stop-color="#c4d0d6"/></linearGradient></defs>'+bones+''.join(spots)+'</svg>'

AO_SKELETON='https://assets.aofoundation.org/transform/AOSurgeryReference/3f386327-d0e4-4032-a8a5-9a928277a8bf/00_Pediatric_curriculum'
AO_COURSE=SRC+'/curriculum/managing-pediatric-fractures'
SKELETON_LOCAL=None
USER_ART=False
USER_ART_PATH='navigation/pediatric-navigation-alpha.webp'
USER_ART_MODEL='legacy'
USER_MODELS={}
# Owner-supplied navigation illustrations, independent joint coordinates (1024 × 1536).
R23_MODELS={
 'boy':{'file':'ao-pediatric-boy-r23.webp','sha':'65095ec11d2f7a84e711cd1ecbba64f82e4219b2c651bea8fb98cf87a5c1810a','joints':{'shoulder':(650,365),'elbow':(700,578),'wrist':(738,766),'hip':(592,750),'knee':(584,1057),'ankle':(601,1400)}},
 'girl':{'file':'ao-pediatric-girl-r23.webp','sha':'335a663eb76dcc236e9464e0cc9ef3eab529348ddf9ef69b031efe99534c5b10','joints':{'shoulder':(650,369),'elbow':(695,594),'wrist':(742,779),'hip':(598,755),'knee':(583,1080),'ankle':(597,1410)}}
}
R23_BUTTONS={'shoulder':(1054,330),'elbow':(1054,550),'wrist':(1054,780),'hip':(174,750),'knee':(1054,1065),'ankle':(1054,1390)}
# Original 1024 x 1536 image supplied by the reader owner. Bone anchor, button center.
USER_POINTS={'shoulder':(630,359,788,350),'elbow':(663,555,788,548),'wrist':(701,736,788,760),'hip':(595,725,224,725),'knee':(565,1028,788,1028),'ankle':(578,1347,788,1347)}
# Positions are the centers of the six markers in AO's original 1000 x 742 image.
ZONES=[
    ('shoulder','Плече','Shoulder',415,175,('proximal-humerus','humeral-shaft')),
    ('elbow','Лікоть','Elbow',397,270,('distal-humerus','proximal-forearm')),
    ('wrist','Передпліччя та зап’ясток','Forearm and wrist',356,401,('forearm-shaft','distal-forearm')),
    ('hip','Кульша та стегно','Hip and thigh',565,370,('proximal-femur','femoral-shaft')),
    ('knee','Коліно','Knee',611,522,('distal-femur','proximal-tibia')),
    ('ankle','Гомілка та гомілковостопний суглоб','Leg and ankle',618,682,('tibial-shaft','distal-tibia-fibula')),
]
def cache_skeleton(out):
    global SKELETON_LOCAL,USER_ART,USER_ART_PATH,USER_ART_MODEL,USER_POINTS,USER_MODELS
    assets=Path(__file__).parent/'assets'
    # Never publish a partial two-model installation.
    supplied_r23=[(assets/m['file']).is_file() for m in R23_MODELS.values()]
    if any(supplied_r23):
        assert all(supplied_r23),'Both R23 navigation models are required'
        for model,m in R23_MODELS.items():
            data=(assets/m['file']).read_bytes()
            assert data[:4]==b'RIFF' and data[8:12]==b'WEBP' and hashlib.sha256(data).hexdigest()==m['sha'],model
            target='navigation/'+m['file']
            (out/target).write_bytes(data)
            USER_MODELS[model]={'path':target,'joints':{k:(x+102,y) for k,(x,y) in m['joints'].items()}}
        USER_ART=True;USER_ART_MODEL='r23';USER_ART_PATH=USER_MODELS['boy']['path'];SKELETON_LOCAL=USER_ART_PATH
        # Cached R15 pages still reference the previous artwork/coordinates.
        legacy=assets/'pediatric-navigation-r15.webp'
        legacy_data=legacy.read_bytes() if legacy.is_file() else (assets/R23_MODELS['boy']['file']).read_bytes()
        for filename in ['pediatric-navigation-r15.webp','pediatric-navigation-alpha.webp','pediatric-navigation.webp']:
            (out/'navigation'/filename).write_bytes(legacy_data)
        print('R23: two verified transparent navigation models')
        return
    new_model=assets/'pediatric-navigation-r15.webp'
    supplied=new_model if new_model.is_file() else assets/'pediatric-navigation.webp'
    if supplied==new_model:
        assert hashlib.sha256(new_model.read_bytes()).hexdigest()=='348f798a907aea3bd274dc134255712920dbc036cd2ae9afb2c18834fbbce9a8','R15 model does not match the verified transparent artwork'
        USER_ART_MODEL='r15'
        USER_ART_PATH='navigation/pediatric-navigation-r15.webp'
        USER_POINTS={'shoulder':(650,365,788,350),'elbow':(692,576,788,565),'wrist':(721,766,788,780),'hip':(601,751,224,751),'knee':(585,1061,788,1061),'ankle':(597,1390,788,1390)}
    if supplied.is_file():
        data=supplied.read_bytes()
        assert 1000<len(data)<=5_000_000 and data[:4]==b'RIFF' and data[8:12]==b'WEBP','Invalid supplied navigation artwork'
        SKELETON_LOCAL=USER_ART_PATH;USER_ART=True
        (out/USER_ART_PATH).write_bytes(data)
        (out/'navigation/pediatric-navigation-alpha.webp').write_bytes(data)
        (out/'navigation/pediatric-navigation.webp').write_bytes(data) # legacy cached URLs
        print('Owner-provided navigation artwork:',USER_ART_MODEL,hashlib.sha256(data).hexdigest())
        return
    # Copy the original artwork unchanged; if the source is unavailable, the browser
    # may still load it directly, and the twelve direct region links always remain.
    try:
        req=Request(AO_SKELETON,headers={'User-Agent':'AO-Pediatric-reader/1.0 (navigation artwork; attributed)'})
        with urlopen(req,timeout=15) as response:
            data=response.read(5_000_001)
        assert 1000<len(data)<=5_000_000
        ext='jpg' if data.startswith(b'\xff\xd8\xff') else 'png' if data.startswith(b'\x89PNG\r\n\x1a\n') else 'webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else None
        assert ext,'unexpected source media'
        SKELETON_LOCAL='navigation/ao-pediatric-skeleton.'+ext
        (out/SKELETON_LOCAL).write_bytes(data)
        print('AO pediatric anatomy source cached:',len(data),hashlib.sha256(data).hexdigest())
    except Exception as exc:
        print('AO pediatric anatomy source not cached; use original URL and navigation fallback:',type(exc).__name__)
def owner_anatomical_map(page,lang):
    if USER_MODELS:return dual_anatomical_map(page,lang)
    src=rel(page,USER_ART_PATH)
    parts=['<figure class="sr-atlas sr-owner-atlas" data-sr-model="'+USER_ART_MODEL+'"><div class="sr-map-intro"><span class="sr-map-tag">'+T(lang,'Анатомічна карта','Anatomical map')+'</span></div><div class="sr-owner-map" style="position:relative;overflow:hidden;aspect-ratio:2/3"><img class="sr-owner-art" src="'+E(src)+'" width="1024" height="1536" style="position:absolute;inset:0;width:100%;height:100%;max-width:100%;object-fit:contain" alt="'+T(lang,'Дитина з візуалізацією кісток лівої половини тіла','Child with bones visualized on the left side of the body')+'"><svg class="sr-owner-lines" viewBox="0 0 1024 1536" aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">']
    for key,u,e,x,y,rs in ZONES:
        bx,by,mx,my=USER_POINTS[key];mx=174 if key=='hip' else 850
        parts.append(f'<g data-leader="{key}"><path d="M{bx} {by} L{mx} {my}"/><circle cx="{bx}" cy="{by}" r="8"/></g>')
    parts.append('</svg>')
    short={'shoulder':('Плече','Shoulder'),'elbow':('Лікоть','Elbow'),'wrist':('Зап’ясток','Wrist'),'hip':('Кульша','Hip'),'knee':('Коліно','Knee'),'ankle':('Гомілка','Ankle')}
    for key,u,e,x,y,rs in ZONES:
        bx,by,mx,my=USER_POINTS[key];mx=174 if key=='hip' else 850;label=T(lang,*short[key])
        parts.append(f'<a class="sr-zone sr-owner-zone" href="#zone-{key}" data-zone="{key}" aria-controls="sr-zone-picker" aria-expanded="false" aria-label="{E(T(lang,u,e))}" style="--x:{mx/1024*100:.4f}%;--y:{my/1536*100:.4f}%"><span class="sr-zone-plus" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></span><span class="sr-zone-label">{E(label)}</span></a>')
    parts.append('</div><div class="sr-quick-panel" id="sr-zone-picker" hidden role="region" aria-labelledby="sr-zone-heading"><div class="sr-quick-head"><h2 id="sr-zone-heading" tabindex="-1"></h2><button type="button" class="sr-quick-close" aria-label="'+T(lang,'Закрити вибір','Close selection')+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div><div class="sr-quick-links"></div></div><figcaption class="sr-owner-caption">'+T(lang,'Натисніть на потрібну ділянку.','Tap an anatomical region.')+'</figcaption></figure>')
    return ''.join(parts)
def dual_anatomical_map(page,lang):
    # Widen the coordinate space instead of shrinking or obscuring the original figure.
    labels={'boy':T(lang,'Хлопчик','Boy'),'girl':T(lang,'Дівчинка','Girl')}
    config={model:{'src':rel(page,m['path']),'joints':m['joints'],'alt':T(lang,('Хлопчик' if model=='boy' else 'Дівчинка')+' — анатомічна модель',('Boy' if model=='boy' else 'Girl')+' — anatomical model')} for model,m in USER_MODELS.items()}
    controls='<div class="sr-model-switch" role="group" aria-label="'+T(lang,'Анатомічна модель','Anatomical model')+'">'
    for model,symbol in [('boy','♂'),('girl','♀')]:
        controls+=f'<button type="button" data-model="{model}" aria-label="{E(labels[model])}" title="{E(labels[model])}" aria-pressed="{"true" if model=="boy" else "false"}"><span aria-hidden="true">{symbol}</span></button>'
    controls+='</div>'
    parts=['<figure class="sr-atlas sr-owner-atlas sr-dual-atlas" data-sr-model="r23" data-selected-model="boy" data-models="'+E(json.dumps(config,ensure_ascii=False,separators=(',',':')))+'"><div class="sr-map-intro"><span class="sr-map-tag">'+T(lang,'Анатомічна карта','Anatomical map')+'</span>'+controls+'</div><div class="sr-owner-map" style="position:relative;overflow:hidden;aspect-ratio:1228/1536"><img class="sr-owner-art" src="'+E(config['boy']['src'])+'" width="1024" height="1536" style="position:absolute;inset:0 auto 0 8.3062%;width:83.3876%;height:100%;object-fit:contain" alt="'+E(config['boy']['alt'])+'"><svg class="sr-owner-lines" viewBox="0 0 1228 1536" aria-hidden="true" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">']
    for key,u,e,x,y,rs in ZONES:
        bx,by=USER_MODELS['boy']['joints'][key];mx,my=R23_BUTTONS[key]
        parts.append(f'<g data-leader="{key}" data-end-x="{mx}" data-end-y="{my}"><path d="M{bx} {by} L{mx} {my}"/><circle cx="{bx}" cy="{by}" r="8"/></g>')
    parts.append('</svg>')
    short={'shoulder':('Плече','Shoulder'),'elbow':('Лікоть','Elbow'),'wrist':('Зап’ясток','Wrist'),'hip':('Кульша','Hip'),'knee':('Коліно','Knee'),'ankle':('Гомілка','Ankle')}
    for key,u,e,x,y,rs in ZONES:
        mx,my=R23_BUTTONS[key]
        parts.append(f'<a class="sr-zone sr-owner-zone" href="#zone-{key}" data-zone="{key}" aria-controls="sr-zone-picker" aria-expanded="false" aria-label="{E(T(lang,u,e))}" style="--x:{mx/1228*100:.4f}%;--y:{my/1536*100:.4f}%"><span class="sr-zone-plus" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></span><span class="sr-zone-label">{E(T(lang,*short[key]))}</span></a>')
    parts.append('</div><div class="sr-model-status sr-only" role="status"></div><div class="sr-quick-panel" id="sr-zone-picker" hidden role="region" aria-labelledby="sr-zone-heading"><div class="sr-quick-head"><h2 id="sr-zone-heading" tabindex="-1"></h2><button type="button" class="sr-quick-close" aria-label="'+T(lang,'Закрити вибір','Close selection')+'"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></div><div class="sr-quick-links"></div></div><figcaption class="sr-owner-caption">'+T(lang,'Натисніть на потрібну ділянку.','Tap an anatomical region.')+'</figcaption></figure>')
    # Apply the saved model before the browser can paint the default artwork.
    parts.append("""<script>(function(){var a=document.querySelector(".sr-dual-atlas"),m=document.documentElement.dataset.srPreferredModel;if(!a||m!=="girl")return;try{var c=JSON.parse(a.dataset.models)[m],i=a.querySelector(".sr-owner-art");if(!c)return;a.dataset.selectedModel=m;i.src=c.src;i.alt=c.alt;for(var k in c.joints){var g=a.querySelector('[data-leader="'+k+'"]'),p=c.joints[k];if(!g)continue;g.querySelector("path").setAttribute("d","M"+p[0]+" "+p[1]+" L"+g.dataset.endX+" "+g.dataset.endY);g.querySelector("circle").setAttribute("cx",p[0]);g.querySelector("circle").setAttribute("cy",p[1]);}a.querySelectorAll("[data-model]").forEach(function(b){b.setAttribute("aria-pressed",String(b.dataset.model===m));});}catch(e){}})();</script>""")
    return ''.join(parts)
def anatomical_map(page,lang):
    if USER_ART:return owner_anatomical_map(page,lang)
    src=rel(page,SKELETON_LOCAL) if SKELETON_LOCAL else AO_SKELETON
    alttext=T(lang,'Дитячий скелет, фронтальна проєкція. Шість груп анатомічних ділянок.','Pediatric skeleton, anterior view. Six anatomical region groups.')
    # Only the presentation viewport is cropped; the original file is not edited.
    # Keep the original AO mark visible in the separate source-credit thumbnail.
    parts=['<figure class="sr-atlas"><div class="sr-ao-map"><img class="sr-atlas-art" src="'+E(src)+'" alt="'+E(alttext)+'" width="1000" height="742" onerror="this.closest(\'.sr-ao-map\').classList.add(\'sr-art-error\')">']
    for key,u,e,x,y,rs in ZONES:
        label=T(lang,u,e)
        parts.append(f'<a class="sr-zone" href="#zone-{key}" data-zone="{key}" aria-controls="zone-{key}" aria-label="{E(label)}" style="--x:{(x-300)/400*100:.3f}%;--y:{y/742*100:.3f}%"><span class="sr-only">{E(label)}</span></a>')
    parts.append('<div class="sr-map-fallback">'+schematic(page,lang)+'</div></div>')
    parts.append('<figcaption><a class="sr-atlas-credit" href="'+AO_COURSE+'"><span class="sr-ao-mark" aria-hidden="true"><img src="'+E(src)+'" alt=""></span><span>'+T(lang,'Ілюстрація: AO Surgery Reference','Illustration: AO Surgery Reference')+'</span></a></figcaption></figure>')
    return ''.join(parts)
def region_groups(page,lang):
    parts=['<div class="sr-zone-list" aria-label="'+T(lang,'Анатомічні ділянки','Anatomical regions')+'">']
    for key,u,e,x,y,rs in ZONES:
        parts.append('<section class="sr-zone-group" id="zone-'+key+'"><h2>'+E(T(lang,u,e))+'</h2>')
        for r in rs:
            parts.append('<a class="sr-region" href="'+E(rel(page,region_page(r,lang)))+'"><span>'+E(name(r,lang))+'</span><span aria-hidden="true">›</span></a>')
        parts.append('</section>')
    return ''.join(parts)+'</div>'
def home_html(page,lang):
    def group(rows,offset,label):
        return '<div class="sr-limb"><h2>'+E(label)+'</h2>'+''.join('<a class="sr-region" href="'+E(rel(page,region_page(r,lang)))+'"><b>'+str(i)+'</b><span>'+E(name(r,lang))+'</span><span aria-hidden="true">›</span></a>' for i,(r,_,_) in enumerate(rows,offset))+'</div>'
    search='<form class="sr-search" action="'+rel(page,search_page(lang))+'" method="get"><label class="sr-only" for="sr-q">'+T(lang,'Пошук','Search')+'</label><input id="sr-q" type="search" name="q" placeholder="'+T(lang,'Перелом або код','Fracture or code')+'" required maxlength="300"><input type="hidden" name="lang" value="'+lang+'"><button>'+T(lang,'Знайти','Search')+'</button></form>'
    body=search+steps(page,lang)+heading(T(lang,'Дитяча травматологія','Pediatric trauma'),T(lang,'Виберіть анатомічну ділянку','Select an anatomical region'))+'<div class="sr-atlas-layout">'+anatomical_map(page,lang)+(('<details class="sr-region-panel" data-map-fallback><summary>'+T(lang,'Вибрати ділянку зі списку','Choose a region from the list')+'</summary>'+region_groups(page,lang)+'</details>') if USER_ART else '<div class="sr-region-panel"><h2 class="sr-panel-title">'+T(lang,'Анатомічні ділянки','Anatomical regions')+'</h2>'+region_groups(page,lang)+'</div>')+'</div><div class="sr-secondary">'+a(page,f'navigation/{lang}/topics.html',T(lang,'Загальні принципи та базові методики','Principles and basic techniques'),'sr-button')+a(page,T(lang,'ua/glossary.html','en/glossary.html'),T(lang,'Термінологія','Terminology'),'sr-button')+a(page,T(lang,'ua/bibliography-v81.html','en/references.html'),T(lang,'Література','References'),'sr-button')+'</div>'
    return shell(page,lang,T(lang,'Дитяча травматологія','Pediatric trauma'),body,home('en' if lang=='uk' else 'uk'))


@lru_cache(maxsize=8192)
def intrinsic(source,path):
    """Read dimensions only from a local, immutable image, never an external URL."""
    file=(source/path).resolve()
    if not file.is_relative_to(source) or not file.is_file():raise ValueError(path)
    with file.open('rb') as f:head=f.read(512)
    if head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR':
        w,h=unpack('>II',head[16:24])
    elif file.suffix.lower()=='.svg':
        # Use the actual SVG viewport: older labels can extend below the PNG.
        tag=re.search(rb'<svg\b[^>]*>',head)
        box=tag and re.search(rb'\bviewBox=["\']0\s+0\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)["\']',tag[0])
        if not box:raise ValueError('missing SVG viewport: '+path)
        w,h=map(float,box.groups())
    else:raise ValueError('unknown reader image: '+path)
    if min(w,h)<=0 or max(w,h)>32768:raise ValueError(path)
    return w,h

def preview_index(source, out, pages):
    """Match only identical AO asset identities, ignoring resize parameters.
    Original clinical HTML and images remain byte-for-byte unchanged."""
    dimensions={}
    def png_size(path):
        if path not in dimensions:
            try:
                with (source/path).open('rb') as f: head=f.read(24)
                dimensions[path]=unpack('>II',head[16:24]) if head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR' else (0,0)
            except OSError: dimensions[path]=(0,0)
        return dimensions[path]
    groups=defaultdict(set)
    requested=defaultdict(set)
    origins={}
    for page in pages:
        for img in soup(source/page).select('img[data-original-src],img[data-source-url]'):
            origin=img.get('data-original-src') or img.get('data-source-url')
            u=urlsplit(origin)
            if u.scheme!='https' or u.hostname!='media.aofoundation.org':continue
            key=(u.hostname,u.path,tuple(sorted((k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if k.lower() not in {'w','h','width','height'})))
            target=local(page,img.get('data-ao-original-png') or img.get('src',''))
            if not target or not target.lower().endswith('.png') or not all(png_size(target)):continue
            groups[key].add(target)
            origins.setdefault(key,origin)
            if png_size(target)[0]<420 and not img.get('data-ao-localized-svg'):requested[target].add(key)
    mapped={}
    for target,keys in requested.items():
        w,h=png_size(target)
        best=set()
        for key in keys:
            candidates=[p for p in groups[key] if png_size(p)[0]>w*1.25 and abs((png_size(p)[0]/png_size(p)[1])/(w/h)-1)<=.04]
            if candidates:best.add(max(candidates,key=lambda p:(png_size(p)[0]*png_size(p)[1],p)))
        # A shared thumbnail is not upgraded when source identities disagree.
        if len(keys)==1 and len(best)==1:mapped[target]=next(iter(best))
    local_count=len(mapped)
    # Fetch only the very same original asset at a larger requested width.
    # No substitute drawing, AI reconstruction or modified source image.
    # Failure is nonfatal; exact local originals remain available offline.
    def valid_png(data):
        if len(data)<33 or data[:8]!=b'\x89PNG\r\n\x1a\n' or data[12:16]!=b'IHDR':return None
        width,height=unpack('>II',data[16:24])
        if not (1<=width<=5000 and 1<=height<=5000 and width*height<=16000000):return None
        pos=8;has_data=False
        while pos+12<=len(data):
            size=unpack('>I',data[pos:pos+4])[0];end=pos+12+size
            if end>len(data):return None
            tag=data[pos+4:pos+8]
            if zlib.crc32(data[pos+4:end-4])!=unpack('>I',data[end-4:end])[0]:return None
            if tag==b'IDAT':has_data=True
            if tag==b'IEND':return (width,height) if has_data and end==len(data) else None
            pos=end
        return None
    def retrieve(item):
        low,key=item;w,h=png_size(low);u=urlsplit(origins[key])
        # Skip constrained height / crop variants rather than assume equivalence.
        q=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if k.lower() not in {'w','h','width','height'}]
        q.append(('w','1000'))
        url=urlunsplit((u.scheme,u.netloc,u.path,urlencode(q),''))
        try:
            req=Request(url,headers={'User-Agent':'AO Pediatric reader educational asset verification','Accept':'image/png'})
            with urlopen(req,timeout=5) as response:
                final=urlsplit(response.geturl())
                if final.scheme!='https' or final.hostname!='media.aofoundation.org' or final.path!=u.path:return None
                data=response.read(5_000_001)
            if len(data)>5_000_000:return None
            dims=valid_png(data)
            if not dims:return None
            W,H=dims
            if W<420 or W<=w*1.25 or abs((W/H)/(w/h)-1)>.04:return None
            path='navigation/previews-hd/'+hashlib.sha256(data).hexdigest()+'.png'
            return low,path,data
        except Exception:return None
    unresolved=[(low,next(iter(keys))) for low,keys in requested.items() if low not in mapped and len(keys)==1]
    # The canonical site is untouched; successful new assets live only in the generated presentation.
    with ThreadPoolExecutor(max_workers=8) as pool:
        for result in pool.map(retrieve,unresolved):
            if result:
                low,path,data=result
                dest=out/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);mapped[low]=path
    return mapped,{'low_resolution_assets':len(requested),'exact_local_upgrades':local_count,'verified_source_downloads':len(mapped)-local_count,'unmatched_assets':len(requested)-len(mapped)}

def about_edition(page,lang):
    uk=lang=='uk'
    heading_text=T(lang,'AO Pediatric українською — більше, ніж переклад','AO Pediatric in Ukrainian — beyond translation')
    intro=T(lang,'Українська клінічна редакція AO Surgery Reference з дитячої ортопедії та травматології.','Ukrainian clinical edition of AO Surgery Reference for pediatric orthopaedics and traumatology.')
    features=[
        T(lang,'963 клінічні статті українською та англійською.','963 bilingual clinical articles (UA/EN).'),
        T(lang,'4 481 ілюстрація. Для 616 підготовлено українські позначення на зображенні або окремий ключ до них.','4,481 illustrations. For 616 of these, Ukrainian labels are provided on the image or in a separate key.'),
        T(lang,'Доказові клінічні доповнення.','Evidence-based clinical annotations.'),
        T(lang,'Двомовний пошук і медичний словник.','Bilingual search and medical glossary.'),
        T(lang,'Адаптивний інтерфейс, світла й темна теми.','Responsive interface with light and dark modes.')]
    free=T(lang,'Безкоштовно. Без реклами. Без реєстрації.','Free. Ad-free. No registration required.')
    copyright_text=T(lang,'© Усі авторські права на ориґінальні матеріали та ілюстрації AO належать відповідним правовласникам. Ориґінальні зображення збережено без змін, авторські позначення та посилання на джерела збережено, українські позначення й примітки доповнюють їх.','© All copyrights to the original AO content and illustrations remain with their respective rights holders. Original images, copyright notices and source references are preserved, alongside Ukrainian labels and annotations.')
    review=T(lang,'Незалежний освітній проєкт, що доповнює, а не замінює ориґінальне джерело. Клінічне рецензування триває.','An independent educational project that complements rather than replaces the original reference. Clinical review is ongoing.')
    funding=T(lang,'Проєкт створено виключно за власні кошти для некомерційного освітнього, науково-дослідницького та медичного використання.','Entirely self-funded and freely accessible for non-commercial educational, scientific, research and medical use.')
    links=[('https://www.drshlemko.com/2018/02/ao-pccf.html?m=1','AO PCCF — '+T(lang,'Всебічна дитяча класифікація переломів довгих кісток','Pediatric Comprehensive Classification of Long-Bone Fractures')),(SRC,T(lang,'Ориґінал AO Surgery Reference','Original AO Surgery Reference'))]
    return nav_row(page,lang,None,[(None,T(lang,'Про редакцію','About the edition'))])+heading(heading_text,intro)+'<article class="sr-about"><section class="sr-about-panel"><h2>'+T(lang,'Можливості редакції','Edition features')+'</h2><ul class="sr-about-features">'+''.join('<li>'+E(f)+'</li>' for f in features)+'</ul><p class="sr-about-free">'+E(free)+'</p></section><section class="sr-about-panel"><h2>'+T(lang,'Класифікація та джерела','Classification and sources')+'</h2><div class="sr-about-links">'+''.join('<a href="'+E(url)+'">'+E(label)+'</a>' for url,label in links)+a(page,T(lang,'ua/bibliography-v81.html','en/references.html'),T(lang,'Література','References'))+'</div></section><section class="sr-about-panel"><h2>'+T(lang,'Авторські права та клінічна відповідальність','Copyright and clinical responsibility')+'</h2><p>'+E(copyright_text)+'</p><p>'+E(review)+'</p></section><section class="sr-about-panel"><h2>'+T(lang,'Про проєкт','About the project')+'</h2><p>'+E(funding)+'</p><p class="sr-about-signature">'+T(lang,'З повагою,','Regards,')+'<strong>Dr Vasyl Shlemko</strong></p></section></article>'

def main():
    global UI_CSS,UI_VERSION,search_js
    source=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();css=Path(sys.argv[3]);assert source.is_dir() and not out.exists() and source!=out
    UI_CSS=css.read_text(encoding='utf-8');ui_js=(css.parent/'theme.js').read_text(encoding='utf-8');search_js=(css.parent/'search.js').read_text(encoding='utf-8')
    UI_VERSION=hashlib.sha256((UI_CSS+'\n'+ui_js+'\n'+search_js+'\n'+json.dumps(LEX,sort_keys=True)).encode()).hexdigest()[:12]
    shutil.copytree(source,out)
    # The archived legacy reader defaults to system and writes its own theme
    # before the modern reader initializes. Normalize only the generated copy.
    legacy=(source/'ua/reader-l14.js').read_text(encoding='utf-8')
    assert 'let state=read();function save()' in legacy
    legacy=legacy.replace('let state=read();function save()','let state=read();state.theme=document.documentElement.dataset.aoTheme==="dark"?"dark":"light";function save()',1)
    assert 'function applyTheme(){document.documentElement.dataset.aoTheme=state.theme;themeSelect.value=state.theme;}' in legacy
    legacy=legacy.replace('function applyTheme(){document.documentElement.dataset.aoTheme=state.theme;themeSelect.value=state.theme;}','function applyTheme(){state.theme=state.theme==="dark"?"dark":"light";document.documentElement.dataset.aoTheme=state.theme;themeSelect.value=state.theme;}',1)
    write(out,'ua/reader-l14.js',legacy)
    # Prevent inherited OS dark rules from overriding the explicit reader theme.
    # Only generated presentation styles are changed; the archive is immutable.
    for old_css in ('style.css','ua/reader-l14.css'):
        archived=(source/old_css).read_text(encoding='utf-8')
        def explicit_dark(match):
            inner=match.group(1)
            def prefix(rule):
                selectors=rule.group(1).strip()
                if selectors.startswith(':root[data-ao-theme=system]'):return ''
                return ','.join(':root[data-ao-theme=dark] '+s.strip() for s in selectors.split(','))+'{'+rule.group(2)+'}'
            return re.sub(r'([^{}]+)\{([^{}]*)\}',prefix,inner)
        archived=re.sub(r'@media\(prefers-color-scheme:dark\)\{((?:[^{}]|\{[^{}]*\})*)\}',explicit_dark,archived)
        write(out,old_css,archived)
    write(out,'navigation/reader.css',UI_CSS)
    write(out,'navigation/theme.js',ui_js)
    write(out,f'navigation/reader.{UI_VERSION}.css',UI_CSS)
    write(out,f'navigation/theme.{UI_VERSION}.js',ui_js)
    for version in COMPAT_VERSIONS:
        write(out,f'navigation/reader.{version}.css',UI_CSS)
        write(out,f'navigation/theme.{version}.js',ui_js)
    cache_skeleton(out)
    # Source paired index: authoritative titles and exact path pairs.
    raw=(source/'ua/fulltext-data.js').read_text(encoding='utf-8');rows=json.loads(raw.split('=',1)[1].strip().removesuffix(';'));assert len(rows)==963
    meta={}; original={}; stagepaths={}; regional=defaultdict(list); topics=[]; under_revision=set()
    for row in rows:
        uk,en,section,ut,et=row[:5];ut=ui_spelling(ut);assert (source/uk).is_file() and (source/en).is_file()
        h=soup(source/uk);head=h.find('header');hrefs=[a.get('href','') for a in head.find_all('a')] if head else []
        origin=next((v for v in hrefs if v.startswith(SRC)),None)
        row[3]=ut
        # Only classify complete source-verified language pairs as unavailable.
        unavailable=h.select_one('main [data-source-lacuna="procedure-under-revision"]') is not None
        if unavailable or row[6].strip()=='This procedure is currently under revision.':
            assert unavailable and row[6].strip()=='This procedure is currently under revision.',(uk,'check AO revision status')
            under_revision.update((uk,en))
        clean=searchable_uk(h)
        if clean:row[5]=clean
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
    # Exact verified language pairs, for internal links embedded in immutable clinical text.
    pairs={p:m['other'] for p,m in meta.items()}
    write(out,f'navigation/routes.{UI_VERSION}.js','window.AO_READER_ROUTES='+json.dumps(pairs,ensure_ascii=False,separators=(',',':'))+';')
    previews,preview_report=preview_index(source,out,[*meta,*(f'catalog/{r}.html' for r,_,_ in REGIONS)])
    write(out,f'navigation/previews.{UI_VERSION}.json',json.dumps(previews,ensure_ascii=False,separators=(',',':')))
    for version in COMPAT_VERSIONS:
        for stem,ext in [('routes','js'),('previews','json')]:
            shutil.copyfile(out/f'navigation/{stem}.{UI_VERSION}.{ext}',out/f'navigation/{stem}.{version}.{ext}')
    for stem,ext in [('routes','js'),('previews','json')]:
        shutil.copyfile(out/f'navigation/{stem}.{UI_VERSION}.{ext}',out/f'navigation/{stem}.{ext}')
    print('R18 preview audit:',json.dumps(preview_report))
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
            uk_title=ui_spelling(fracture_title('uk'));en_title=fracture_title('en');key=meta[links['uk'][0]]['key']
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
            image=previews.get(image,image)
            card={'r':r,'id':c.get('id'),'key':key,'group':g,'code':code,'titles':{'uk':uk_title,'en':en_title},'image':image,'links':links};cards[r].append(card);count+=1
            if key:cardkeys[key]=card
            for lang in ('uk','en'):
                for i,t in enumerate(links[lang]):cardpaths[t]=(card,2 if i==0 else 3)
    assert count==121 and len(cardpaths)==484, (count,len(cardpaths))
    # Prefer explicit treatment-option links over inferred source path prefixes.
    treatment_parents=defaultdict(list)
    for rs in cards.values():
        for card in rs:
            for lang in ('uk','en'):
                option=card['links'][lang][1]
                for link in soup(source/option).select('main article a[data-original-href]'):
                    target=local(option,link.get('href','') or '')
                    if not target:continue
                    if target not in meta or meta[target]['lang']!=lang:target=alt(target,lang)
                    if target not in meta or target in cardpaths:continue
                    if meta[target]['r']!=card['r']:continue
                    if card not in treatment_parents[target]:treatment_parents[target].append(card)
    assert len({fracture_anchor(c) for rs in cards.values() for c in rs})==count
    # Build new static landing pages and regional fracture cards.
    for lang in ('uk','en'):
        write(out,home(lang),home_html(home(lang),lang))
        for r,_,_ in REGIONS:
            page=region_page(r,lang);other=region_page(r,'en' if lang=='uk' else 'uk');body=nav_row(page,lang,home(lang),[(None,name(r,lang))])+steps(page,lang,r,stage=2)+heading(name(r,lang),T(lang,'Виберіть тип перелому','Select fracture type'))
            groups=[('epi','Епіфізарні та епіметафізарні переломи','Epiphyseal and epimetaphyseal'),('meta','Метафізарні переломи','Metaphyseal'),('shaft','Діяфізарні переломи','Diaphyseal'),('other','Інші ушкодження','Other injuries')]
            if r=='distal-forearm':groups=[('meta-both','Метафізарні переломи обох кісток','Metaphyseal both bones'),('meta-radius','Метафізарні переломи променевої кістки','Metaphyseal radius'),('meta-ulna','Метафізарні переломи ліктьової кістки','Metaphyseal ulna'),('epi-both','Епіфізарні переломи обох кісток','Epiphyseal both bones'),('epi-radius','Епіфізарні переломи променевої кістки','Epiphyseal radius'),('epi-ulna','Епіфізарні переломи ліктьової кістки','Epiphyseal ulna')]
            elif r=='proximal-forearm':groups=[('epi-radius','Променева кістка — епіфізарні переломи','Radius, epiphyseal'),('meta-radius','Променева кістка — метафізарні переломи','Radius, metaphyseal'),('meta-ulna','Ліктьова кістка — метафізарні переломи','Ulna, metaphyseal'),('both','Ушкодження обох кісток','Both bone injuries')]
            elif r=='distal-tibia-fibula':groups=[('meta-tibia','Метафіз великогомілкової кістки','Metaphyseal tibia'),('meta-fibula','Метафіз малогомілкової кістки','Metaphyseal fibula'),('epi-tibia','Епіфіз великогомілкової кістки','Epiphyseal tibia'),('epi-fibula','Епіфіз малогомілкової кістки','Epiphyseal fibula'),('ligament','Ушкодження кісточок і зв’язок','Malleolar and ligament injuries')]
            elif r=='forearm-shaft':groups=[('both','Обидві кістки','Both bones'),('radius','Променева кістка','Radius'),('ulna','Ліктьова кістка','Ulna')]
            elif r=='tibial-shaft':groups=[('tibia','Великогомілкова кістка','Tibia'),('fibula','Малогомілкова кістка','Fibula')]
            assert set(c['group'] for c in cards[r]) <= {g[0] for g in groups}, (r,[c['group'] for c in cards[r]])
            body+='<nav class="sr-local-nav sr-module-tabs" aria-label="'+T(lang,'Розділи модуля','Module sections')+'">'+''.join(f'<a href="#{g}">{E(T(lang,u,e))}</a>' for g,u,e in groups if any(c['group']==g for c in cards[r]))+'<a href="#clinical-resources">'+T(lang,'Клінічні матеріали','Clinical resources')+'</a></nav>'
            clinical_groups=[('assessment','Обстеження пацієнта','Patient assessment'),('complications','Ускладнення та технічні помилки','Complications and technical failures')]
            for key,u,e in groups:
                cs=[c for c in cards[r] if c['group']==key]
                if not cs:continue
                body+='<section class="sr-section" id="'+key+'"><h2>'+T(lang,u,e)+'</h2><div class="sr-card-grid">'
                for c in cs:
                    definition,indications=c['links'][lang];label=c['titles'][lang];code=c['code']
                    body+='<article class="sr-card" id="'+E(fracture_anchor(c))+'"><a class="sr-card-image" href="'+E(rel(page,definition))+'"><img loading="lazy" src="'+E(rel(page,c['image']))+'" alt="'+E(label)+'"></a><div class="sr-card-body">'+('<span class="sr-code">'+E(code)+'</span>' if code and not label.startswith(code) else '')+'<h3>'+a(page,definition,label)+'</h3><div class="sr-card-actions">'+a(page,definition,T(lang,'Визначення','Definition'),'sr-button')+a(page,indications,T(lang,'Вибір лікування','Treatment options'),'sr-button sr-primary')+'</div></div></article>'
                body+='</div></section>'
            body+='<section class="sr-section" id="clinical-resources"><h2>'+T(lang,'Клінічні матеріали','Clinical resources')+'</h2><div class="sr-resource-grid">'
            for seg,u,e in [('further-reading','Анатомія та діягностика','Anatomy and assessment'),('approach','Хірургічні доступи','Surgical approaches'),('preparation','Підготовка та укладання пацієнта','Patient preparation and positioning')]:
                rr=[x for x in regional[r] if len(x[4])>=3 and x[4][1]==seg and (seg!='further-reading' or not resource_subgroup(x[4]))];
                if rr:body+='<details class="sr-resource" id="resource-'+seg+'"><summary>'+T(lang,u,e)+'</summary><ul>'+''.join('<li>'+a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3])+'</li>' for x in rr)+'</ul></details>'
            for key,u,e in clinical_groups:
                rr=[x for x in regional[r] if resource_subgroup(x[4])==key]
                if rr:body+='<details class="sr-resource" id="resource-'+key+'"><summary>'+T(lang,u,e)+'</summary><ul>'+''.join('<li>'+a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3])+'</li>' for x in rr)+'</ul></details>'
            body+='<details class="sr-resource" id="resource-principles"><summary>'+T(lang,'Загальні принципи та базові техніки','Principles and basic techniques')+'</summary><ul><li>'+a(page,f'navigation/{lang}/topics.html#essential',T(lang,'Основні принципи','Essential concepts'))+'</li><li>'+a(page,f'navigation/{lang}/topics.html#techniques',T(lang,'Базові техніки','Basic techniques'))+'</li></ul></details>'
            body+='</div>'+a(page,'pages/pediatric-trauma/'+r+('.uk.html' if lang=='uk' else '.html'),T(lang,'Про розділ','About this section'),'sr-button sr-region-about')+'</section>'
            write(out,page,shell(page,lang,name(r,lang),body,other))
        page=f'navigation/{lang}/topics.html';body=nav_row(page,lang,home(lang),[(None,T(lang,'Загальні принципи','Principles'))])+heading(T(lang,'Загальні принципи','Principles'),T(lang,'Клінічні матеріали та базові техніки','Clinical resources and basic techniques'))
        # R42: one compact disclosure per topic, with no duplicated shortcut list.
        # Keep legacy fragment identifiers and every canonical article destination.
        body+='<div class="sr-directory sr-grouped-directory">'
        for seg,key,u,e in [('further-reading','essential','Основи дитячої травматології','Essentials of pediatric trauma'),('basic-technique','techniques','Базові хірургічні техніки','Basic surgical techniques')]:
            rr=[x for x in topics if x[4] and x[4][0]==seg]
            body+='<details class="sr-resource sr-directory-group" id="'+key+'"><summary><span>'+T(lang,u,e)+'</span></summary><ul class="sr-directory-items">'+''.join('<li>'+a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3])+'</li>' for x in rr)+'</ul></details>'
        for seg,key,u,e in [('approach','all-approaches','Хірургічні доступи','Surgical approaches'),('preparation','all-preparations','Підготовка та укладання пацієнта','Patient preparation and positioning'),('further-reading','all-reading','Анатомія та діягностика','Regional anatomy and assessment')]:
            body+='<details class="sr-resource sr-directory-group" id="'+key+'"><summary><span>'+T(lang,u,e)+'</span></summary><div class="sr-resource-grid sr-directory-regions">'
            for r,_,_ in REGIONS:
                rr=[x for x in regional[r] if len(x[4])>=3 and x[4][1]==seg]
                if rr:body+='<details class="sr-resource sr-directory-region" id="'+key+'-'+r+'"><summary><span>'+E(name(r,lang))+'</span></summary><ul>'+''.join('<li>'+a(page,x[0 if lang=='uk' else 1],x[2 if lang=='uk' else 3])+'</li>' for x in rr)+'</ul></details>'
            body+='</div></details>'
        body+='<details class="sr-resource sr-directory-group" id="author-clinical-resource"><summary><span>'+T(lang,'Практичний клінічний посібник','Practical clinical guide')+'</span></summary><ul class="sr-directory-items"><li><a href="https://www.drshlemko.com/2026/05/paediatric-fractures-dislocations-and.html" rel="noopener noreferrer">'+T(lang,'Дитячі переломи, вивихи та ушкодження: вікова таблиця лікування — В. Шлемко','Paediatric fractures, dislocations and injuries: age-stratified management — V. Shlemko')+'</a></li></ul></details>'
        body+='</div>'
        write(out,page,shell(page,lang,T(lang,'Загальні принципи','Principles'),body,f'navigation/{"en" if lang=="uk" else "uk"}/topics.html'))
    # Reverse map for exact shared-technique navigation, independent of link label.
    option_targets=defaultdict(set)
    for target,parents in treatment_parents.items():
        for c in parents:
            option_targets[c['links'][meta[target]['lang']][1]].add(target)
    # Landing and old start links remain valid; language route is explicit.
    write(out,'index.html',home_html('index.html','uk'));write(out,'start.html',home_html('start.html','uk'))
    # Preserve source clinical main exactly except an anchor/optional link inserted before it.
    n=0
    for path,m in meta.items():
        p=out/path;old=p.read_text(encoding='utf-8');lang=m['lang'];r=m['r'];card_stage=cardpaths.get(path)
        candidates=treatment_parents.get(path,[])
        inferred=cardkeys.get(m['key'])
        card=card_stage[0] if card_stage else candidates[0] if len(candidates)==1 else inferred
        if not card_stage and len(candidates)>1:
            # A shared technique may belong to several diagnoses. Use the source header's
            # explicit backlink when available; otherwise do not invent a unique parent.
            explicit={local(path,a.get('href','')) for a in soup(source/path).select('header nav.card-links a')}
            matches=[c for c in candidates if any(t in explicit for t in c['links'][lang])]
            card=matches[0] if len(matches)==1 else inferred if inferred in candidates else None
        if card and not card_stage:m['search_context']=card['titles'][lang]
        stage=card_stage[1] if card_stage else (4 if card else (2 if r else 1))
        items=[]
        if r:items.append((diagnosis_page(r,lang,card),name(r,lang)))
        if card and stage==4:items.append((card['links'][lang][1],card['titles'][lang]))
        leaf=T(lang,'Визначення','Definition') if card_stage and stage==2 else T(lang,'Вибір лікування','Treatment options') if card_stage and stage==3 else m['title']
        if items and leaf.strip().casefold()==items[-1][1].strip().casefold():leaf=T(lang,'Про розділ','About this section')
        items.append((None,leaf))
        parent=(card['links'][lang][1] if card and stage==4 else card['links'][lang][0] if card and stage==3 else diagnosis_page(r,lang,card) if r else f'navigation/{lang}/topics.html')
        if not card and r and len(m['parts'])>=3 and m['parts'][1] in {'approach','preparation','further-reading'}:
            parent=region_page(r,lang)+'#resource-'+(resource_subgroup(m['parts']) or m['parts'][1])
        elif not card and not r and m['parts'] and m['parts'][0] in {'basic-technique','further-reading'}:
            parent=f'navigation/{lang}/topics.html#'+('techniques' if m['parts'][0]=='basic-technique' else 'essential')
        extra=top(path,lang,m['other'])+'<div class="sr-article-nav">'+nav_row(path,lang,parent,items)+steps(path,lang,r,card,stage)
        if card:
            extra+='<nav class="sr-local-nav sr-article-tabs" aria-label="'+T(lang,'Перелом і лікування','Fracture and treatment')+'">'+a(path,card['links'][lang][0],T(lang,'Визначення перелому','Fracture definition'),current='page' if stage==2 else None)+a(path,card['links'][lang][1],T(lang,'Вибір лікування','Treatment options'),current='page' if stage==3 else None)+'</nav>'
            if stage==4:extra+='<div class="sr-path-context">'+a(path,card['links'][lang][1],T(lang,'Усі методи цього перелому','All treatment options'),'sr-back-to-options')+'</div>'
        extra+='</div>'
        # Strip only technical header metadata; preserve authors, navigation to source and clinical cautions.
        match=re.search(r'<body\b[^>]*>',old,re.I);assert match,path
        parents=[{'option':c['links'][lang][1],'definition':c['links'][lang][0],'diagnosis':diagnosis_page(c['r'],lang,c),'title':c['titles'][lang]} for c in candidates]
        old=old[:match.start()]+match.group(0)[:-1]+' data-sr-parents="'+E(json.dumps(parents,ensure_ascii=False,separators=(',',':')))+'" data-sr-method-targets="'+E(json.dumps(sorted(option_targets.get(path,())) ,ensure_ascii=False,separators=(',',':')))+'" data-sr-stage="'+str(stage)+'" data-sr-options="'+('true' if card_stage and stage==3 else 'false')+'">'+extra+old[match.end():]
        revisions=under_revision.intersection(option_targets.get(path,()))
        if revisions:
            assert card_stage and stage==3,path
            old=old.replace(' data-sr-options="true"',' data-sr-options="true" data-sr-under-revision="'+E(json.dumps(sorted(revisions)))+'"',1)
        # Normalize the presentation viewport without touching clinical main markup.
        old=re.sub(r'(<meta\b[^>]*\bname=["\']viewport["\'][^>]*>)',lambda m: re.sub(r'\bcontent=["\'][^"\']*["\']','content="width=device-width,initial-scale=1,viewport-fit=cover"',m.group(0),count=1),old,count=1,flags=re.I)
        # Language and theme belong to the reader shell, not the source article.
        old=re.sub(r'<html\b[^>]*>', '<html lang="'+lang+'" translate="no">',old,count=1,flags=re.I)
        old=boot_legacy_head(old,path)
        # Per-article verified previews; older cached HTML retains the global index.
        preview_map={}
        label_eligible=lang=='uk' and card_stage and stage==3
        presentation=BeautifulSoup(old,'html.parser')
        # Reserve the actual geometry without rewriting the archived clinical markup.
        # Keep it fixed during a higher-resolution substitution (object-fit: contain).
        image_slots=[]
        for image in presentation.select('main img[src]'):
            key=local(path,image['src'])
            if not key:raise ValueError((path,image['src']))
            image_slots.append(intrinsic(source,key))
        if image_slots:
            data=json.dumps(image_slots,separators=(',',':'))
            old=old.replace(' data-sr-stage="',' data-sr-image-slots="'+data+'" data-sr-stage="',1)
        if label_eligible:
            # Only literal labels on this route. The article and its links remain byte-identical.
            labels=method_labels(presentation)
            if labels:
                data=E(json.dumps(labels,ensure_ascii=False,separators=(',',':')))
                old=old.replace(' data-sr-options="true"',' data-sr-options="true" data-sr-method-labels="'+data+'"',1)
        if previews:
            for img in presentation.select('main img[src]'):
                if img.get('data-ao-localized-svg'):continue
                key=local(path,img.get('src',''))
                if key in previews:preview_map[key]=previews[key]
        preview_json=json.dumps(preview_map,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
        old=old.replace('</head>','<link rel="stylesheet" href="'+asset(path,'reader.css')+'"><script type="application/json" id="sr-page-previews">'+preview_json+'</script><script defer src="'+asset(path,'routes.js')+'"></script></head>',1)
        hmatch=re.search(r'<header\b[^>]*>.*?</header>',old,re.S|re.I)
        if hmatch:
            header=BeautifulSoup(hmatch.group(0),'html.parser').header
            for tag in header.find_all(['p','small'],recursive=False):
                tx=title(tag);low=tx.lower()
                if tag.get('class') and 'figure-meta' in tag['class'] or (re.search(r'(\bv\d+\b|\brc\b|локальн(ий|ого) читач|офлайн|наявність ілюстрацій перевірено|українська навігація|локальні файли|illustrations available|offline copy|working translation)',low,re.I) and not re.search(r'автор|editor|author|показан|застереж|contraindicat',low,re.I)):
                    tag.decompose()
            for link in header.select('a'):
                href=link.get('href','');target=local(path,href)
                if target in ['index.html','ua/index.html','supplement/index.html','start.html']:
                    link['href']=rel(path,home(lang));link.string=T(lang,'Анатомія','Anatomy')
                elif 'image-catalog' in href:link.decompose()
            # Remove duplicated navigation; the header switcher is the sole paired-language route.
            seen={rel(path,home(lang)),rel(path,m['other'])}
            for link in header.select('a'):
                href=link.get('href','');
                if href in seen or local(path,href)==m['other'] or local(path,href) in {'supplement/index.html','index.html','start.html','ua/index.html'}:link.decompose()
                else:seen.add(href)
            for tag in list(header.find_all(['p','small'],recursive=False)):
                if re.match(r'^(Автори розділу|Автори:|Authors|Section authors|Editor|Відповідальний редактор)',title(tag),re.I):
                    details=BeautifulSoup('<details class="sr-credits"><summary>'+T(lang,'Автори та редактори','Authors and editors')+'</summary></details>','html.parser').details
                    tag.replace_with(details);details.append(tag)
            # Source headers may have Ukrainian chrome even on the English originals.
            labels={'Визначення':'Definition','Вибір лікування':'Treatment options','Оригінал AO':'AO source','Доповнення':'Additional resources','Зміст':'Contents','Пошук':'Search','Назад':'Back'}
            if lang=='uk':labels={v:k for k,v in labels.items()}
            for link in header.select('a'):
                if title(link) in labels:link.string=labels[title(link)]
                if lang=='uk' and title(link)=='Оригінал AO':link.string='Ориґінал AO'
            # R43: English originals may carry a Ukrainian header title; use the paired English title.
            h1=header.find('h1')
            if lang=='uk' and h1:
                for node in list(h1.find_all(string=True)):
                    if not node.find_parent(lang='en'):node.replace_with(ui_spelling(str(node)))
            if lang=='en' and h1 and CYRILLIC.search(title(h1)) and m['title'].strip() and not CYRILLIC.search(m['title']):
                h1.string=m['title'].strip()
            # The generated tabs already expose these exact destinations.
            if card:
                for link in list(header.select('nav.card-links a')):
                    if local(path,link.get('href','')) in card['links'][lang]:link.decompose()
            for link in list(header.select('nav a')):
                if link.get('href','').startswith(SRC):
                    credit=header.select_one('.sr-credits')
                    if not credit:
                        credit=BeautifulSoup('<details class="sr-credits"><summary>'+T(lang,'Джерело та автори','Source and authors')+'</summary></details>','html.parser').details
                        header.append(credit)
                    link.extract();credit.append(link)
            for nav in header.select('nav'):
                if not nav.find('a'):nav.decompose()
            if r and len(m['parts'])==1:
                l=BeautifulSoup(a(path,region_page(r,lang),T(lang,'Вибрати тип перелому','Choose fracture type'),'sr-button sr-primary'),'html.parser').a;header.append(l)
            old=old[:hmatch.start()]+str(header)+old[hmatch.end():]
        # One document-title pattern across the reader; card pages name the fracture.
        doc_title=(card_stage[0]['titles'][lang]+' — '+(T(lang,'визначення','definition') if stage==2 else T(lang,'вибір лікування','treatment options'))) if card_stage else m['title'].strip()
        if doc_title and not (lang=='en' and CYRILLIC.search(doc_title)):
            old=re.sub(r'<title>.*?</title>','<title>'+E(doc_title)+' | AO Pediatric</title>',old,count=1,flags=re.S|re.I)
        if card_stage and stage==3:old=re.sub(r'(<main\b[^>]*>)',r'\1<span id="ao-treatment-options"></span>',old,count=1,flags=re.I)
        # Preserve source clinical main bytes (the only insertion is a navigation anchor).
        original_main=re.search(r'<main\b[^>]*>.*?</main>',p.read_text(encoding='utf-8'),re.S|re.I)
        result_main=re.search(r'<main\b[^>]*>.*?</main>',old,re.S|re.I)
        assert original_main and result_main and original_main.group(0)==result_main.group(0).replace('<span id="ao-treatment-options"></span>',''),path
        old=old.replace('</body>',footer(lang,path)+'</body>',1)
        # Keep original clinical markup; hide redundant paired-language controls only at presentation level.
        write(out,path,old);n+=1
    assert n==1926
    # The verified site archive is unchanged. Rebuild only its browser index
    # from the corresponding 963 Ukrainian article elements, in the same order.
    browser_data='window.AO_FULLTEXT='+json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';'
    write(out,'ua/fulltext-data.js',browser_data)
    packed_index,packed=pack_search_index(rows)
    (out/packed_index).write_bytes(packed)
    print('Paired index bytes',len(browser_data.encode()),'->',len(packed))
    # R43: both search pages share the reader shell, one script and region filters.
    # Search metadata in AO_FULLTEXT order: anatomical region and an unambiguous title.
    search_meta=[]
    for row in rows:
        uk,en=row[0],row[1];item=[meta[uk]['r'] or 'general']
        for lang,path,t in [('uk',uk,row[3]),('en',en,row[4])]:
            cs=cardpaths.get(path)
            label=meta[path]['title']
            if cs:label=cs[0]['titles'][lang]+' — '+(T(lang,'визначення','definition') if cs[1]==2 else T(lang,'вибір лікування','treatment options'))
            elif meta[path].get('search_context') and meta[path]['search_context'].casefold() not in label.casefold():
                label+=' · '+meta[path]['search_context']
            item.append(label)
        search_meta.append(item)
    write(out,f'navigation/search-meta.{UI_VERSION}.js','window.AO_SEARCH_META='+json.dumps(search_meta,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';')
    # The same versioned entry point is used by cached and fresh search shells.
    config_terms=json.dumps(LEX['search'],ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    write(out,f'navigation/search.{UI_VERSION}.js','window.AO_SEARCH_TERMS='+config_terms+';\n'+search_js)
    # R52: cached search shells require both versioned assets, not just reader CSS.
    for version in COMPAT_VERSIONS:
        for stem in ('search','search-meta'):
            shutil.copyfile(out/f'navigation/{stem}.{UI_VERSION}.js',out/f'navigation/{stem}.{version}.js')
    for stem in ('search','search-meta'):
        shutil.copyfile(out/f'navigation/{stem}.{UI_VERSION}.js',out/f'navigation/{stem}.js')
    for lang,page in [('uk','ua/fulltext-v100.html'),('en','en/search.html')]:
        write(out,page,search_html(page,lang,packed_index))
    # Legacy search script remains available to previously cached pages.
    page='ua/fulltext-v100.js';js=(source/page).read_text(encoding='utf-8')
    js=js.replace('Не вдалося завантажити локальний індекс.','Пошук тимчасово недоступний.').replace('Знайдено ${found.length} пар сторінок. Показано ${shown}.','Знайдено: ${found.length}. Показано: ${shown}.').replace('Індекс готовий: ${index.length} пар сторінок.','Введіть клінічний термін або код класифікації.')
    write(out,page,js)
    # Keep query and filters when changing the search interface language.
    js=(out/'ua/fulltext-v100.js').read_text(encoding='utf-8')
    js=js.replace("const initial=readState", "const switcher=document.querySelector('.sr-language');function updateSwitch(){if(!switcher)return;const u=new URL(switcher.getAttribute('href'),location.href);u.search=stateParams(q.value,l.value,s.value).toString();switcher.href=u.href;}\nconst initial=readState")
    js=js.replace("s.value=initial.section;", "s.value=initial.section;updateSwitch();").replace("function remember(){", "function remember(){updateSwitch();")
    js=js.replace("nav.append(link('UA',r[0],'uk'),link('EN',r[1],'en'));el.append(g,h,p,nav);","el.append(g,h,p);")
    js=js.replace("const initial=readState(new URLSearchParams(location.search),sections);","const initial=readState(new URLSearchParams(location.search),sections);initial.lang=document.documentElement.lang==='en'?'en':'uk';")
    js=js.replace("l.value='both'","l.value=document.documentElement.lang==='en'?'en':'uk'")
    # No alternate-language results, even if an old URL carries the other language.
    js=js.replace('found=search(index,submittedQuery,l.value,s.value)','found=search(index,submittedQuery,document.documentElement.lang==="en"?"en":"uk",s.value)')
    js=js.replace("u.search=stateParams(q.value,l.value,s.value).toString()","u.search=stateParams(q.value,document.documentElement.lang==='en'?'uk':'en',s.value).toString()")
    write(out,'ua/fulltext-v100.js',js)
    for u,e in {'Пошук тимчасово недоступний.':'Search is temporarily unavailable.','Знайдено: ':'Found: ','. Показано: ':'. Showing: ','Введіть клінічний термін або код класифікації.':'Enter a clinical term or classification code.','Введіть пошуковий запит.':'Enter a search query.','Мовні версії документа':'Article languages'}.items():js=js.replace(u,e)
    section_names={r:e for r,u,e in REGIONS}
    section_names.update({'further-reading':'Further reading','basic-technique':'Basic techniques'})
    js=js.replace('const index=prepare', 'const sectionNames='+json.dumps(section_names)+';function sectionLabel(key){const row=window.AO_FULLTEXT.find(r=>r[2]===key);const path=row?row[1]:"";const region=Object.keys(sectionNames).find(k=>path.includes("/"+k+"/")||path.endsWith("/"+k+".html"));return region?sectionNames[region]:key;}\nconst index=prepare')
    js=js.replace('o.textContent=name;','o.textContent=sectionLabel(name);').replace('g.textContent=r[2];','g.textContent=sectionLabel(r[2]);')
    write(out,'en/search.js',js)
    # Bibliography: retain primary URL, title, ordering and original anchor ID; omit verification logs.
    page='ua/bibliography-v81.html';h=soup(source/page);refs=h.select('ol > li');assert len(refs)==381
    body=nav_row(page,'uk',None,[(None,'Література')])+heading('Література','Клінічні настанови, дослідження та джерела')+'<ol class="sr-references">'
    for item in refs:
        link=item.find('a',recursive=False);assert link and link.get('href','').startswith(('https://','http://'))
        body+='<li id="'+E(item.get('id',''))+'"><a href="'+E(link['href'])+'" rel="noreferrer">'+E(title(link))+'</a></li>'
    body+='</ol>';write(out,page,shell(page,'uk','Література',body,'en/references.html'))
    enpage='en/references.html';enbody=nav_row(enpage,'en',None,[(None,'References')])+heading('References','Clinical guidance, studies and sources')+body[body.index('<ol class="sr-references">'):];write(out,enpage,shell(enpage,'en','References',enbody,page))
    page='ua/glossary.html';h=soup(source/page);table=h.find('table');assert table
    imaging=glossary_markup(table)
    body=nav_row(page,'uk',None,[(None,'Термінологія')])+heading('Термінологія EN–UA','Клінічні терміни та їхні українські відповідники')+'<p>Враховуйте клінічний контекст; це редакційний словник, а не офіційний словник AO.</p>'+imaging+'<div class="sr-table">'+str(table)+'</div>';write(out,page,shell(page,'uk','Термінологія',body,'en/glossary.html'))
    enpage='en/glossary.html';enbody=nav_row(enpage,'en',None,[(None,'Terminology')])+heading('EN–UA terminology','Clinical terms and their Ukrainian equivalents')+'<div class="sr-table">'+str(table)+'</div>';write(out,enpage,shell(enpage,'en','Terminology',enbody,page))
    page='ua/release-v100.html';write(out,page,shell(page,'uk','Про редакцію',about_edition(page,'uk'),'en/about.html'))
    enpage='en/about.html';write(out,enpage,shell(enpage,'en','About the edition',about_edition(enpage,'en'),page))
    legacy_wrapped=unify_legacy_pages(out,cards,source)
    # Validate new pages, navigation links on all paired articles, and all original image hashes.
    checks=0
    presentation_inventory=defaultdict(int)
    for p in [out/'index.html',out/'start.html',out/'ua/index.html',out/'en/index.html',out/'ua/fulltext-v100.html',out/'en/search.html',out/'ua/bibliography-v81.html',out/'ua/glossary.html',out/'ua/release-v100.html',out/'en/about.html',out/'en/glossary.html',out/'en/references.html',*out.glob('navigation/*/*.html'),*legacy_wrapped,*(out/x for x in meta)]:
        path=p.relative_to(out).as_posix();h=soup(p)
        if path in meta:
            presentation_inventory['articles']+=1
            reserved=json.loads(h.body.get('data-sr-image-slots','[]'))
            imgs=h.select('main img[src]')
            assert len(reserved)==len(imgs),(path,len(reserved),len(imgs))
            presentation_inventory['reserved_images']+=len(reserved)
            for selector,key in [('.ua-editorial','source_caution_blocks'),('.ua-clinical-editorial','clinical_editorial_notes'),('[data-source-lacuna="indications"]','indication_gaps'),('[class^="ua-graphic-localization-"]','graphic_metadata_blocks'),('.ua-caption,.ua-figcaption','caption_blocks')]:
                presentation_inventory[key]+=len(h.select(selector))
        nodes=h.select('.sr-top a,.sr-article-nav a,.sr-nav-page a,.sr-nav-page img,.sr-nav-page form,.sr-nav-page script[src]')
        for x in nodes:
            href=x.get('href') or x.get('src') or x.get('action');target=local(path,href) if href else None
            if target:
                assert (out/target).is_file(),(path,href,target);checks+=1
                if '#fracture-' in href:
                    assert soup(out/target).find(id=urlsplit(href).fragment),(path,href,target)
    assert sum(len(soup(out/region_page(r,'uk')).select('.sr-card')) for r,_,_ in REGIONS)==121
    assert sum(len(soup(out/region_page(r,'en')).select('.sr-card')) for r,_,_ in REGIONS)==121
    images=[p for p in source.rglob('*') if p.is_file() and p.suffix in {'.png','.svg'}];assert len(images)==5097
    assert all(sha(p)==sha(out/p.relative_to(source)) for p in images)
    report={'preview_audit':preview_report,'paired_articles':n,'regions':len(REGIONS),'fracture_cards':count,'navigation_links_checked':checks,'unchanged_images':len(images),'clinical_main_preserved':True,'presentation_inventory':dict(presentation_inventory),'pediatric_artwork_cached':bool(SKELETON_LOCAL),'owner_artwork':USER_ART,'navigation_models':sorted(USER_MODELS),'ui_version':UI_VERSION,'source_files':sum(p.is_file() for p in source.rglob('*')),'output_files':sum(p.is_file() for p in out.rglob('*')),'output_bytes':sum(p.stat().st_size for p in out.rglob('*') if p.is_file())}
    assert report['output_bytes']<1_000_000_000
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
