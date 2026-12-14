#!/usr/bin/env python3
"""Browser smoke tests at the GitHub project URL layout."""
import functools, shutil, sys, tempfile, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

def audit_r13(source,base,browser):
    """Exhaustive bilingual route checks plus responsive browser/iframe tests."""
    import json, posixpath
    from urllib.parse import urlsplit, unquote
    from bs4 import BeautifulSoup
    def parse(path):
        return BeautifulSoup((source/path).read_text(encoding='utf-8'),'html.parser')
    def target(path,href):
        u=urlsplit(href)
        assert not u.scheme and not u.netloc, (path,href)
        return posixpath.normpath(posixpath.join(posixpath.dirname(path),unquote(u.path))) if u.path else path,unquote(u.fragment)
    route_file=source/'navigation/routes.js'
    route_bytes=route_file.read_bytes()
    assert all(p.read_bytes()==route_bytes for p in (source/'navigation').glob('routes.*.js'))
    pairs=json.loads(route_file.read_text(encoding='utf-8').split('=',1)[1].strip().removesuffix(';'))
    assert len(pairs)==1926 and all(pairs.get(b)==a and (source/a).is_file() for a,b in pairs.items())
    import re
    numbered_original=re.compile(r'^(?:(?:Англомовний|Англійський) оригінал|English original)\s*(?:№|#|No\.?)\s*\d+\s*$',re.I)
    original_examples=[]
    technical_examples=[]
    editorial_examples=[]
    table_examples=[]
    preview_index=json.loads((source/'navigation/previews.json').read_text(encoding='utf-8'))
    preview_pages=0
    for a,b in pairs.items():
        assert a.endswith('.uk.html') != b.endswith('.uk.html'), (a,b)
        doc=parse(a)
        if doc.select('main .ua-editorial'):editorial_examples.append(a)
        # Collect every actual source page with the reported technical paragraph.
        if any('Деякі вихідні alt-описи помилково стосуються щелепно-лицевої хірургії.' in p.get_text(' ',strip=True) for p in doc.select('main .ua-editorial p')):
            technical_examples.append(a)
        page_map=json.loads(doc.select_one('#sr-page-previews').string)
        assert all(preview_index.get(key)==value and (source/value).is_file() for key,value in page_map.items()),a
        if page_map:preview_pages+=1
        if len(table_examples)<4 and a.endswith('.uk.html') and doc.select_one('main table'):table_examples.append(a)
        for link in doc.select('main a[href]'):
            label=' '.join(link.get_text(' ',strip=True).split())
            if numbered_original.fullmatch(label):
                original_examples.append((a,label))
                break
        switch=doc.select_one('.sr-language')
        assert switch and target(a,switch['href'])==(b,''), a
    assert preview_pages>0
    region_paths=sorted(p.relative_to(source).as_posix() for p in (source/'navigation/uk').glob('*.html') if p.name!='topics.html')
    assert len(region_paths)==12
    cards=0;destinations=set()
    for uk_path in region_paths:
        en_path=uk_path.replace('/uk/','/en/',1)
        docs=[parse(uk_path),parse(en_path)]
        cardsets=[{c['id']:c for c in d.select('.sr-card')} for d in docs]
        assert cardsets[0].keys()==cardsets[1].keys(),uk_path
        cards+=len(cardsets[0])
        for anchor in cardsets[0]:
            links=[]
            for path,cs in zip([uk_path,en_path],cardsets):
                actions=cs[anchor].select('.sr-card-actions a')
                assert len(actions)==2,(path,anchor)
                ts=[target(path,a['href'])[0] for a in actions]
                for stage,dest in enumerate(ts,2):
                    assert dest in pairs,(path,anchor,dest)
                    destinations.add(dest)
                    article=parse(dest)
                    assert article.body.get('data-sr-stage')==str(stage),dest
                    assert target(dest,article.select('.sr-steps .sr-step')[1]['href'])==(path,anchor),dest
                    assert target(dest,article.select_one('.sr-language')['href'])==(pairs[dest],''),dest
                links.append(ts)
            assert [pairs[t] for t in links[0]]==links[1],(uk_path,anchor)
    assert cards==121 and len(destinations)==484,(cards,len(destinations))
    # R33: verify direct regional clinical resources and meaningful return routes.
    for uk_path in region_paths:
        for path in [uk_path,uk_path.replace('/uk/','/en/',1)]:
            doc=parse(path)
            assert not doc.select('.sr-resource-shortcuts'),path
            assert len(doc.select('.sr-module-tabs a[href="#clinical-resources"]'))==1,path
            assert len(doc.select('#clinical-resources'))==1,path
            resources=doc.select('#clinical-resources details.sr-resource[id]')
            assert resources and len({item['id'] for item in resources})==len(resources),path
            assert len(doc.select('#resource-principles li a'))==2,path
            for item in resources:
                if item['id']=='resource-principles':continue
                for link in item.select('li a'):
                    dest,_=target(path,link['href'])
                    assert dest in pairs,(path,item['id'],dest)
    for lang,suffix in [('uk','.uk.html'),('en','.html')]:
        path=f'navigation/{lang}/proximal-humerus.html'
        doc=parse(path)
        for fragment,slug in [('resource-assessment','clinical-evaluation'),('resource-complications','complications-and-technical-failures')]:
            block=doc.find(id=fragment)
            assert block and any(slug in a['href'] for a in block.select('li a')), (path,fragment)
            dest='pages/pediatric-trauma/proximal-humerus/further-reading/'+slug+suffix
            article=parse(dest)
            assert target(dest,article.select_one('.sr-back')['href'])==(path,fragment),(dest,fragment)
    audit=browser.new_page(viewport={'width':390,'height':844})
    # R35: keyboard skip links and descriptive language switch on actual pages.
    for path in ['ua/index.html','en/index.html','navigation/uk/proximal-humerus.html','navigation/en/topics.html']:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        audit.keyboard.press('Tab')
        assert audit.locator('.sr-skip-link').evaluate('e=>document.activeElement===e'),path
        audit.keyboard.press('Enter')
        assert audit.locator('main').evaluate('e=>document.activeElement===e'),path
        assert audit.locator('.sr-language').get_attribute('hreflang')==('en' if '/uk/' in path or path.startswith('ua/') else 'uk'),path
    # R40: persist model selection before image decode, and keep explicit theme
    # on a cold page load even when the OS prefers dark.
    pref=browser.new_page(viewport={'width':390,'height':844},color_scheme='dark')
    pref.goto(base+'ua/index.html',wait_until='load')
    pref.locator('html.sr-ui-ready').wait_for()
    pref.locator('.sr-theme button[data-theme=light]').click()
    pref.locator('.sr-model-switch button[data-model=girl]').click()
    assert pref.evaluate("Object.entries(localStorage).some(([k,v])=>k.startsWith('ao-pediatric-model:')&&v==='girl')")
    pref.goto(base+'en/index.html',wait_until='load')
    pref.locator('html.sr-ui-ready').wait_for()
    assert pref.locator('.sr-dual-atlas').get_attribute('data-selected-model')=='girl'
    assert pref.locator('html').get_attribute('data-ao-theme')=='light'
    pref.add_init_script("""window.srThemeChanges=[];new MutationObserver(()=>{const v=document.documentElement?.dataset.aoTheme;if(v)window.srThemeChanges.push(v)}).observe(document,{subtree:true,attributes:true,attributeFilter:['data-ao-theme']});""")
    pref.goto(base+'pages/pediatric-trauma/further-reading/the-physis.uk.html',wait_until='load')
    pref.locator('html.sr-ui-ready').wait_for()
    assert pref.evaluate("window.srThemeChanges.every(x=>x==='light')")
    pref.goto(base+'ua/index.html',wait_until='load')
    assert pref.locator('.sr-dual-atlas').get_attribute('data-selected-model')=='girl'
    pref.close()
    # R37: touch navigation uses the existing tab routes and ignores vertical gestures.
    touch_page=browser.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True)
    touch_page.goto(base+'navigation/uk/proximal-humerus.html',wait_until='load')
    touch_page.locator('html.sr-ui-ready').wait_for()
    def swipe(page,dx,dy):
        page.locator('main').evaluate("""(el,d)=>{const t=(x,y)=>new Touch({identifier:1,target:el,clientX:x,clientY:y});const x=d[0]<0?300:90,y=300;const a=t(x,y),b=t(x+d[0],y+d[1]);el.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,touches:[a],changedTouches:[a]}));el.dispatchEvent(new TouchEvent('touchmove',{bubbles:true,touches:[b],changedTouches:[b]}));el.dispatchEvent(new TouchEvent('touchend',{bubbles:true,touches:[],changedTouches:[b]}));}""",[dx,dy])
    active=touch_page.locator('.sr-module-tabs a[aria-current=true]').get_attribute('href')
    swipe(touch_page,0,150)
    assert touch_page.locator('.sr-module-tabs a[aria-current=true]').get_attribute('href')==active
    swipe(touch_page,-140,0)
    assert touch_page.locator('.sr-module-tabs a[aria-current=true]').get_attribute('href')!=active
    swipe(touch_page,140,0)
    assert touch_page.locator('.sr-module-tabs a[aria-current=true]').get_attribute('href')==active
    touch_page.close()
    # R38: exercise all pages with the exact reported source-metadata paragraph.
    assert technical_examples, 'No matching source pages found for screenshot regression'
    for path in technical_examples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        assert audit.locator('main [data-sr-technical=true]').count()>0,path
        assert audit.locator('main [data-sr-technical=true]:visible').count()==0,path
        assert audit.locator('header .sr-source-provenance:visible').count()==0,path
        assert audit.locator('main .ua-editorial:visible').count()==0,path
        assert audit.locator('main img').count()>0,path
        assert audit.locator('main .sr-method-card').count()>0 if parse(path).body.get('data-sr-options')=='true' else True,path
        for warning in audit.locator('main [data-clinical-warning]').all():
            assert warning.is_visible(),path
    print(f'R38: checked {len(technical_examples)} real pages with the reported source-metadata note.')
    # R39: cover every actual editorial-panel page in the corpus, not only
    # matching text from the screenshot; protect clinical warnings explicitly.
    assert editorial_examples
    for path in editorial_examples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        for mode in ['light','dark']:
            audit.locator('.sr-theme button[data-theme='+mode+']').click()
            assert audit.locator('main .ua-editorial:visible, main [data-sr-editorial-panel=true]:visible').count()==0,(path,mode)
            assert audit.locator('main h2:visible, main h3:visible').filter(has_text=re.compile(r'^(Клінічні застереження|Clinical cautions)\Z',re.I)).count()==0,(path,mode)
            for warning in audit.locator('main [data-clinical-warning]').all():
                assert warning.is_visible(),(path,mode)
    audit.locator('.sr-theme button[data-theme=light]').click()
    print(f'R39: checked every editorial-panel page ({len(editorial_examples)}) in both themes.')
    # Verify real numbered figure provenance is hidden, not deleted from the source.
    samples=sorted(original_examples,key=lambda x: ('288' not in x[1],x[0]))[:5]
    for path,label in samples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        original=audit.locator('main a').filter(has_text=numbered_original)
        assert original.count()>0,(path,label)
        assert all(not item.is_visible() for item in original.all()),(path,label)
        assert audit.locator('.sr-language').is_visible(),path
        assert audit.locator('main img').count()>0,path
    # R31: actual clinical tables keep their cells and fit the reading viewport.
    for path in table_examples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        before=parse(path).select('main table')
        assert audit.locator('main table').count()==len(before),path
        for width in [320,390,1280]:
            audit.set_viewport_size({'width':width,'height':844})
            assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,width)
            assert audit.locator('main .sr-table-scroll').evaluate_all('els=>els.every(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.left>=-1&&r.right<=innerWidth+1})'),(path,width)
    audit.set_viewport_size({'width':390,'height':844})
    # Real regression: the exact physis page contained repeated "Ілюстрація: фізис".
    path='pages/pediatric-trauma/further-reading/the-physis.uk.html'
    audit.goto(base+path,wait_until='load')
    audit.locator('html.sr-ui-ready').wait_for()
    assert audit.locator('main [data-sr-auto-alt]').count()>1,path
    assert audit.locator('main [data-sr-auto-alt]:visible,main .ua-source-alt:visible,.ao-caption-toggle:visible').count()==0,path
    assert audit.locator('main img[alt="фізис"]').count()>1,path
    assert audit.locator('main p:visible').filter(has_text='проростають кровоносні судини').count()>0,path
    assert audit.locator('main .ua-clinical-editorial:visible').count()>0,path
    assert audit.locator('.sr-language').is_visible(),path
    for width in [320,390,1280]:
        audit.set_viewport_size({'width':width,'height':844})
        assert audit.locator('main [data-sr-auto-alt]:visible').count()==0,(path,width)
        assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,width)
    audit.set_viewport_size({'width':390,'height':844})
    # R27: real image fit, wheel zoom, mouse drag, keyboard and mobile pinch.
    gallery_path='pages/pediatric-trauma/further-reading/healing-times.uk.html'
    audit.goto(base+gallery_path,wait_until='load')
    audit.locator('.sr-tappable-image').first.click()
    canvas=audit.locator('.sr-gallery-canvas')
    picture=canvas.locator('img')
    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0&&e.getBoundingClientRect().width>0',arg=picture.element_handle())
    assert canvas.evaluate('e=>getComputedStyle(e).touchAction')=='none'
    assert canvas.evaluate('e=>{const r=e.getBoundingClientRect(),p=e.querySelector("img").getBoundingClientRect();return p.width<=r.width+1&&p.height<=r.height+1}')
    box=canvas.bounding_box()
    audit.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    audit.mouse.wheel(0,-220)
    audit.wait_for_function('e=>Number(e.dataset.zoom)>1',arg=canvas.element_handle())
    audit.locator('.sr-gallery button[aria-label="Збільшити"]').click()
    old=picture.evaluate('e=>e.style.transform')
    audit.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    audit.mouse.down()
    audit.mouse.move(box['x']+box['width']/2+45,box['y']+box['height']/2+45,steps=5)
    audit.mouse.up()
    assert picture.evaluate('e=>e.style.transform')!=old
    canvas.press('0')
    assert float(canvas.get_attribute('data-zoom'))==1
    canvas.press('+')
    assert float(canvas.get_attribute('data-zoom'))>1
    audit.locator('.sr-gallery button[aria-label="Вмістити"]').click()
    assert float(canvas.get_attribute('data-zoom'))==1
    audit.keyboard.press('Escape')
    assert not audit.locator('.sr-gallery').is_visible()
    touch=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    touch.goto(base+gallery_path,wait_until='load')
    touch.locator('.sr-tappable-image').first.tap()
    tc=touch.locator('.sr-gallery-canvas')
    touch.wait_for_function('e=>e.querySelector("img").complete&&e.querySelector("img").naturalWidth>0',arg=tc.element_handle())
    bounds=tc.bounding_box()
    x=bounds['x']+bounds['width']/2;y=bounds['y']+bounds['height']/2
    session=touch.context.new_cdp_session(touch)
    def fingers(kind,spread):
        points=[] if kind=='touchEnd' else [{'x':x-spread,'y':y,'id':1},{'x':x+spread,'y':y,'id':2}]
        session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':points})
    fingers('touchStart',28)
    fingers('touchMove',70)
    fingers('touchEnd',0)
    touch.wait_for_function('e=>Number(e.dataset.zoom)>1.5',arg=tc.element_handle())
    touch.set_viewport_size({'width':320,'height':640})
    for width,height in [(320,640),(360,780),(430,932),(640,320),(768,1024)]:
        touch.set_viewport_size({'width':width,'height':height})
        touch.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
        controls=touch.locator('.sr-gallery-toolbar button:visible').evaluate_all('els=>els.map(e=>{const r=e.getBoundingClientRect();return {label:e.getAttribute("aria-label"),left:r.left,right:r.right,height:r.height,width:r.width,viewport:innerWidth}})')
        assert controls and all(c['left']>=-1 and c['right']<=c['viewport']+1 and c['height']>=44 and c['width']>=44 for c in controls),(width,height,controls)
    touch.set_viewport_size({'width':320,'height':640})
    touch.locator('.sr-gallery button[aria-label="Закрити"]').tap()
    assert not touch.locator('.sr-gallery').is_visible()
    touch.close()
    def layout(page,context):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),context
        assert page.locator('.sr-top nav a').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=16)'),context
        steps=page.locator('.sr-step-label:visible').evaluate_all('''els=>els.map(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect(),p=e.closest(".sr-step").getBoundingClientRect();return {label:e.textContent,font:parseFloat(s.fontSize),width:r.width,height:r.height,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,inside:r.left>=p.left-1&&r.right<=p.right+1&&r.top>=p.top-1&&r.bottom<=p.bottom+1}})''')
        assert all(s['font']>= (14 if page.evaluate('innerWidth<=360') else 15) and s['width']>0 and s['height']>0 and s['inside'] and s['scrollWidth']<=s['clientWidth']+2 for s in steps),(context,steps)
        if page.locator('.sr-steps').count():
            assert page.locator('.sr-steps').evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==4,context
            assert page.locator('.sr-steps .sr-step').evaluate_all('els=>new Set(els.map(e=>Math.round(e.getBoundingClientRect().top))).size==1'),context
        assert page.locator('.sr-zone-label:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=15)'),context
        assert page.locator('.sr-card-actions a:visible,.sr-module-tabs a:visible,.sr-secondary .sr-button:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=16)'),context
        assert page.locator('.sr-top').evaluate('''e=>[...e.querySelectorAll("button:not([hidden]),nav a")].filter(a=>a.getClientRects().length).every(a=>{const r=a.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=43&&a.getAttribute("aria-label")!==""})'''),context
    for lang in ['ua','en']:
        for width,height in [(320,640),(390,844),(430,932),(768,1024),(1280,900)]:
            audit.set_viewport_size({'width':width,'height':height})
            audit.goto(base+lang+'/',wait_until='load')
            audit.locator('.sr-fullscreen').wait_for()
            layout(audit,(lang,width,height))
            for mode in ['dark','light']:
                audit.locator('.sr-theme button[data-theme='+mode+']').click()
                assert audit.locator('html').get_attribute('data-ao-theme')==mode,(lang,width,mode)
            if audit.locator('.sr-dual-atlas').count():
                for model in ['girl','boy']:
                    switch=audit.locator('.sr-model-switch button[data-model='+model+']')
                    switch.click()
                    audit.wait_for_function('m=>document.querySelector(".sr-dual-atlas").dataset.selectedModel===m',arg=model)
                    assert switch.get_attribute('aria-pressed')=='true',(lang,width,model)
                    audit.wait_for_function('()=>{const e=document.querySelector(".sr-owner-art");return e.complete&&e.naturalWidth===1024}')
                    assert audit.locator('.sr-owner-art').evaluate('e=>e.src.includes("pediatric-"+e.closest(".sr-dual-atlas").dataset.selectedModel+"-r23.webp")&&e.complete&&e.naturalWidth===1024'),(lang,width,model)
                    assert audit.locator('.sr-owner-map').evaluate('''e=>{const r=e.getBoundingClientRect(),bs=[...e.querySelectorAll(".sr-owner-zone")].map(n=>n.getBoundingClientRect());return bs.every(b=>b.left>=r.left-1&&b.right<=r.right+1&&b.height>=44)&&bs.every((b,i)=>bs.slice(i+1).every(q=>b.right<=q.left||q.right<=b.left||b.bottom<=q.top||q.bottom<=b.top))}'''),(lang,width,model)
                    for mode in ['dark','light']:
                        audit.locator('.sr-theme button[data-theme='+mode+']').click()
                        assert audit.locator('.sr-dual-atlas').get_attribute('data-selected-model')==model
                audit.locator('.sr-model-switch button[data-model=girl]').click()
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="girl"')
                audit.reload(wait_until='load')
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="girl"')
                audit.locator('.sr-model-switch button[data-model=boy]').click()
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="boy"')
            if audit.locator('.sr-owner-map').count():
                assert audit.locator('.sr-owner-map').evaluate('''e=>[...e.querySelectorAll('.sr-owner-zone')].every(a=>{const p=a.getBoundingClientRect(),r=e.getBoundingClientRect(),l=a.querySelector('.sr-zone-label').getBoundingClientRect();return p.left>=r.left-1&&p.right<=r.right+1&&p.top>=r.top-1&&p.bottom<=r.bottom+1&&p.height>=43&&l.left>=p.left-1&&l.right<=p.right+1&&l.top>=p.top-1&&l.bottom<=p.bottom+1})'''),(lang,width)
                zone=audit.locator('.sr-owner-zone[data-zone=shoulder]')
                zone.focus();zone.press('Enter')
                assert audit.locator('.sr-quick-link:visible').count()==2,(lang,width)
                audit.keyboard.press('Escape')
                assert not audit.locator('.sr-quick-panel').is_visible()
                assert zone.evaluate('e=>document.activeElement===e')
    audit.set_viewport_size({'width':390,'height':844})
    for uk_path in region_paths:
        for path in [uk_path,uk_path.replace('/uk/','/en/',1)]:
            audit.goto(base+path,wait_until='load')
            audit.locator('.sr-fullscreen').wait_for()
            layout(audit,path)
            assert audit.locator('.sr-card').count()>0,path
            # R29: direct resource routes activate the correct module and survive language switching.
            assert audit.locator('.sr-resource-shortcuts').count()==0,path
            assert not audit.locator('#clinical-resources').is_visible(),path
            audit.locator('.sr-module-tabs a[href="#clinical-resources"]').click()
            assert audit.locator('#clinical-resources').is_visible(),path
            assert audit.locator('.sr-card:visible').count()==0,path
            fragments=audit.locator('#clinical-resources details.sr-resource[id]').evaluate_all('els=>els.map(e=>e.id)')
            assert 'resource-principles' in fragments,path
            for fragment in fragments:
                audit.goto(base+path+'#'+fragment,wait_until='load')
                audit.locator('html.sr-ui-ready').wait_for()
                assert audit.locator('#clinical-resources').is_visible(),(path,fragment)
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment)
                assert audit.locator('.sr-module-tabs a[href="#clinical-resources"]').get_attribute('aria-current')=='true'
                assert audit.locator('.sr-language').get_attribute('href').endswith('#'+fragment)
                audit.locator('.sr-language').click()
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment,'language')
                audit.locator('.sr-language').click()
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment,'return')
            audit.locator('.sr-module-tabs a').first.click()
            for width in [320,390,430,1280]:
                audit.set_viewport_size({'width':width,'height':844})
                assert audit.locator('.sr-module-tabs').evaluate('''e=>{const r=e.getBoundingClientRect();return [...e.querySelectorAll("a")].every(a=>{const b=a.getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1&&a.scrollWidth<=a.clientWidth+2&&a.scrollHeight<=a.clientHeight+2})}'''),(path,width)
                for mode in ['light','dark']:
                    audit.locator('.sr-theme button[data-theme='+mode+']').click()
                    for tab in audit.locator('.sr-module-tabs a').all():
                        tab.click()
                        assert tab.get_attribute('aria-current')=='true',path
                        palette=tab.evaluate(r'''e=>{const s=getComputedStyle(e);const lum=v=>{const a=v.match(/[\d.]+/g).slice(0,3).map(x=>{x=Number(x)/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]};const a=lum(s.color),b=lum(s.backgroundColor);return {contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),foreground:s.color,background:s.backgroundColor,transitions:s.transitionProperty,primary:getComputedStyle(document.documentElement).getPropertyValue('--sr-primary').trim()}}''')
                        assert palette['contrast']>=4.5,(path,width,mode,tab.inner_text(),'after click',palette)
                        assert not any(p in palette['transitions'].replace(' ','').split(',') for p in ['all','color','background','background-color']),(path,palette)
                        tab.hover()
                        palette=tab.evaluate(r'''e=>{const s=getComputedStyle(e);const lum=v=>{const a=v.match(/[\d.]+/g).slice(0,3).map(x=>{x=Number(x)/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]};const a=lum(s.color),b=lum(s.backgroundColor);return {contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),foreground:s.color,background:s.backgroundColor,transitions:s.transitionProperty,primary:getComputedStyle(document.documentElement).getPropertyValue('--sr-primary').trim()}}''')
                        assert palette['contrast']>=4.5,(path,width,mode,tab.inner_text(),'on hover',palette)
                        assert audit.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),(path,width,tab.inner_text())
            audit.set_viewport_size({'width':390,'height':844})
    # Fullscreen is exercised through a genuine user gesture, when supported.
    audit.set_viewport_size({'width':1280,'height':900})
    audit.goto(base+'ua/',wait_until='load')
    button=audit.locator('.sr-fullscreen')
    assert button.get_attribute('aria-pressed')=='false'
    if audit.evaluate('document.fullscreenEnabled'):
        button.click()
        audit.wait_for_function('Boolean(document.fullscreenElement)')
        assert button.get_attribute('aria-pressed')=='true'
        full=audit.frame_locator('iframe.sr-fullscreen-frame')
        full.locator('.sr-fullscreen').wait_for()
        assert audit.locator('.sr-fullscreen-host').evaluate('''e=>{const r=e.getBoundingClientRect(),f=e.querySelector('iframe').getBoundingClientRect();return Math.abs(r.top)<2&&Math.abs(r.left)<2&&Math.abs(r.width-innerWidth)<2&&Math.abs(r.height-innerHeight)<2&&Math.abs(f.height-r.height)<2&&Math.abs(f.width-r.width)<2}''')
        assert full.locator('html').evaluate('e=>e.classList.contains("sr-fullscreen-child")')
        assert full.locator('.sr-fullscreen').get_attribute('aria-pressed')=='true'
        full.locator('.sr-top nav a').filter(has_text='Загальні принципи').click()
        full.locator('.sr-heading h1').filter(has_text='Загальні принципи').wait_for()
        assert audit.evaluate('Boolean(document.fullscreenElement)')
        assert full.locator('.sr-fullscreen').get_attribute('aria-pressed')=='true'
        full.locator('.sr-fullscreen').click()
        audit.wait_for_function('!document.fullscreenElement')
        audit.wait_for_url('**/navigation/uk/topics.html')
        assert audit.locator('.sr-fullscreen').get_attribute('aria-pressed')=='false'
    # Mobile fallback: block native fullscreen and verify the visual viewport is filled.
    fallback=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    fallback.add_init_script("Object.defineProperty(HTMLElement.prototype,'requestFullscreen',{value:undefined,configurable:true});Object.defineProperty(HTMLElement.prototype,'webkitRequestFullscreen',{value:undefined,configurable:true});")
    fallback.goto(base+'ua/',wait_until='load')
    assert 'viewport-fit=cover' in fallback.locator('meta[name=viewport]').get_attribute('content')
    fallback.locator('.sr-fullscreen').click()
    fallback.locator('iframe.sr-fullscreen-frame').wait_for()
    for width,height in [(390,844),(844,390),(320,640)]:
        fallback.set_viewport_size({'width':width,'height':height})
        fallback.wait_for_function('''()=>{const e=document.querySelector('.sr-fullscreen-host'),v=visualViewport;if(!e||!v)return false;const r=e.getBoundingClientRect(),f=e.querySelector('iframe').getBoundingClientRect();return Math.abs(r.top-v.offsetTop)<2&&Math.abs(r.left-v.offsetLeft)<2&&Math.abs(r.width-v.width)<2&&Math.abs(r.height-v.height)<2&&Math.abs(f.height-r.height)<2&&Math.abs(f.width-r.width)<2}''')
    child=fallback.frame_locator('iframe.sr-fullscreen-frame')
    child.locator('.sr-fullscreen').click()
    fallback.locator('.sr-fullscreen-host').wait_for(state='detached')
    fallback.close()
    # Embedded reader: same-origin fixture reproduces a narrow host iframe.
    for lang in ['ua','en']:
        audit.set_content('<iframe title="Reader" allow="fullscreen" allowfullscreen width="390" height="700" src="'+base+lang+'/"></iframe>')
        frame=audit.frame_locator('iframe')
        frame.locator('.sr-fullscreen').wait_for()
        assert frame.locator('html').evaluate('e=>e.classList.contains("sr-embedded")')
        assert frame.locator('html').evaluate('e=>e.scrollWidth<=e.ownerDocument.defaultView.innerWidth+2')
        assert frame.locator('.sr-zone-label:visible,.sr-step-label:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=14)')
        if frame.locator('.sr-owner-zone').count():
            frame.locator('.sr-owner-zone[data-zone=knee]').click()
            assert frame.locator('.sr-quick-link:visible').count()==2
            assert frame.locator('.sr-quick-panel').evaluate('e=>getComputedStyle(e).position')=='absolute'
            frame.locator('.sr-quick-close').click()
    for path,lang,heading,signature in [('ua/release-v100.html','uk','більше, ніж переклад','З повагою,'),('en/about.html','en','beyond translation','Regards,')]:
        audit.set_viewport_size({'width':320,'height':640})
        audit.goto(base+path,wait_until='load')
        layout(audit,path)
        assert audit.locator('html').get_attribute('lang')==lang
        assert heading in audit.locator('.sr-heading h1').inner_text()
        assert audit.locator('.sr-about-features li').count()==5
        assert signature in audit.locator('.sr-about-signature').inner_text()
        assert audit.locator('.sr-about-links a').count()==3
        assert audit.locator('.sr-about-caution').count()==0
        assert audit.locator('style[data-sr-fallback]').count()==1
        # Force stylesheet failure to reproduce the unstyled iframe screenshot.
        audit.route('**/navigation/reader.*.css',lambda route:route.abort())
        audit.reload(wait_until='load')
        layout(audit,(path,'CSS unavailable'))
        assert audit.locator('.sr-about').evaluate('e=>getComputedStyle(e).display')=='grid'
        audit.unroute('**/navigation/reader.*.css')
    for version in ['79eb0bd1df9a','f48288c9ff56','9a27ca9aaf0d','ca58449e53c3','5ff9ba3c7f5d','7d221ecb945c','a57556b702f4','2ce5286af728','590313708837','b8db0fac7ef1','f6ec61abde3a','746fc4a74c5d']:
        for stem,ext in [('reader','css'),('theme','js'),('routes','js'),('previews','json')]:
            res=audit.request.get(base+f'navigation/{stem}.{version}.{ext}')
            assert res.ok,(version,stem,res.status)
            assert res.body()==(source/f'navigation/{stem}.{ext}').read_bytes(),(version,stem)
    print('R21: bilingual about pages survive unavailable CSS; 48 previous resource URLs verified.')
    preview_file=source/'navigation/previews.json'
    assert all(p.read_bytes()==preview_file.read_bytes() for p in (source/'navigation').glob('previews.*.json'))
    upgrades=json.loads(preview_file.read_text(encoding='utf-8'))
    from struct import unpack
    def png_size(path):
        with (source/path).open('rb') as stream:head=stream.read(24)
        assert head[:8]==b'\x89PNG\r\n\x1a\n'
        return unpack('>II',head[16:24])
    for low,high in upgrades.items():
        w,h=png_size(low);W,H=png_size(high)
        assert W>w*1.25 and abs((W/H)/(w/h)-1)<=.04,(low,high)
    print('R18: one horizontal pathway; separate UA/EN about pages; exact higher-resolution PNG mappings:',len(upgrades))

    # Regressions from real mobile screenshots: legacy nested article HTML.
    legacy=[
        'pages/pediatric-trauma/distal-humerus/approach/all-approaches',
        'pages/pediatric-trauma/distal-humerus/approach/lateral-approach',
        'pages/pediatric-trauma/distal-humerus/approach/posterior-approach-without-olecranon-osteotomy',
        'pages/pediatric-trauma/distal-humerus/approach/medial-approach',
        'pages/pediatric-trauma/further-reading/nonaccidental-injuries-in-children',
    ]
    for stem in legacy:
        for suffix in ['.uk.html','.html']:
            path=stem+suffix
            audit.set_viewport_size({'width':390,'height':844})
            audit.goto(base+path,wait_until='load')
            audit.locator('html.sr-ui-ready').wait_for()
            assert audit.locator('main.article').count()==1,path
            for mode in ['light','dark']:
                audit.locator('.sr-theme button[data-theme='+mode+']').click()
                assert audit.locator('.ao-l14-image-button:visible,.sr-figure-open:visible,.ua-source-alt:visible').count()==0,(path,mode)
                assert audit.locator('.sr-tappable-image').count()>0,path
                assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,mode)
                assert audit.locator('main.article header h2').evaluate_all('''els=>els.every(e=>getComputedStyle(e).color===getComputedStyle(document.body).color&&getComputedStyle(e.closest("header")).backgroundColor==="rgba(0, 0, 0, 0)")'''),(path,mode)
                if 'all-approaches' in path:
                    assert audit.locator('.sr-related-card').count()==4,path
                    assert audit.locator('.sr-related-cta:visible').count()==4,path
                    assert all(label.strip() not in ['Докладніше','Детальніше','Read more','Learn more','See details'] for label in audit.locator('.sr-related-card a:visible').all_inner_texts()),path
                else:
                    assert audit.locator('.sr-procedure-nav').count()==1,path
                    assert audit.locator('.sr-procedure-section').count()>=2,path
                if suffix=='.uk.html' and 'all-approaches' in path:
                    assert audit.locator('.ao-v82-controls:visible').count()==0,path
                    assert audit.locator('[class^="ua-graphic-localization-"]:visible').count()==0,path
                img=audit.locator('main img.sr-tappable-image').first
                try:
                    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0&&e.naturalHeight>0',arg=img.element_handle(),timeout=15000)
                    assert img.is_visible(),(path,mode,'first clinical image has no visible layout box')
                    img.scroll_into_view_if_needed()
                    img.click()
                    assert audit.locator('.sr-gallery').is_visible(),(path,mode)
                    large=audit.locator('.sr-gallery-canvas img')
                    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0',arg=large.element_handle(),timeout=15000)
                except Exception as exc:
                    raise AssertionError((path,mode,'clinical image/gallery regression',img.evaluate('e=>({src:e.currentSrc,loading:e.loading,width:e.naturalWidth,height:e.naturalHeight,rect:e.getBoundingClientRect().toJSON()})'))) from exc
                audit.locator('.sr-gallery button[aria-label="'+('Закрити' if suffix=='.uk.html' else 'Close')+'"]').click()
                assert not audit.locator('.sr-gallery').is_visible(),path
            if 'nonaccidental' in path and suffix=='.uk.html':
                assert audit.locator('[data-clinical-warning="source-verification"]').is_visible(),path
    print('R21: legacy article layouts, 10 bilingual screenshot regression pages, direct gallery access and clinical warnings verified.')
    # Actual paired treatment page from the reported screenshot, not a synthetic fixture.
    for suffix in ['.uk.html','.html']:
        uk=suffix=='.uk.html'
        path='supplement/93030b51e5316c01cd87'+suffix
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        assert audit.locator('.sr-method-card').count()==5,path
        assert audit.locator('.sr-method-cta:visible').count()==5,path
        assert audit.locator('.sr-method-card h3:visible').filter(has_text='Основні показання' if uk else 'Main indications').count()==0,path
        assert audit.locator('.sr-availability-note').count()==1,path
        assert audit.locator('.sr-toolbar-details').count()==1,path
        assert audit.locator('.sr-back').get_attribute('href').endswith('0da1ddf87cb3bb3f3683'+suffix),path
        for mode in ['light','dark']:
            audit.locator('.sr-theme button[data-theme='+mode+']').click()
            cta=audit.locator('.sr-method-cta').first
            assert cta.evaluate('e=>getComputedStyle(e).display==="flex"&&e.getBoundingClientRect().height>=48'),(path,mode)
        audit.locator('.sr-method-cta').first.click()
        assert audit.locator('.sr-back').evaluate('e=>new URL(e.href).pathname.endsWith("93030b51e5316c01cd87'+suffix+'")'),path
        audit.locator('.sr-back').click()
        assert audit.url.endswith(path),path
    print('R22: bilingual treatment CTAs, empty indications, reading tools and contextual return verified.')
    audit.close()
    print('R17 typography: 16px navigation and pathway labels, 15px anatomy labels, larger clinical previews and responsive bounds verified.')
    print('R13: 1926 exact language switches; 121 bilingual fracture cards; 484 treatment/definition targets; 24 region pages; 10 responsive home layouts; keyboard, themes, fullscreen and iframe checks passed.')

def run():
    source=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as temp:
        Path(temp,'ao-pediatric-reader').symlink_to(source,target_is_directory=True)
        server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}/ao-pediatric-reader/'
        try:
            with sync_playwright() as p:
                chrome=shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium')
                browser=p.chromium.launch(headless=True,**({'executable_path':chrome} if chrome else {}))
                page=browser.new_page(viewport={'width':1280,'height':900})
                page.goto(base+'ua/',wait_until='load')
                assert page.locator('.sr-region').count()==12
                assert page.locator('.sr-zone').count()==6
                assert page.locator('.sr-zone-group').count()==6
                if (source/'navigation/pediatric-navigation-alpha.webp').is_file():
                    assert page.locator('.sr-owner-art').evaluate('(img) => img.complete && img.naturalWidth===1024 && img.naturalHeight===1536')
                    assert page.locator('.sr-owner-lines g').count()==6
                    assert page.locator('.sr-owner-art').evaluate('(img) => {const c=document.createElement("canvas");c.width=1;c.height=1;const x=c.getContext("2d");x.drawImage(img,0,0,1,1,0,0,1,1);return x.getImageData(0,0,1,1).data[3]===0}')
                    assert page.locator('.sr-owner-map').evaluate('(e) => {const i=e.querySelector("img"),r=e.getBoundingClientRect(),a=i.getBoundingClientRect();const dual=e.closest(".sr-dual-atlas");return Math.abs(r.width*(dual?1024/1228:1)-a.width)<1 && Math.abs(r.height-a.height)<1 && Math.abs(r.height/r.width-(dual?1536/1228:1.5))<.02 && getComputedStyle(i).position==="absolute"}')
                    page.locator('.sr-zone[data-zone=hip]').click()
                    assert page.locator('#zone-hip').get_attribute('data-selected')=='true'
                    assert page.locator('.sr-quick-panel').is_visible()
                    assert page.locator('.sr-owner-zone[data-zone=hip]').get_attribute('aria-expanded')=='true'
                    assert page.locator('.sr-quick-panel').evaluate('(el) => getComputedStyle(el).position')=='absolute'
                    assert page.locator('.sr-quick-link').count()==2
                    page.locator('.sr-quick-close').click()
                    assert not page.locator('.sr-quick-panel').is_visible()
                else:
                    assert page.locator('.sr-skeleton a').count()==12
                if list((source/'navigation').glob('ao-pediatric-skeleton.*')):
                    assert page.locator('.sr-atlas-art').evaluate('(img) => img.complete && img.naturalWidth > 0')
                    page.locator('.sr-zone[data-zone=elbow]').click()
                    assert page.locator('#zone-elbow').evaluate('(el) => el === document.activeElement')
                assert page.locator('#zone-elbow .sr-region').count()==2
                page.locator('.sr-theme button[data-theme=dark]').click()
                assert page.locator('html').get_attribute('data-ao-theme')=='dark'
                page.reload(wait_until='load')
                assert page.locator('.sr-theme button[data-theme=dark]').get_attribute('aria-pressed')=='true'
                dark_palette=page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")
                page.emulate_media(color_scheme='dark')
                assert page.locator('.sr-theme button').count()==2
                assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")==dark_palette
                page.emulate_media(color_scheme='light')
                assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")==dark_palette
                fresh=browser.new_page(viewport={'width':390,'height':844},color_scheme='dark')
                fresh.goto(base+'ua/',wait_until='load')
                assert fresh.locator('html').get_attribute('data-ao-theme')=='light'
                assert fresh.locator('.sr-theme button[data-theme=light]').get_attribute('aria-pressed')=='true'
                fresh.close()
                page.locator('.sr-theme button[data-theme=light]').click()
                assert page.locator('html').get_attribute('data-ao-theme')=='light'
                if page.locator('.sr-owner-map').count():
                    assert not page.locator('[data-map-fallback]').is_visible()
                    assert page.locator('.sr-fullscreen').count()==1
                    assert page.locator('.sr-fullscreen svg').count()==1
                    assert page.locator('.sr-step-label:visible').count()==4
                    assert page.locator('.sr-step-label').evaluate_all('els=>els.every(e=>getComputedStyle(e).color!=="rgb(255, 255, 255)" || getComputedStyle(e.closest(".sr-step")).backgroundColor!=="rgb(255, 255, 255)")')
                    page.locator('.sr-zone[data-zone=shoulder]').click()
                    page.locator('.sr-quick-link[href*="proximal-humerus"]').click()
                else:
                    page.locator('.sr-region[href*="proximal-humerus"]').click()
                assert page.locator('.sr-card').count()==4
                assert page.locator('.sr-module-tabs a[aria-current=true]').count()==1
                page.locator('.sr-module-tabs a[href="#clinical-resources"]').click()
                assert page.locator('#clinical-resources').is_visible()
                page.emulate_media(color_scheme='dark')
                assert page.locator('#clinical-resources h2').evaluate('(el) => getComputedStyle(el).color')=='rgb(23, 52, 66)'
                page.emulate_media(color_scheme='light')
                assert page.locator('.sr-card:visible').count()==0
                page.locator('.sr-module-tabs a').first.click()
                assert page.locator('.sr-card:visible').count()>0
                assert page.locator('html').get_attribute('data-ao-theme')=='light'
                img=page.locator('.sr-card:visible img').first
                img.scroll_into_view_if_needed()
                page.wait_for_function('(img) => img.complete && img.naturalWidth > 0',arg=img.element_handle())
                fracture_id=page.locator('.sr-card:visible').first.get_attribute('id')
                page.locator('.sr-card:visible .sr-card-actions a').first.click()
                assert page.locator('.sr-step.sr-active').count()==1
                assert page.locator('.sr-step.sr-active .sr-step-label').inner_text().strip()
                assert page.locator('.sr-step.sr-active .sr-step-label').evaluate('e=>getComputedStyle(e).color===getComputedStyle(document.body).color')
                assert page.locator('.sr-article-tabs a[aria-current=page]').count()==1
                assert page.locator('.sr-steps a').filter(has_text='Діагноз').get_attribute('href').endswith('#'+fracture_id)
                page.locator('.sr-steps a').filter(has_text='Діагноз').click()
                assert page.locator('#'+fracture_id).is_visible()
                assert page.locator('#'+fracture_id).get_attribute('data-return-target')=='true'
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#'+fracture_id).is_visible()
                page.locator('.sr-language').click()
                page.locator('#'+fracture_id+' .sr-card-actions a').first.click()
                page.locator('.sr-article-nav .sr-local-nav a').last.click()
                assert page.locator('#ao-treatment-options').count()==1
                assert page.locator('.sr-step.sr-active b').inner_text()=='3'
                stage3=page.locator('.sr-step.sr-active .sr-step-label')
                assert stage3.inner_text()=='Вибір лікування'
                assert stage3.evaluate('e=>{const s=getComputedStyle(e),p=e.closest(".sr-step").getBoundingClientRect(),r=e.getBoundingClientRect();return s.color===getComputedStyle(document.body).color&&r.width>0&&r.height>0&&r.left>=p.left-1&&r.right<=p.right+1&&r.bottom<=p.bottom+1}')
                assert page.locator('body').get_attribute('data-sr-options')=='true'
                assert page.locator('.sr-method-card').count()>0
                # Real treatment thumbnails must occupy the reading column rather than
                # remain at their tiny intrinsic size, without stretching anatomy.
                preview=page.locator('.sr-method-card img').first
                preview.scroll_into_view_if_needed()
                page.wait_for_function('e=>e.complete&&e.naturalWidth>0',arg=preview.element_handle())
                for viewport_width in [320,390,430,1280]:
                    page.set_viewport_size({'width':viewport_width,'height':900})
                    bounds=preview.evaluate('''e=>{const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect(),s=getComputedStyle(e);return {width:r.width,height:r.height,available:p.width,fit:s.objectFit,ratio:e.naturalWidth/e.naturalHeight}}''')
                    assert bounds['width']>=min(220,bounds['available']-2) and bounds['height']>0 and bounds['fit']=='contain',(viewport_width,bounds)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),viewport_width
                page.set_viewport_size({'width':1280,'height':900})
                assert page.locator('main .ua-caption:visible').filter(has_text='Некоректний вихідний альтернативний опис').count()==0
                assert page.locator('main img[data-sr-corrected-alt]').count()>0
                assert page.locator('main img[data-sr-corrected-alt]').first.get_attribute('alt').startswith('Дві схеми')
                assert page.locator('.sr-method-meta').count()>0
                assert page.locator('.sr-availability-note').count()<=1
                if page.locator('.sr-availability-note').count():
                    assert not page.locator('.sr-availability-note').get_attribute('open')
                    page.locator('.sr-availability-note summary').click()
                    assert page.locator('.sr-availability-note p').is_visible()
                page.locator('main a[href$=".uk.html"]').first.click()
                assert page.locator('.sr-article-nav').count()==1
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert not page.locator('header nav a').filter(has_text='Вибір лікування').count()
                page.goto(base+'supplement/c49fa88b5cf345205cea.uk.html',wait_until='load')
                assert page.locator('.sr-procedure-nav').count()==1
                assert page.locator('.sr-procedure-section').count()>2
                assert page.locator('.sr-step.sr-active').inner_text().endswith('Методика')
                legend=page.locator('.sr-figure-legend').filter(has_text='Неврологічне обстеження: рухова функція').first
                assert legend.count()==1
                legend.locator('xpath=preceding-sibling::img').first.scroll_into_view_if_needed()
                page.wait_for_function('e=>e.dataset.srDuplicateLabels==="true"',arg=legend.element_handle(),timeout=15000)
                assert not legend.is_visible()
                assert page.locator('.sr-figure-open:visible,.ao-l14-image-button:visible').count()==0
                assert page.locator('.ua-clinical-editorial:visible').filter(has_text='компартмент-синдрому').count()>0
                page.locator('#sr-procedure-select').select_option(index=1)
                section_id=page.locator('#sr-procedure-select').input_value()
                assert page.url.endswith('#'+section_id)
                assert page.locator('.sr-procedure-count').inner_text().startswith('2 /')
                page.locator('.sr-tappable-image').first.press('Enter')
                assert page.locator('.sr-gallery').is_visible()
                assert page.locator('.sr-gallery-count').inner_text().startswith('1 /')
                page.locator('.sr-gallery button[aria-label="Збільшити"]').click()
                assert page.locator('.sr-gallery-canvas').evaluate('(e)=>e.classList.contains("sr-gallery-zoom")')
                page.locator('.sr-gallery button[aria-label="Наступна ілюстрація"]').click()
                assert page.locator('.sr-gallery-count').inner_text().startswith('2 /')
                page.locator('.sr-gallery button[aria-label="Закрити"]').click()
                assert not page.locator('.sr-gallery').is_visible()
                # Localized graphics can be compared with original pixels in the same viewer.
                localized=page.locator('img[data-ao-localized-svg]').first
                if localized.count():
                    localized.click()
                    assert page.locator('.sr-gallery-language').is_visible()
                    page.locator('.sr-gallery-language').click()
                    assert page.locator('.sr-gallery-canvas img').get_attribute('src').endswith('.png')
                    page.locator('.sr-gallery-language').click()
                    assert page.locator('.sr-gallery-canvas img').get_attribute('src').endswith('.svg')
                    page.locator('.sr-gallery button[aria-label="Закрити"]').click()
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('.sr-procedure-nav').count()==1
                assert page.locator('.sr-procedure-section').count()>2
                page.locator('.sr-tappable-image').first.click()
                assert page.locator('.sr-gallery').is_visible()
                page.locator('.sr-gallery button[aria-label="Close"]').click()
                assert not page.locator('.sr-gallery').is_visible()
                page.goto(base+'ua/',wait_until='load')
                page.locator('#sr-q').fill('Salter')
                page.locator('.sr-search button').click()
                page.locator('.search-result').first.wait_for(timeout=30000)
                assert page.locator('.search-result h2 a[lang=en]').count()==0
                assert page.locator('.search-result nav').count()==0
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#query').input_value()=='Salter'
                assert page.locator('h1').inner_text()=='Full-text search'
                page.locator('.search-result').first.wait_for(timeout=30000)
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='uk'
                assert page.locator('#query').input_value()=='Salter'
                page.goto(base+'en/',wait_until='load')
                page.locator('#sr-q').fill('Salter')
                page.locator('.sr-search button').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#language').input_value()=='en'
                page.locator('.search-result').first.wait_for(timeout=30000)
                mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
                mobile.goto(base+'ua/',wait_until='load')
                assert mobile.locator('.sr-region').count()==12
                assert mobile.locator('.sr-zone-group').count()==6
                if (source/'navigation/pediatric-navigation-alpha.webp').is_file():
                    assert mobile.locator('.sr-owner-art').evaluate('(img) => img.naturalWidth===1024')
                    mobile.locator('.sr-zone[data-zone=knee]').click()
                    assert mobile.locator('#zone-knee').get_attribute('data-selected')=='true'
                    assert mobile.locator('.sr-quick-panel').is_visible()
                    assert mobile.locator('.sr-quick-panel').evaluate('(el) => getComputedStyle(el).position')=='fixed'
                    assert not mobile.locator('[data-map-fallback]').is_visible()
                    assert mobile.locator('.sr-quick-link').count()==2
                    assert mobile.locator('.sr-owner-map').evaluate('(e) => {const r=e.getBoundingClientRect();return r.width<=innerWidth && r.height<=innerHeight*.7 && [...e.querySelectorAll(".sr-zone")].every(a=>{const p=a.getBoundingClientRect();return p.left>=r.left && p.right<=r.right && p.top>=r.top && p.bottom<=r.bottom;})}')
                    mobile.locator('.sr-quick-close').click()
                    # Simulate an embedded browser with missing/stale external CSS.
                    mobile.route('**/navigation/reader.*.css',lambda route:route.abort())
                    mobile.goto(base+'ua/',wait_until='load')
                    assert mobile.locator('.sr-owner-art').evaluate('(img) => {const a=img.getBoundingClientRect(),r=img.parentElement.getBoundingClientRect();const dual=img.closest(".sr-dual-atlas");return a.width<=innerWidth && Math.abs(a.width-r.width*(dual?1024/1228:1))<1 && Math.abs(a.height-r.height)<1}')
                    assert mobile.locator('.sr-owner-zone').first.evaluate('(a) => getComputedStyle(a).position==="absolute"')
                    mobile.unroute('**/navigation/reader.*.css')
                if mobile.locator('.sr-owner-map').count():
                    for width,height in [(320,640),(390,844),(430,932)]:
                        mobile.set_viewport_size({'width':width,'height':height})
                        mobile.goto(base+'ua/',wait_until='load')
                        assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                        assert mobile.locator('.sr-top').evaluate('''e=>[...e.querySelectorAll("button,nav a")].every(a=>{const r=a.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=44})'''),width
                        assert mobile.locator('.sr-owner-map').evaluate('''e=>{const r=e.getBoundingClientRect(),a=[...e.querySelectorAll(".sr-owner-zone")].map(x=>x.getBoundingClientRect());const labels=[...e.querySelectorAll('.sr-zone-label')];return labels.every(l=>{const p=l.getBoundingClientRect(),b=l.closest('a').getBoundingClientRect();return p.left>=b.left-1&&p.right<=b.right+1&&p.top>=b.top&&p.bottom<=b.bottom})&&a.every(p=>p.left>=r.left-1&&p.right<=r.right+1&&p.top>=r.top&&p.bottom<=r.bottom&&p.height>=44)&&a.every((p,i)=>a.slice(i+1).every(q=>p.right<=q.left||q.right<=p.left||p.bottom<=q.top||q.bottom<=p.top))}'''),width
                        for zone in ['shoulder','elbow','wrist','hip','knee','ankle']:
                            mobile.locator('.sr-owner-zone[data-zone='+zone+']').click()
                            assert mobile.locator('.sr-quick-link:visible').count()==2
                            mobile.locator('.sr-quick-close').click()
                    mobile.set_viewport_size({'width':390,'height':844})
                mobile.locator('.sr-theme button[data-theme=dark]').click()
                assert mobile.locator('html').get_attribute('data-ao-theme')=='dark'
                assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                if mobile.locator('.sr-owner-map').count():
                    mobile.locator('.sr-zone[data-zone=ankle]').click()
                    mobile.locator('.sr-quick-link[href*="distal-tibia-fibula"]').click()
                else:
                    mobile.locator('.sr-region[href*="distal-tibia-fibula"]').click()
                assert mobile.locator('.sr-card').count()>0
                assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                mobile.emulate_media(color_scheme='dark')
                mobile.locator('.sr-theme button[data-theme=light]').click()
                mobile.route('**/navigation/theme.*.js',lambda route:route.abort())
                mobile.goto(base+'ua/',wait_until='load')
                assert mobile.locator('html').get_attribute('data-ao-theme')=='light'
                assert mobile.evaluate('getComputedStyle(document.documentElement).colorScheme')=='light'
                mobile.unroute('**/navigation/theme.*.js')
                # Explicit theme must persist independently of the operating system.
                page.goto(base+'supplement/c49fa88b5cf345205cea.uk.html',wait_until='load')
                page.emulate_media(color_scheme='dark')
                page.locator('.sr-theme button[data-theme=dark]').click()
                palette=page.locator('main.article').evaluate('(e)=>[getComputedStyle(e).color,getComputedStyle(document.body).backgroundColor]')
                page.emulate_media(color_scheme='light')
                assert page.locator('main.article').evaluate('(e)=>[getComputedStyle(e).color,getComputedStyle(document.body).backgroundColor]')==palette
                page.locator('.sr-theme button[data-theme=light]').click()
                assert page.locator('main.article').evaluate('(e)=>getComputedStyle(e).color')!=palette[0]
                audit_r13(source,base,browser)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    print('Desktop/mobile navigation, fracture cards, treatment, UA/EN, and search smoke tests passed.')
if __name__=='__main__':run()
,re.I)).count()==0,(path,mode)
            for warning in audit.locator('main [data-clinical-warning]').all():
                assert warning.is_visible(),(path,mode)
    audit.locator('.sr-theme button[data-theme=light]').click()
    print(f'R39: checked every editorial-panel page ({len(editorial_examples)}) in both themes.')
    # Verify real numbered figure provenance is hidden, not deleted from the source.
    samples=sorted(original_examples,key=lambda x: ('288' not in x[1],x[0]))[:5]
    for path,label in samples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        original=audit.locator('main a').filter(has_text=numbered_original)
        assert original.count()>0,(path,label)
        assert all(not item.is_visible() for item in original.all()),(path,label)
        assert audit.locator('.sr-language').is_visible(),path
        assert audit.locator('main img').count()>0,path
    # R31: actual clinical tables keep their cells and fit the reading viewport.
    for path in table_examples:
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        before=parse(path).select('main table')
        assert audit.locator('main table').count()==len(before),path
        for width in [320,390,1280]:
            audit.set_viewport_size({'width':width,'height':844})
            assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,width)
            assert audit.locator('main .sr-table-scroll').evaluate_all('els=>els.every(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.left>=-1&&r.right<=innerWidth+1})'),(path,width)
    audit.set_viewport_size({'width':390,'height':844})
    # Real regression: the exact physis page contained repeated "Ілюстрація: фізис".
    path='pages/pediatric-trauma/further-reading/the-physis.uk.html'
    audit.goto(base+path,wait_until='load')
    audit.locator('html.sr-ui-ready').wait_for()
    assert audit.locator('main [data-sr-auto-alt]').count()>1,path
    assert audit.locator('main [data-sr-auto-alt]:visible,main .ua-source-alt:visible,.ao-caption-toggle:visible').count()==0,path
    assert audit.locator('main img[alt="фізис"]').count()>1,path
    assert audit.locator('main p:visible').filter(has_text='проростають кровоносні судини').count()>0,path
    assert audit.locator('main .ua-clinical-editorial:visible').count()>0,path
    assert audit.locator('.sr-language').is_visible(),path
    for width in [320,390,1280]:
        audit.set_viewport_size({'width':width,'height':844})
        assert audit.locator('main [data-sr-auto-alt]:visible').count()==0,(path,width)
        assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,width)
    audit.set_viewport_size({'width':390,'height':844})
    # R27: real image fit, wheel zoom, mouse drag, keyboard and mobile pinch.
    gallery_path='pages/pediatric-trauma/further-reading/healing-times.uk.html'
    audit.goto(base+gallery_path,wait_until='load')
    audit.locator('.sr-tappable-image').first.click()
    canvas=audit.locator('.sr-gallery-canvas')
    picture=canvas.locator('img')
    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0&&e.getBoundingClientRect().width>0',arg=picture.element_handle())
    assert canvas.evaluate('e=>getComputedStyle(e).touchAction')=='none'
    assert canvas.evaluate('e=>{const r=e.getBoundingClientRect(),p=e.querySelector("img").getBoundingClientRect();return p.width<=r.width+1&&p.height<=r.height+1}')
    box=canvas.bounding_box()
    audit.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    audit.mouse.wheel(0,-220)
    audit.wait_for_function('e=>Number(e.dataset.zoom)>1',arg=canvas.element_handle())
    audit.locator('.sr-gallery button[aria-label="Збільшити"]').click()
    old=picture.evaluate('e=>e.style.transform')
    audit.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    audit.mouse.down()
    audit.mouse.move(box['x']+box['width']/2+45,box['y']+box['height']/2+45,steps=5)
    audit.mouse.up()
    assert picture.evaluate('e=>e.style.transform')!=old
    canvas.press('0')
    assert float(canvas.get_attribute('data-zoom'))==1
    canvas.press('+')
    assert float(canvas.get_attribute('data-zoom'))>1
    audit.locator('.sr-gallery button[aria-label="Вмістити"]').click()
    assert float(canvas.get_attribute('data-zoom'))==1
    audit.keyboard.press('Escape')
    assert not audit.locator('.sr-gallery').is_visible()
    touch=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    touch.goto(base+gallery_path,wait_until='load')
    touch.locator('.sr-tappable-image').first.tap()
    tc=touch.locator('.sr-gallery-canvas')
    touch.wait_for_function('e=>e.querySelector("img").complete&&e.querySelector("img").naturalWidth>0',arg=tc.element_handle())
    bounds=tc.bounding_box()
    x=bounds['x']+bounds['width']/2;y=bounds['y']+bounds['height']/2
    session=touch.context.new_cdp_session(touch)
    def fingers(kind,spread):
        points=[] if kind=='touchEnd' else [{'x':x-spread,'y':y,'id':1},{'x':x+spread,'y':y,'id':2}]
        session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':points})
    fingers('touchStart',28)
    fingers('touchMove',70)
    fingers('touchEnd',0)
    touch.wait_for_function('e=>Number(e.dataset.zoom)>1.5',arg=tc.element_handle())
    touch.set_viewport_size({'width':320,'height':640})
    for width,height in [(320,640),(360,780),(430,932),(640,320),(768,1024)]:
        touch.set_viewport_size({'width':width,'height':height})
        touch.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
        controls=touch.locator('.sr-gallery-toolbar button:visible').evaluate_all('els=>els.map(e=>{const r=e.getBoundingClientRect();return {label:e.getAttribute("aria-label"),left:r.left,right:r.right,height:r.height,width:r.width,viewport:innerWidth}})')
        assert controls and all(c['left']>=-1 and c['right']<=c['viewport']+1 and c['height']>=44 and c['width']>=44 for c in controls),(width,height,controls)
    touch.set_viewport_size({'width':320,'height':640})
    touch.locator('.sr-gallery button[aria-label="Закрити"]').tap()
    assert not touch.locator('.sr-gallery').is_visible()
    touch.close()
    def layout(page,context):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),context
        assert page.locator('.sr-top nav a').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=16)'),context
        steps=page.locator('.sr-step-label:visible').evaluate_all('''els=>els.map(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect(),p=e.closest(".sr-step").getBoundingClientRect();return {label:e.textContent,font:parseFloat(s.fontSize),width:r.width,height:r.height,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,inside:r.left>=p.left-1&&r.right<=p.right+1&&r.top>=p.top-1&&r.bottom<=p.bottom+1}})''')
        assert all(s['font']>= (14 if page.evaluate('innerWidth<=360') else 15) and s['width']>0 and s['height']>0 and s['inside'] and s['scrollWidth']<=s['clientWidth']+2 for s in steps),(context,steps)
        if page.locator('.sr-steps').count():
            assert page.locator('.sr-steps').evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==4,context
            assert page.locator('.sr-steps .sr-step').evaluate_all('els=>new Set(els.map(e=>Math.round(e.getBoundingClientRect().top))).size==1'),context
        assert page.locator('.sr-zone-label:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=15)'),context
        assert page.locator('.sr-card-actions a:visible,.sr-module-tabs a:visible,.sr-secondary .sr-button:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=16)'),context
        assert page.locator('.sr-top').evaluate('''e=>[...e.querySelectorAll("button:not([hidden]),nav a")].filter(a=>a.getClientRects().length).every(a=>{const r=a.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=43&&a.getAttribute("aria-label")!==""})'''),context
    for lang in ['ua','en']:
        for width,height in [(320,640),(390,844),(430,932),(768,1024),(1280,900)]:
            audit.set_viewport_size({'width':width,'height':height})
            audit.goto(base+lang+'/',wait_until='load')
            audit.locator('.sr-fullscreen').wait_for()
            layout(audit,(lang,width,height))
            for mode in ['dark','light']:
                audit.locator('.sr-theme button[data-theme='+mode+']').click()
                assert audit.locator('html').get_attribute('data-ao-theme')==mode,(lang,width,mode)
            if audit.locator('.sr-dual-atlas').count():
                for model in ['girl','boy']:
                    switch=audit.locator('.sr-model-switch button[data-model='+model+']')
                    switch.click()
                    audit.wait_for_function('m=>document.querySelector(".sr-dual-atlas").dataset.selectedModel===m',arg=model)
                    assert switch.get_attribute('aria-pressed')=='true',(lang,width,model)
                    audit.wait_for_function('()=>{const e=document.querySelector(".sr-owner-art");return e.complete&&e.naturalWidth===1024}')
                    assert audit.locator('.sr-owner-art').evaluate('e=>e.src.includes("pediatric-"+e.closest(".sr-dual-atlas").dataset.selectedModel+"-r23.webp")&&e.complete&&e.naturalWidth===1024'),(lang,width,model)
                    assert audit.locator('.sr-owner-map').evaluate('''e=>{const r=e.getBoundingClientRect(),bs=[...e.querySelectorAll(".sr-owner-zone")].map(n=>n.getBoundingClientRect());return bs.every(b=>b.left>=r.left-1&&b.right<=r.right+1&&b.height>=44)&&bs.every((b,i)=>bs.slice(i+1).every(q=>b.right<=q.left||q.right<=b.left||b.bottom<=q.top||q.bottom<=b.top))}'''),(lang,width,model)
                    for mode in ['dark','light']:
                        audit.locator('.sr-theme button[data-theme='+mode+']').click()
                        assert audit.locator('.sr-dual-atlas').get_attribute('data-selected-model')==model
                audit.locator('.sr-model-switch button[data-model=girl]').click()
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="girl"')
                audit.reload(wait_until='load')
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="girl"')
                audit.locator('.sr-model-switch button[data-model=boy]').click()
                audit.wait_for_function('()=>document.querySelector(".sr-dual-atlas").dataset.selectedModel==="boy"')
            if audit.locator('.sr-owner-map').count():
                assert audit.locator('.sr-owner-map').evaluate('''e=>[...e.querySelectorAll('.sr-owner-zone')].every(a=>{const p=a.getBoundingClientRect(),r=e.getBoundingClientRect(),l=a.querySelector('.sr-zone-label').getBoundingClientRect();return p.left>=r.left-1&&p.right<=r.right+1&&p.top>=r.top-1&&p.bottom<=r.bottom+1&&p.height>=43&&l.left>=p.left-1&&l.right<=p.right+1&&l.top>=p.top-1&&l.bottom<=p.bottom+1})'''),(lang,width)
                zone=audit.locator('.sr-owner-zone[data-zone=shoulder]')
                zone.focus();zone.press('Enter')
                assert audit.locator('.sr-quick-link:visible').count()==2,(lang,width)
                audit.keyboard.press('Escape')
                assert not audit.locator('.sr-quick-panel').is_visible()
                assert zone.evaluate('e=>document.activeElement===e')
    audit.set_viewport_size({'width':390,'height':844})
    for uk_path in region_paths:
        for path in [uk_path,uk_path.replace('/uk/','/en/',1)]:
            audit.goto(base+path,wait_until='load')
            audit.locator('.sr-fullscreen').wait_for()
            layout(audit,path)
            assert audit.locator('.sr-card').count()>0,path
            # R29: direct resource routes activate the correct module and survive language switching.
            assert audit.locator('.sr-resource-shortcuts').count()==0,path
            assert not audit.locator('#clinical-resources').is_visible(),path
            audit.locator('.sr-module-tabs a[href="#clinical-resources"]').click()
            assert audit.locator('#clinical-resources').is_visible(),path
            assert audit.locator('.sr-card:visible').count()==0,path
            fragments=audit.locator('#clinical-resources details.sr-resource[id]').evaluate_all('els=>els.map(e=>e.id)')
            assert 'resource-principles' in fragments,path
            for fragment in fragments:
                audit.goto(base+path+'#'+fragment,wait_until='load')
                audit.locator('html.sr-ui-ready').wait_for()
                assert audit.locator('#clinical-resources').is_visible(),(path,fragment)
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment)
                assert audit.locator('.sr-module-tabs a[href="#clinical-resources"]').get_attribute('aria-current')=='true'
                assert audit.locator('.sr-language').get_attribute('href').endswith('#'+fragment)
                audit.locator('.sr-language').click()
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment,'language')
                audit.locator('.sr-language').click()
                assert audit.locator('#'+fragment).evaluate('e=>e.open'),(path,fragment,'return')
            audit.locator('.sr-module-tabs a').first.click()
            for width in [320,390,430,1280]:
                audit.set_viewport_size({'width':width,'height':844})
                assert audit.locator('.sr-module-tabs').evaluate('''e=>{const r=e.getBoundingClientRect();return [...e.querySelectorAll("a")].every(a=>{const b=a.getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1&&a.scrollWidth<=a.clientWidth+2&&a.scrollHeight<=a.clientHeight+2})}'''),(path,width)
                for mode in ['light','dark']:
                    audit.locator('.sr-theme button[data-theme='+mode+']').click()
                    for tab in audit.locator('.sr-module-tabs a').all():
                        tab.click()
                        assert tab.get_attribute('aria-current')=='true',path
                        palette=tab.evaluate(r'''e=>{const s=getComputedStyle(e);const lum=v=>{const a=v.match(/[\d.]+/g).slice(0,3).map(x=>{x=Number(x)/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]};const a=lum(s.color),b=lum(s.backgroundColor);return {contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),foreground:s.color,background:s.backgroundColor,transitions:s.transitionProperty,primary:getComputedStyle(document.documentElement).getPropertyValue('--sr-primary').trim()}}''')
                        assert palette['contrast']>=4.5,(path,width,mode,tab.inner_text(),'after click',palette)
                        assert not any(p in palette['transitions'].replace(' ','').split(',') for p in ['all','color','background','background-color']),(path,palette)
                        tab.hover()
                        palette=tab.evaluate(r'''e=>{const s=getComputedStyle(e);const lum=v=>{const a=v.match(/[\d.]+/g).slice(0,3).map(x=>{x=Number(x)/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]};const a=lum(s.color),b=lum(s.backgroundColor);return {contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05),foreground:s.color,background:s.backgroundColor,transitions:s.transitionProperty,primary:getComputedStyle(document.documentElement).getPropertyValue('--sr-primary').trim()}}''')
                        assert palette['contrast']>=4.5,(path,width,mode,tab.inner_text(),'on hover',palette)
                        assert audit.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),(path,width,tab.inner_text())
            audit.set_viewport_size({'width':390,'height':844})
    # Fullscreen is exercised through a genuine user gesture, when supported.
    audit.set_viewport_size({'width':1280,'height':900})
    audit.goto(base+'ua/',wait_until='load')
    button=audit.locator('.sr-fullscreen')
    assert button.get_attribute('aria-pressed')=='false'
    if audit.evaluate('document.fullscreenEnabled'):
        button.click()
        audit.wait_for_function('Boolean(document.fullscreenElement)')
        assert button.get_attribute('aria-pressed')=='true'
        full=audit.frame_locator('iframe.sr-fullscreen-frame')
        full.locator('.sr-fullscreen').wait_for()
        assert audit.locator('.sr-fullscreen-host').evaluate('''e=>{const r=e.getBoundingClientRect(),f=e.querySelector('iframe').getBoundingClientRect();return Math.abs(r.top)<2&&Math.abs(r.left)<2&&Math.abs(r.width-innerWidth)<2&&Math.abs(r.height-innerHeight)<2&&Math.abs(f.height-r.height)<2&&Math.abs(f.width-r.width)<2}''')
        assert full.locator('html').evaluate('e=>e.classList.contains("sr-fullscreen-child")')
        assert full.locator('.sr-fullscreen').get_attribute('aria-pressed')=='true'
        full.locator('.sr-top nav a').filter(has_text='Загальні принципи').click()
        full.locator('.sr-heading h1').filter(has_text='Загальні принципи').wait_for()
        assert audit.evaluate('Boolean(document.fullscreenElement)')
        assert full.locator('.sr-fullscreen').get_attribute('aria-pressed')=='true'
        full.locator('.sr-fullscreen').click()
        audit.wait_for_function('!document.fullscreenElement')
        audit.wait_for_url('**/navigation/uk/topics.html')
        assert audit.locator('.sr-fullscreen').get_attribute('aria-pressed')=='false'
    # Mobile fallback: block native fullscreen and verify the visual viewport is filled.
    fallback=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    fallback.add_init_script("Object.defineProperty(HTMLElement.prototype,'requestFullscreen',{value:undefined,configurable:true});Object.defineProperty(HTMLElement.prototype,'webkitRequestFullscreen',{value:undefined,configurable:true});")
    fallback.goto(base+'ua/',wait_until='load')
    assert 'viewport-fit=cover' in fallback.locator('meta[name=viewport]').get_attribute('content')
    fallback.locator('.sr-fullscreen').click()
    fallback.locator('iframe.sr-fullscreen-frame').wait_for()
    for width,height in [(390,844),(844,390),(320,640)]:
        fallback.set_viewport_size({'width':width,'height':height})
        fallback.wait_for_function('''()=>{const e=document.querySelector('.sr-fullscreen-host'),v=visualViewport;if(!e||!v)return false;const r=e.getBoundingClientRect(),f=e.querySelector('iframe').getBoundingClientRect();return Math.abs(r.top-v.offsetTop)<2&&Math.abs(r.left-v.offsetLeft)<2&&Math.abs(r.width-v.width)<2&&Math.abs(r.height-v.height)<2&&Math.abs(f.height-r.height)<2&&Math.abs(f.width-r.width)<2}''')
    child=fallback.frame_locator('iframe.sr-fullscreen-frame')
    child.locator('.sr-fullscreen').click()
    fallback.locator('.sr-fullscreen-host').wait_for(state='detached')
    fallback.close()
    # Embedded reader: same-origin fixture reproduces a narrow host iframe.
    for lang in ['ua','en']:
        audit.set_content('<iframe title="Reader" allow="fullscreen" allowfullscreen width="390" height="700" src="'+base+lang+'/"></iframe>')
        frame=audit.frame_locator('iframe')
        frame.locator('.sr-fullscreen').wait_for()
        assert frame.locator('html').evaluate('e=>e.classList.contains("sr-embedded")')
        assert frame.locator('html').evaluate('e=>e.scrollWidth<=e.ownerDocument.defaultView.innerWidth+2')
        assert frame.locator('.sr-zone-label:visible,.sr-step-label:visible').evaluate_all('els=>els.every(e=>parseFloat(getComputedStyle(e).fontSize)>=14)')
        if frame.locator('.sr-owner-zone').count():
            frame.locator('.sr-owner-zone[data-zone=knee]').click()
            assert frame.locator('.sr-quick-link:visible').count()==2
            assert frame.locator('.sr-quick-panel').evaluate('e=>getComputedStyle(e).position')=='absolute'
            frame.locator('.sr-quick-close').click()
    for path,lang,heading,signature in [('ua/release-v100.html','uk','більше, ніж переклад','З повагою,'),('en/about.html','en','beyond translation','Regards,')]:
        audit.set_viewport_size({'width':320,'height':640})
        audit.goto(base+path,wait_until='load')
        layout(audit,path)
        assert audit.locator('html').get_attribute('lang')==lang
        assert heading in audit.locator('.sr-heading h1').inner_text()
        assert audit.locator('.sr-about-features li').count()==5
        assert signature in audit.locator('.sr-about-signature').inner_text()
        assert audit.locator('.sr-about-links a').count()==3
        assert audit.locator('.sr-about-caution').count()==0
        assert audit.locator('style[data-sr-fallback]').count()==1
        # Force stylesheet failure to reproduce the unstyled iframe screenshot.
        audit.route('**/navigation/reader.*.css',lambda route:route.abort())
        audit.reload(wait_until='load')
        layout(audit,(path,'CSS unavailable'))
        assert audit.locator('.sr-about').evaluate('e=>getComputedStyle(e).display')=='grid'
        audit.unroute('**/navigation/reader.*.css')
    for version in ['79eb0bd1df9a','f48288c9ff56','9a27ca9aaf0d','ca58449e53c3','5ff9ba3c7f5d','7d221ecb945c','a57556b702f4','2ce5286af728','590313708837','b8db0fac7ef1','f6ec61abde3a','746fc4a74c5d']:
        for stem,ext in [('reader','css'),('theme','js'),('routes','js'),('previews','json')]:
            res=audit.request.get(base+f'navigation/{stem}.{version}.{ext}')
            assert res.ok,(version,stem,res.status)
            assert res.body()==(source/f'navigation/{stem}.{ext}').read_bytes(),(version,stem)
    print('R21: bilingual about pages survive unavailable CSS; 48 previous resource URLs verified.')
    preview_file=source/'navigation/previews.json'
    assert all(p.read_bytes()==preview_file.read_bytes() for p in (source/'navigation').glob('previews.*.json'))
    upgrades=json.loads(preview_file.read_text(encoding='utf-8'))
    from struct import unpack
    def png_size(path):
        with (source/path).open('rb') as stream:head=stream.read(24)
        assert head[:8]==b'\x89PNG\r\n\x1a\n'
        return unpack('>II',head[16:24])
    for low,high in upgrades.items():
        w,h=png_size(low);W,H=png_size(high)
        assert W>w*1.25 and abs((W/H)/(w/h)-1)<=.04,(low,high)
    print('R18: one horizontal pathway; separate UA/EN about pages; exact higher-resolution PNG mappings:',len(upgrades))

    # Regressions from real mobile screenshots: legacy nested article HTML.
    legacy=[
        'pages/pediatric-trauma/distal-humerus/approach/all-approaches',
        'pages/pediatric-trauma/distal-humerus/approach/lateral-approach',
        'pages/pediatric-trauma/distal-humerus/approach/posterior-approach-without-olecranon-osteotomy',
        'pages/pediatric-trauma/distal-humerus/approach/medial-approach',
        'pages/pediatric-trauma/further-reading/nonaccidental-injuries-in-children',
    ]
    for stem in legacy:
        for suffix in ['.uk.html','.html']:
            path=stem+suffix
            audit.set_viewport_size({'width':390,'height':844})
            audit.goto(base+path,wait_until='load')
            audit.locator('html.sr-ui-ready').wait_for()
            assert audit.locator('main.article').count()==1,path
            for mode in ['light','dark']:
                audit.locator('.sr-theme button[data-theme='+mode+']').click()
                assert audit.locator('.ao-l14-image-button:visible,.sr-figure-open:visible,.ua-source-alt:visible').count()==0,(path,mode)
                assert audit.locator('.sr-tappable-image').count()>0,path
                assert audit.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(path,mode)
                assert audit.locator('main.article header h2').evaluate_all('''els=>els.every(e=>getComputedStyle(e).color===getComputedStyle(document.body).color&&getComputedStyle(e.closest("header")).backgroundColor==="rgba(0, 0, 0, 0)")'''),(path,mode)
                if 'all-approaches' in path:
                    assert audit.locator('.sr-related-card').count()==4,path
                    assert audit.locator('.sr-related-cta:visible').count()==4,path
                    assert all(label.strip() not in ['Докладніше','Детальніше','Read more','Learn more','See details'] for label in audit.locator('.sr-related-card a:visible').all_inner_texts()),path
                else:
                    assert audit.locator('.sr-procedure-nav').count()==1,path
                    assert audit.locator('.sr-procedure-section').count()>=2,path
                if suffix=='.uk.html' and 'all-approaches' in path:
                    assert audit.locator('.ao-v82-controls:visible').count()==0,path
                    assert audit.locator('[class^="ua-graphic-localization-"]:visible').count()==0,path
                img=audit.locator('main img.sr-tappable-image').first
                try:
                    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0&&e.naturalHeight>0',arg=img.element_handle(),timeout=15000)
                    assert img.is_visible(),(path,mode,'first clinical image has no visible layout box')
                    img.scroll_into_view_if_needed()
                    img.click()
                    assert audit.locator('.sr-gallery').is_visible(),(path,mode)
                    large=audit.locator('.sr-gallery-canvas img')
                    audit.wait_for_function('e=>e.complete&&e.naturalWidth>0',arg=large.element_handle(),timeout=15000)
                except Exception as exc:
                    raise AssertionError((path,mode,'clinical image/gallery regression',img.evaluate('e=>({src:e.currentSrc,loading:e.loading,width:e.naturalWidth,height:e.naturalHeight,rect:e.getBoundingClientRect().toJSON()})'))) from exc
                audit.locator('.sr-gallery button[aria-label="'+('Закрити' if suffix=='.uk.html' else 'Close')+'"]').click()
                assert not audit.locator('.sr-gallery').is_visible(),path
            if 'nonaccidental' in path and suffix=='.uk.html':
                assert audit.locator('[data-clinical-warning="source-verification"]').is_visible(),path
    print('R21: legacy article layouts, 10 bilingual screenshot regression pages, direct gallery access and clinical warnings verified.')
    # Actual paired treatment page from the reported screenshot, not a synthetic fixture.
    for suffix in ['.uk.html','.html']:
        uk=suffix=='.uk.html'
        path='supplement/93030b51e5316c01cd87'+suffix
        audit.goto(base+path,wait_until='load')
        audit.locator('html.sr-ui-ready').wait_for()
        assert audit.locator('.sr-method-card').count()==5,path
        assert audit.locator('.sr-method-cta:visible').count()==5,path
        assert audit.locator('.sr-method-card h3:visible').filter(has_text='Основні показання' if uk else 'Main indications').count()==0,path
        assert audit.locator('.sr-availability-note').count()==1,path
        assert audit.locator('.sr-toolbar-details').count()==1,path
        assert audit.locator('.sr-back').get_attribute('href').endswith('0da1ddf87cb3bb3f3683'+suffix),path
        for mode in ['light','dark']:
            audit.locator('.sr-theme button[data-theme='+mode+']').click()
            cta=audit.locator('.sr-method-cta').first
            assert cta.evaluate('e=>getComputedStyle(e).display==="flex"&&e.getBoundingClientRect().height>=48'),(path,mode)
        audit.locator('.sr-method-cta').first.click()
        assert audit.locator('.sr-back').evaluate('e=>new URL(e.href).pathname.endsWith("93030b51e5316c01cd87'+suffix+'")'),path
        audit.locator('.sr-back').click()
        assert audit.url.endswith(path),path
    print('R22: bilingual treatment CTAs, empty indications, reading tools and contextual return verified.')
    audit.close()
    print('R17 typography: 16px navigation and pathway labels, 15px anatomy labels, larger clinical previews and responsive bounds verified.')
    print('R13: 1926 exact language switches; 121 bilingual fracture cards; 484 treatment/definition targets; 24 region pages; 10 responsive home layouts; keyboard, themes, fullscreen and iframe checks passed.')

def run():
    source=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as temp:
        Path(temp,'ao-pediatric-reader').symlink_to(source,target_is_directory=True)
        server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}/ao-pediatric-reader/'
        try:
            with sync_playwright() as p:
                chrome=shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium')
                browser=p.chromium.launch(headless=True,**({'executable_path':chrome} if chrome else {}))
                page=browser.new_page(viewport={'width':1280,'height':900})
                page.goto(base+'ua/',wait_until='load')
                assert page.locator('.sr-region').count()==12
                assert page.locator('.sr-zone').count()==6
                assert page.locator('.sr-zone-group').count()==6
                if (source/'navigation/pediatric-navigation-alpha.webp').is_file():
                    assert page.locator('.sr-owner-art').evaluate('(img) => img.complete && img.naturalWidth===1024 && img.naturalHeight===1536')
                    assert page.locator('.sr-owner-lines g').count()==6
                    assert page.locator('.sr-owner-art').evaluate('(img) => {const c=document.createElement("canvas");c.width=1;c.height=1;const x=c.getContext("2d");x.drawImage(img,0,0,1,1,0,0,1,1);return x.getImageData(0,0,1,1).data[3]===0}')
                    assert page.locator('.sr-owner-map').evaluate('(e) => {const i=e.querySelector("img"),r=e.getBoundingClientRect(),a=i.getBoundingClientRect();const dual=e.closest(".sr-dual-atlas");return Math.abs(r.width*(dual?1024/1228:1)-a.width)<1 && Math.abs(r.height-a.height)<1 && Math.abs(r.height/r.width-(dual?1536/1228:1.5))<.02 && getComputedStyle(i).position==="absolute"}')
                    page.locator('.sr-zone[data-zone=hip]').click()
                    assert page.locator('#zone-hip').get_attribute('data-selected')=='true'
                    assert page.locator('.sr-quick-panel').is_visible()
                    assert page.locator('.sr-owner-zone[data-zone=hip]').get_attribute('aria-expanded')=='true'
                    assert page.locator('.sr-quick-panel').evaluate('(el) => getComputedStyle(el).position')=='absolute'
                    assert page.locator('.sr-quick-link').count()==2
                    page.locator('.sr-quick-close').click()
                    assert not page.locator('.sr-quick-panel').is_visible()
                else:
                    assert page.locator('.sr-skeleton a').count()==12
                if list((source/'navigation').glob('ao-pediatric-skeleton.*')):
                    assert page.locator('.sr-atlas-art').evaluate('(img) => img.complete && img.naturalWidth > 0')
                    page.locator('.sr-zone[data-zone=elbow]').click()
                    assert page.locator('#zone-elbow').evaluate('(el) => el === document.activeElement')
                assert page.locator('#zone-elbow .sr-region').count()==2
                page.locator('.sr-theme button[data-theme=dark]').click()
                assert page.locator('html').get_attribute('data-ao-theme')=='dark'
                page.reload(wait_until='load')
                assert page.locator('.sr-theme button[data-theme=dark]').get_attribute('aria-pressed')=='true'
                dark_palette=page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")
                page.emulate_media(color_scheme='dark')
                assert page.locator('.sr-theme button').count()==2
                assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")==dark_palette
                page.emulate_media(color_scheme='light')
                assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--sr-bg').trim()")==dark_palette
                fresh=browser.new_page(viewport={'width':390,'height':844},color_scheme='dark')
                fresh.goto(base+'ua/',wait_until='load')
                assert fresh.locator('html').get_attribute('data-ao-theme')=='light'
                assert fresh.locator('.sr-theme button[data-theme=light]').get_attribute('aria-pressed')=='true'
                fresh.close()
                page.locator('.sr-theme button[data-theme=light]').click()
                assert page.locator('html').get_attribute('data-ao-theme')=='light'
                if page.locator('.sr-owner-map').count():
                    assert not page.locator('[data-map-fallback]').is_visible()
                    assert page.locator('.sr-fullscreen').count()==1
                    assert page.locator('.sr-fullscreen svg').count()==1
                    assert page.locator('.sr-step-label:visible').count()==4
                    assert page.locator('.sr-step-label').evaluate_all('els=>els.every(e=>getComputedStyle(e).color!=="rgb(255, 255, 255)" || getComputedStyle(e.closest(".sr-step")).backgroundColor!=="rgb(255, 255, 255)")')
                    page.locator('.sr-zone[data-zone=shoulder]').click()
                    page.locator('.sr-quick-link[href*="proximal-humerus"]').click()
                else:
                    page.locator('.sr-region[href*="proximal-humerus"]').click()
                assert page.locator('.sr-card').count()==4
                assert page.locator('.sr-module-tabs a[aria-current=true]').count()==1
                page.locator('.sr-module-tabs a[href="#clinical-resources"]').click()
                assert page.locator('#clinical-resources').is_visible()
                page.emulate_media(color_scheme='dark')
                assert page.locator('#clinical-resources h2').evaluate('(el) => getComputedStyle(el).color')=='rgb(23, 52, 66)'
                page.emulate_media(color_scheme='light')
                assert page.locator('.sr-card:visible').count()==0
                page.locator('.sr-module-tabs a').first.click()
                assert page.locator('.sr-card:visible').count()>0
                assert page.locator('html').get_attribute('data-ao-theme')=='light'
                img=page.locator('.sr-card:visible img').first
                img.scroll_into_view_if_needed()
                page.wait_for_function('(img) => img.complete && img.naturalWidth > 0',arg=img.element_handle())
                fracture_id=page.locator('.sr-card:visible').first.get_attribute('id')
                page.locator('.sr-card:visible .sr-card-actions a').first.click()
                assert page.locator('.sr-step.sr-active').count()==1
                assert page.locator('.sr-step.sr-active .sr-step-label').inner_text().strip()
                assert page.locator('.sr-step.sr-active .sr-step-label').evaluate('e=>getComputedStyle(e).color===getComputedStyle(document.body).color')
                assert page.locator('.sr-article-tabs a[aria-current=page]').count()==1
                assert page.locator('.sr-steps a').filter(has_text='Діагноз').get_attribute('href').endswith('#'+fracture_id)
                page.locator('.sr-steps a').filter(has_text='Діагноз').click()
                assert page.locator('#'+fracture_id).is_visible()
                assert page.locator('#'+fracture_id).get_attribute('data-return-target')=='true'
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#'+fracture_id).is_visible()
                page.locator('.sr-language').click()
                page.locator('#'+fracture_id+' .sr-card-actions a').first.click()
                page.locator('.sr-article-nav .sr-local-nav a').last.click()
                assert page.locator('#ao-treatment-options').count()==1
                assert page.locator('.sr-step.sr-active b').inner_text()=='3'
                stage3=page.locator('.sr-step.sr-active .sr-step-label')
                assert stage3.inner_text()=='Вибір лікування'
                assert stage3.evaluate('e=>{const s=getComputedStyle(e),p=e.closest(".sr-step").getBoundingClientRect(),r=e.getBoundingClientRect();return s.color===getComputedStyle(document.body).color&&r.width>0&&r.height>0&&r.left>=p.left-1&&r.right<=p.right+1&&r.bottom<=p.bottom+1}')
                assert page.locator('body').get_attribute('data-sr-options')=='true'
                assert page.locator('.sr-method-card').count()>0
                # Real treatment thumbnails must occupy the reading column rather than
                # remain at their tiny intrinsic size, without stretching anatomy.
                preview=page.locator('.sr-method-card img').first
                preview.scroll_into_view_if_needed()
                page.wait_for_function('e=>e.complete&&e.naturalWidth>0',arg=preview.element_handle())
                for viewport_width in [320,390,430,1280]:
                    page.set_viewport_size({'width':viewport_width,'height':900})
                    bounds=preview.evaluate('''e=>{const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect(),s=getComputedStyle(e);return {width:r.width,height:r.height,available:p.width,fit:s.objectFit,ratio:e.naturalWidth/e.naturalHeight}}''')
                    assert bounds['width']>=min(220,bounds['available']-2) and bounds['height']>0 and bounds['fit']=='contain',(viewport_width,bounds)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),viewport_width
                page.set_viewport_size({'width':1280,'height':900})
                assert page.locator('main .ua-caption:visible').filter(has_text='Некоректний вихідний альтернативний опис').count()==0
                assert page.locator('main img[data-sr-corrected-alt]').count()>0
                assert page.locator('main img[data-sr-corrected-alt]').first.get_attribute('alt').startswith('Дві схеми')
                assert page.locator('.sr-method-meta').count()>0
                assert page.locator('.sr-availability-note').count()<=1
                if page.locator('.sr-availability-note').count():
                    assert not page.locator('.sr-availability-note').get_attribute('open')
                    page.locator('.sr-availability-note summary').click()
                    assert page.locator('.sr-availability-note p').is_visible()
                page.locator('main a[href$=".uk.html"]').first.click()
                assert page.locator('.sr-article-nav').count()==1
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert not page.locator('header nav a').filter(has_text='Вибір лікування').count()
                page.goto(base+'supplement/c49fa88b5cf345205cea.uk.html',wait_until='load')
                assert page.locator('.sr-procedure-nav').count()==1
                assert page.locator('.sr-procedure-section').count()>2
                assert page.locator('.sr-step.sr-active').inner_text().endswith('Методика')
                legend=page.locator('.sr-figure-legend').filter(has_text='Неврологічне обстеження: рухова функція').first
                assert legend.count()==1
                legend.locator('xpath=preceding-sibling::img').first.scroll_into_view_if_needed()
                page.wait_for_function('e=>e.dataset.srDuplicateLabels==="true"',arg=legend.element_handle(),timeout=15000)
                assert not legend.is_visible()
                assert page.locator('.sr-figure-open:visible,.ao-l14-image-button:visible').count()==0
                assert page.locator('.ua-clinical-editorial:visible').filter(has_text='компартмент-синдрому').count()>0
                page.locator('#sr-procedure-select').select_option(index=1)
                section_id=page.locator('#sr-procedure-select').input_value()
                assert page.url.endswith('#'+section_id)
                assert page.locator('.sr-procedure-count').inner_text().startswith('2 /')
                page.locator('.sr-tappable-image').first.press('Enter')
                assert page.locator('.sr-gallery').is_visible()
                assert page.locator('.sr-gallery-count').inner_text().startswith('1 /')
                page.locator('.sr-gallery button[aria-label="Збільшити"]').click()
                assert page.locator('.sr-gallery-canvas').evaluate('(e)=>e.classList.contains("sr-gallery-zoom")')
                page.locator('.sr-gallery button[aria-label="Наступна ілюстрація"]').click()
                assert page.locator('.sr-gallery-count').inner_text().startswith('2 /')
                page.locator('.sr-gallery button[aria-label="Закрити"]').click()
                assert not page.locator('.sr-gallery').is_visible()
                # Localized graphics can be compared with original pixels in the same viewer.
                localized=page.locator('img[data-ao-localized-svg]').first
                if localized.count():
                    localized.click()
                    assert page.locator('.sr-gallery-language').is_visible()
                    page.locator('.sr-gallery-language').click()
                    assert page.locator('.sr-gallery-canvas img').get_attribute('src').endswith('.png')
                    page.locator('.sr-gallery-language').click()
                    assert page.locator('.sr-gallery-canvas img').get_attribute('src').endswith('.svg')
                    page.locator('.sr-gallery button[aria-label="Закрити"]').click()
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('.sr-procedure-nav').count()==1
                assert page.locator('.sr-procedure-section').count()>2
                page.locator('.sr-tappable-image').first.click()
                assert page.locator('.sr-gallery').is_visible()
                page.locator('.sr-gallery button[aria-label="Close"]').click()
                assert not page.locator('.sr-gallery').is_visible()
                page.goto(base+'ua/',wait_until='load')
                page.locator('#sr-q').fill('Salter')
                page.locator('.sr-search button').click()
                page.locator('.search-result').first.wait_for(timeout=30000)
                assert page.locator('.search-result h2 a[lang=en]').count()==0
                assert page.locator('.search-result nav').count()==0
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#query').input_value()=='Salter'
                assert page.locator('h1').inner_text()=='Full-text search'
                page.locator('.search-result').first.wait_for(timeout=30000)
                page.locator('.sr-language').click()
                assert page.locator('html').get_attribute('lang')=='uk'
                assert page.locator('#query').input_value()=='Salter'
                page.goto(base+'en/',wait_until='load')
                page.locator('#sr-q').fill('Salter')
                page.locator('.sr-search button').click()
                assert page.locator('html').get_attribute('lang')=='en'
                assert page.locator('#language').input_value()=='en'
                page.locator('.search-result').first.wait_for(timeout=30000)
                mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
                mobile.goto(base+'ua/',wait_until='load')
                assert mobile.locator('.sr-region').count()==12
                assert mobile.locator('.sr-zone-group').count()==6
                if (source/'navigation/pediatric-navigation-alpha.webp').is_file():
                    assert mobile.locator('.sr-owner-art').evaluate('(img) => img.naturalWidth===1024')
                    mobile.locator('.sr-zone[data-zone=knee]').click()
                    assert mobile.locator('#zone-knee').get_attribute('data-selected')=='true'
                    assert mobile.locator('.sr-quick-panel').is_visible()
                    assert mobile.locator('.sr-quick-panel').evaluate('(el) => getComputedStyle(el).position')=='fixed'
                    assert not mobile.locator('[data-map-fallback]').is_visible()
                    assert mobile.locator('.sr-quick-link').count()==2
                    assert mobile.locator('.sr-owner-map').evaluate('(e) => {const r=e.getBoundingClientRect();return r.width<=innerWidth && r.height<=innerHeight*.7 && [...e.querySelectorAll(".sr-zone")].every(a=>{const p=a.getBoundingClientRect();return p.left>=r.left && p.right<=r.right && p.top>=r.top && p.bottom<=r.bottom;})}')
                    mobile.locator('.sr-quick-close').click()
                    # Simulate an embedded browser with missing/stale external CSS.
                    mobile.route('**/navigation/reader.*.css',lambda route:route.abort())
                    mobile.goto(base+'ua/',wait_until='load')
                    assert mobile.locator('.sr-owner-art').evaluate('(img) => {const a=img.getBoundingClientRect(),r=img.parentElement.getBoundingClientRect();const dual=img.closest(".sr-dual-atlas");return a.width<=innerWidth && Math.abs(a.width-r.width*(dual?1024/1228:1))<1 && Math.abs(a.height-r.height)<1}')
                    assert mobile.locator('.sr-owner-zone').first.evaluate('(a) => getComputedStyle(a).position==="absolute"')
                    mobile.unroute('**/navigation/reader.*.css')
                if mobile.locator('.sr-owner-map').count():
                    for width,height in [(320,640),(390,844),(430,932)]:
                        mobile.set_viewport_size({'width':width,'height':height})
                        mobile.goto(base+'ua/',wait_until='load')
                        assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                        assert mobile.locator('.sr-top').evaluate('''e=>[...e.querySelectorAll("button,nav a")].every(a=>{const r=a.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=44})'''),width
                        assert mobile.locator('.sr-owner-map').evaluate('''e=>{const r=e.getBoundingClientRect(),a=[...e.querySelectorAll(".sr-owner-zone")].map(x=>x.getBoundingClientRect());const labels=[...e.querySelectorAll('.sr-zone-label')];return labels.every(l=>{const p=l.getBoundingClientRect(),b=l.closest('a').getBoundingClientRect();return p.left>=b.left-1&&p.right<=b.right+1&&p.top>=b.top&&p.bottom<=b.bottom})&&a.every(p=>p.left>=r.left-1&&p.right<=r.right+1&&p.top>=r.top&&p.bottom<=r.bottom&&p.height>=44)&&a.every((p,i)=>a.slice(i+1).every(q=>p.right<=q.left||q.right<=p.left||p.bottom<=q.top||q.bottom<=p.top))}'''),width
                        for zone in ['shoulder','elbow','wrist','hip','knee','ankle']:
                            mobile.locator('.sr-owner-zone[data-zone='+zone+']').click()
                            assert mobile.locator('.sr-quick-link:visible').count()==2
                            mobile.locator('.sr-quick-close').click()
                    mobile.set_viewport_size({'width':390,'height':844})
                mobile.locator('.sr-theme button[data-theme=dark]').click()
                assert mobile.locator('html').get_attribute('data-ao-theme')=='dark'
                assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                if mobile.locator('.sr-owner-map').count():
                    mobile.locator('.sr-zone[data-zone=ankle]').click()
                    mobile.locator('.sr-quick-link[href*="distal-tibia-fibula"]').click()
                else:
                    mobile.locator('.sr-region[href*="distal-tibia-fibula"]').click()
                assert mobile.locator('.sr-card').count()>0
                assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth + 2')
                mobile.emulate_media(color_scheme='dark')
                mobile.locator('.sr-theme button[data-theme=light]').click()
                mobile.route('**/navigation/theme.*.js',lambda route:route.abort())
                mobile.goto(base+'ua/',wait_until='load')
                assert mobile.locator('html').get_attribute('data-ao-theme')=='light'
                assert mobile.evaluate('getComputedStyle(document.documentElement).colorScheme')=='light'
                mobile.unroute('**/navigation/theme.*.js')
                # Explicit theme must persist independently of the operating system.
                page.goto(base+'supplement/c49fa88b5cf345205cea.uk.html',wait_until='load')
                page.emulate_media(color_scheme='dark')
                page.locator('.sr-theme button[data-theme=dark]').click()
                palette=page.locator('main.article').evaluate('(e)=>[getComputedStyle(e).color,getComputedStyle(document.body).backgroundColor]')
                page.emulate_media(color_scheme='light')
                assert page.locator('main.article').evaluate('(e)=>[getComputedStyle(e).color,getComputedStyle(document.body).backgroundColor]')==palette
                page.locator('.sr-theme button[data-theme=light]').click()
                assert page.locator('main.article').evaluate('(e)=>getComputedStyle(e).color')!=palette[0]
                audit_r13(source,base,browser)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    print('Desktop/mobile navigation, fracture cards, treatment, UA/EN, and search smoke tests passed.')
if __name__=='__main__':run()
