#!/usr/bin/env python3
"""Exercise the generated reader through the same /ua/ route used by Pages."""
import argparse, functools, json, os, shutil, threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from test_step_deep_links import exercise as step_deep_links
from test_reference_wrapping import exercise as reference_wrapping

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def transport(browser,base,root):
    """Real bilingual searches in standalone and embedded contexts.
    Exactly one complete index response is allowed on each successful path.
    """
    reports={}
    packed=list((root/'navigation').glob('fulltext.*.bin'))
    assert len(packed)==1
    path=packed[0].relative_to(root).as_posix()
    raw='ua/fulltext-data.js'
    for lang,target in [('uk','ua/fulltext-v100.html'),('en','en/search.html')]:
        for mode in ('embedded','no-decompression','cached-shell','corrupt'):
            events=[];errors=[]
            page=browser.new_page(viewport={'width':390,'height':780},reduced_motion='reduce')
            try:
                page.on('pageerror',lambda e:errors.append(str(e)[:140]))
                def fetch_result(response):
                    dest=urlsplit(response.url).path
                    for rel in (raw,path):
                        if dest.endswith('/'+rel):events.append((response.status,rel))
                page.on('response',fetch_result)
                if mode=='no-decompression':
                    page.add_init_script('Object.defineProperty(window,"DecompressionStream",{value:undefined})')
                if mode in ('cached-shell','corrupt'):
                    page.route(base+path,lambda r:r.fulfill(status=404 if mode=='cached-shell' else 200,
                        content_type='application/octet-stream',body='{}'))
                src=base+target+'?q=ESIN&section=femoral-shaft'
                if mode=='embedded':
                    page.goto(base+'ua/',wait_until='load')
                    page.evaluate("""src=>{const box=document.createElement('iframe');box.title='QA';
                        box.style='width:100%;height:700px;border:none';box.src=src;document.body.replaceChildren(box);}""",src)
                    frame=page.frame_locator('iframe[title="QA"]')
                else:
                    page.goto(src,wait_until='load')
                    frame=page
                if mode=='corrupt':
                    failure='Пошук тимчасово недоступний.' if lang=='uk' else 'Search is temporarily unavailable.'
                    frame.get_by_text(failure,exact=True).wait_for(timeout=15000)
                    assert not frame.locator('.search-result').count()
                    expected=[(200,path)]
                else:
                    frame.locator('.search-result').first.wait_for(timeout=30000)
                    assert frame.locator('#query').input_value()=='ESIN'
                    assert frame.locator('#section-filter').input_value()=='femoral-shaft'
                    assert frame.locator('#language').input_value()==lang
                    assert frame.locator('#results[aria-busy=true]').count()==0
                    assert frame.locator('.search-result h2 a').evaluate_all(
                        '(els,lang)=>els.length>0&&els.every(e=>e.lang===lang)',lang)
                    assert frame.locator('html').evaluate('e=>e.ownerDocument.defaultView.AO_FULLTEXT.length')==963
                    expected={'embedded':[(200,path)],'no-decompression':[(200,raw)],
                        'cached-shell':[(404,path),(200,raw)]}[mode]
                assert events==expected,(lang,mode,events)
                assert not errors,(lang,mode,errors)
                reports[lang+'-'+mode]={'transport':events}
            finally:page.close()
    return reports

def gallery_fit(browser,base,screenshot):
    """A stale 68dvh override capped the fitted image *before* zooming.
    Check actual pixels vs the decoded source, not just the presence of a dialog.
    """
    page=browser.new_page(reduced_motion='reduce')
    page.bring_to_front()
    page.set_default_timeout(13000)
    errors=[];results=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:140]))
    page.on('response',lambda r:errors.append([r.status,urlsplit(r.url).path]) if r.status>=400 else None)
    try:
        for width,height in [(1366,768),(320,720),(844,390),(768,1024),(1920,1080)]:
            page.set_viewport_size(dict(width=width,height=height))
            for ident,part,selector in [('98145c416ec6ce43d141','ua','main img[data-ao-localized-svg$="/97.svg"]'),
                                        ('f3a4bcf5468f3d0b326b','en','main img')]:
                route='supplement/'+ident+('.uk.html' if part=='ua' else '.html')
                page.goto(base+route,wait_until='load')
                page.wait_for_function('([w,h])=>innerWidth===w&&innerHeight===h',arg=[width,height])
                img=page.locator(selector).first
                # A lazy image need not have an active request at the instant it enters
                # the viewport. Firefox may reject decode() before that request exists.
                # Require both the real download and a successful decode, not a fixed sleep.
                img.scroll_into_view_if_needed()
                page.wait_for_function('i=>i.currentSrc&&i.complete&&i.naturalWidth>0&&i.naturalHeight>0',arg=img.element_handle())
                img.evaluate('el=>el.decode()')
                img.evaluate("""i=>{delete window.__galleryOrigin;i.addEventListener('pointerdown',()=>{
                    window.__galleryOrigin=scrollY;
                },{once:true})}""")
                img.click()
                origin=page.evaluate('window.__galleryOrigin')
                dlg=page.locator('.sr-gallery[open]');dlg.wait_for()
                canvas=dlg.locator('.sr-gallery-canvas')
                pic=canvas.locator('img')
                def size(zoom):
                    page.wait_for_function('i=>i.currentSrc===i.src&&i.complete&&i.naturalWidth>0&&i.naturalHeight>0&&i.offsetWidth&&i.offsetHeight',arg=pic.element_handle())
                    pic.evaluate('i=>i.decode()')
                    fit=pic.evaluate("""async (i,z)=>{
                        // WebKit reports presentation-scaled naturalWidth on a styled SVG.
                        const raw=new Image();raw.src=i.currentSrc;await raw.decode();
                        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
                        const w=raw.naturalWidth,h=raw.naturalHeight,c=i.parentElement;
                        const ratio=Math.min((c.clientWidth-8)/w,(c.clientHeight-8)/h);
                        const r=i.getBoundingClientRect();
                        return [r.width,r.height,w*ratio*z,h*ratio*z,w,h,Number(c.dataset.zoom)];
                    }""",zoom)
                    assert min(fit[:6])>0 and fit[6]==zoom,(part,width,fit)
                    assert max(abs(fit[j]-fit[j+2]) for j in (0,1))<3,(part,width,zoom,fit)
                    return [round(v,2) for v in fit[:2]]
                first=size(1)
                if width in (320,1366):screenshot(page,'gallery-'+part+'-'+str(width))
                page.keyboard.press('+')
                enlarged=size(1.5)
                # Round-trip between source and translation without resetting scale.
                if part=='ua':
                    for suffix in ('.png','.svg'):
                        dlg.locator('.sr-gallery-language').click()
                        assert pic.evaluate('i=>new URL(i.src).pathname').endswith(suffix)
                        size(1.5)
                page.keyboard.press('0')
                reset=size(1)
                assert max(abs(a-b) for a,b in zip(first,reset))<2,(first,reset)
                page.keyboard.press('Escape');dlg.wait_for(state='hidden')
                page.wait_for_function('i=>document.activeElement===i',arg=img.element_handle())
                assert abs(page.evaluate('scrollY')-origin)<2,(part,width,origin,page.evaluate('scrollY'))
                results.append([part,width,height,first,enlarged])
        assert not errors,errors
        return results
    finally:page.close()

def main():
    args=argparse.ArgumentParser()
    args.add_argument('source',type=Path)
    args.add_argument('--browser',choices=['chromium','webkit','firefox'],default='chromium')
    args.add_argument('--screenshots',type=Path)
    args.add_argument('--axe',type=Path)
    o=args.parse_args()
    root=o.source.resolve()
    assert root.is_dir() and (root/'ua/index.html').is_file()
    if o.screenshots:o.screenshots.mkdir(parents=True,exist_ok=True)
    report={'engine':o.browser,'queries':{},'widths':[],'articles':[],'axe':{},'errors':[]}
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root.parent)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/{root.name}/'
    def viewport(p,width,height):
        # WebKit may return from Playwright's resize before media queries switch.
        # Wait for the requested viewport, not for the assertion to become true.
        p.set_viewport_size({'width':width,'height':height})
        p.wait_for_function('''([w,h])=>innerWidth===w&&innerHeight===h&&
            matchMedia("(max-width:480px)").matches===(w<=480)''',arg=[width,height],timeout=6000)
        p.evaluate('''async()=>{await document.fonts.ready;
            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));}''')
        actual=p.evaluate('''()=>[innerWidth,innerHeight,matchMedia("(max-width:480px)").matches]''')
        assert actual==[width,height,width<=480],(o.browser,width,height,actual)
    def screenshot(page,name):
        if o.screenshots:page.screenshot(path=o.screenshots/(name+'.png'),animations='disabled')
    def audit(page,name):
        if not o.axe:return
        page.add_script_tag(path=str(o.axe))
        report['axe'][name]=page.evaluate("""async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v=>[v.id,v.impact,v.nodes.length,v.nodes[0].target,v.nodes[0].failureSummary.slice(0,240)])""")
    def page_ok(p):
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),p.url
        assert p.locator('html').get_attribute('lang')=='uk'
    try:
        with sync_playwright() as playwright:
            opts={}
            if o.browser=='chromium':
                path=shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium')
                if path:opts['executable_path']=path
            b=getattr(playwright,o.browser).launch(headless=True,**opts)
            p=b.new_page(viewport={'width':360,'height':800},color_scheme='dark',reduced_motion='reduce')
            p.on('pageerror',lambda e:report['errors'].append(str(e)[:200]))
            p.on('response',lambda r:report['errors'].append([r.status,urlsplit(r.url).path]) if r.status>=400 else None)
            p.goto(base+'ua/',wait_until='load')
            assert p.locator('html').get_attribute('data-ao-theme')=='light'
            assert p.get_by_text('Діягноз',exact=True).count()>0
            page_ok(p);screenshot(p,'home-360');audit(p,'home')
            p.locator('#sr-q').fill('Пулюй')
            p.locator('.sr-search button').click()
            p.wait_for_url('**/ua/fulltext-v100.html?**')
            p.locator('.search-result').first.wait_for()
            page_ok(p);screenshot(p,'search-360');audit(p,'search')
            def query(term):
                p.locator('#query').fill(term);p.locator('#query').press('Enter')
                assert p.locator('#query').input_value()==term
                assert p.locator('#results [lang="en"]').count()==0
                status=p.locator('#status').inner_text()
                paths=p.locator('.search-result h2 a').evaluate_all('els=>els.map(e=>new URL(e.href).pathname)')
                assert len(paths)==len(set(paths)),term
                report['queries'][term]=status
                return status,paths
            for group in (('Пулюй','рентген','рентґен','X-ray','X‑ray','X ray'),('гіпс','ґіпс'),('гвинт','ґвинт'),('діагноз','діягноз'),('діафіз','діяфіз'),('фрагмент','фраґмент')):
                start=query(group[0])
                assert start[1],group[0]
                if group[0]=='Пулюй':
                    marks=p.locator('#results mark').all_inner_texts()
                    assert any('рентгенограм' in x.lower() for x in marks)
                    assert all('маніпулю' not in x.lower() and x.lower()!='пулюй' for x in marks)
                    assert not any('traction injury; neonates' in x for x in p.locator('.search-result p').all_inner_texts())
                for term in group[1:]:assert query(term)==start,term
            for term in ('13-M/3.1','Salter–Harris','ESIN','femur','os femoris','humerus','tibia','флюороскопія','КТ','МРТ'):
                assert query(term)[1],term
            # Rejected source alts from a different anatomical site must not
            # generate a result. Actual image descriptions must remain searchable.
            for bad in ('Le Fort','Le-Fort I','щелепно-лицевої'):
                assert not query(bad)[1],bad
            assert any('0402ab974dec908faa69.uk.html' in x for x in query('Дві схеми іммобілізації')[1])
            assert not query('13-M/3.16384')[1]
            assert not p.locator('.sr-correction').count()
            assert not query('діягнзо')[1]
            p.locator('.sr-correction').click()
            assert p.locator('.search-result').count()>0
            # The labels have to fit without splitting a word even if the page
            # itself reports zero horizontal overflow. Check the actual glyph boxes.
            for lang in ('ua','en'):
                s=b.new_page(viewport={'width':320,'height':720},reduced_motion='reduce')
                s.goto(base+lang+'/',wait_until='load')
                for w in (320,360,390,430,480,481,480,481,540,768,1280):
                    viewport(s,w,720)
                    geometry=s.locator('.sr-steps').evaluate('''e=>({
                        actualWidth:innerWidth,innerHeight,grid:getComputedStyle(e).gridTemplateColumns,
                        top:[...e.querySelectorAll('.sr-step')].map(x=>x.getBoundingClientRect().top)})''')
                    assert s.locator('.sr-steps .sr-step').evaluate_all('els=>new Set(els.map(e=>Math.round(e.getBoundingClientRect().top))).size')==(2 if w<=480 else 1),(lang,w,geometry)
                    assert s.locator('.sr-step-label').evaluate_all(r'''els=>els.length===4 && els.every(el=>{
                        const node=el.firstChild, range=document.createRange();
                        return el.scrollWidth<=el.clientWidth+1 && [...node.data.matchAll(/[^\s]+/gu)].every(m=>{
                            range.setStart(node,m.index);range.setEnd(node,m.index+m[0].length);
                            return range.getClientRects().length===1;
                        })
                    })'''),(lang,w)
                    # Keep all six targets inside the map, clear of one another
                    # and the corresponding clinical landmark on both models.
                    for model in ('girl','boy'):
                        s.locator('[data-model="'+model+'"]').click()
                        s.wait_for_function("m=>document.querySelector('.sr-dual-atlas').dataset.selectedModel===m",arg=model)
                        bad=s.locator('.sr-owner-map').evaluate("""m=>{
                            const zones=[...m.querySelectorAll('.sr-owner-zone')], map=m.getBoundingClientRect();
                            const overlap=(r,s)=>r.left<s.right&&s.left<r.right&&r.top<s.bottom&&s.top<r.bottom;
                            return zones.filter(z=>{
                                const rect=z.getBoundingClientRect(),label=z.querySelector('.sr-zone-label');
                                const range=document.createRange();range.selectNodeContents(label);
                                const t=range.getBoundingClientRect();
                                const joint=m.querySelector('[data-leader="'+z.dataset.zone+'"] circle').getBoundingClientRect();
                                return range.getClientRects().length!==1||rect.height<44||rect.width<44||
                                    t.left<rect.left+1||t.right>rect.right-1||rect.left<map.left||rect.right>map.right||
                                    overlap(rect,joint)||zones.some(v=>v!==z&&overlap(rect,v.getBoundingClientRect()));
                            }).map(z=>{
                                const r=document.createRange();r.selectNodeContents(z.querySelector('.sr-zone-label'));
                                const box=e=>{const {left,top,width,height}=e.getBoundingClientRect();return [left,top,width,height]};
                                return {label:z.textContent,button:box(z),ink:box(r),lines:r.getClientRects().length,
                                    marker:box(m.querySelector('[data-leader="'+z.dataset.zone+'"] circle'))};
                            });
                        }""")
                        assert not bad,(lang,w,model,bad)
                        if w==320 and o.screenshots:
                            s.locator('.sr-owner-map').screenshot(path=o.screenshots/f'map-{lang}-{model}-320.png',animations='disabled')
                    s.evaluate('scrollTo(0,0)')
                    if w in (320,481):screenshot(s,'steps-'+lang+'-'+str(w))
                s.close()
            # Same opening paragraph must not collapse separate clinical documents.
            p.locator('#section-filter').select_option('proximal-humerus')
            query('Кіршнера')
            while p.locator('#more').is_visible():p.locator('#more').click()
            paths=p.locator('.search-result h2 a').evaluate_all('els=>els.map(e=>new URL(e.href).pathname.split("/").pop())')
            for identifier in ('dcf0336d74912ee5c3fe','20ea6e246b1b145e7611','4ee87a5a25d2e9bef0ec'):
                assert identifier+'.uk.html' in paths,(identifier,paths)
            assert len(paths)==len(set(paths))
            p.locator('#clear').click()
            query('ESIN')
            for width,height in [(320,640),(360,740),(390,844),(430,932),(540,820),(600,960),(768,1024),(844,390),(1024,768),(1280,800),(1440,900),(1920,1080),(2560,1440),(3840,2160)]:
                viewport(p,width,height);page_ok(p)
                assert p.locator('.sr-search-form :is(input,select,button):visible').evaluate_all('els=>els.every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=44})'),width
                report['widths'].append(width)
                if width in (320,768,1280):screenshot(p,'search-'+str(width))
            p.set_viewport_size({'width':320,'height':700})
            p.goto(base+'ua/glossary.html',wait_until='load');page_ok(p)
            p.locator('.sr-imaging summary').click()
            assert p.locator('.sr-imaging tbody tr').count()==7
            page_ok(p);screenshot(p,'glossary-320');audit(p,'glossary')
            p.set_viewport_size({'width':1280,'height':800});p.goto(base+'ua/',wait_until='load')
            screenshot(p,'home-1280')
            regions=json.loads((root/'navigation/search-meta.js').read_text(encoding='utf-8').split('=',1)[1].strip().removesuffix(';'))
            paired=json.loads((root/'ua/fulltext-data.js').read_text(encoding='utf-8').split('=',1)[1].strip().removesuffix(';'))
            # One illustrated article per region; do not imply device testing.
            covered=set()
            for row,m in zip(paired,regions):
                reg=m[0]
                if reg in covered or reg=='general' or len(row[5])<1800:continue
                if '<img ' not in (root/row[0]).read_text(encoding='utf-8'):continue
                for width in (320,1280):
                    p.set_viewport_size({'width':width,'height':760});p.goto(base+row[0],wait_until='load');page_ok(p)
                    assert p.locator('main img').count()
                    if not covered:screenshot(p,f'article-{width}');audit(p,f'article-{width}')
                covered.add(reg);report['articles'].append(row[0])
            assert len(covered)==12
            # Long native <select> labels made a 320px document 374px wide in WebKit,
            # even though the control's own visible bounding box fit the grid.
            report['procedure_widths']=[]
            for width,height in [(320,720),(375,780),(1280,800)]:
                p.set_viewport_size({'width':width,'height':height})
                p.goto(base+'supplement/33627c09bcf387992604.uk.html',wait_until='load')
                control=p.locator('#sr-procedure-select')
                control.wait_for()
                options=control.locator('option').all_text_contents()
                assert len(options)==10 and len(max(options,key=len))>36,options
                assert p.locator('.sr-procedure-nav button').count()==2
                def heading_visible():
                    metrics=control.evaluate("""s=>{
                        const nav=s.closest('.sr-procedure-nav'),section=document.getElementById(s.value);
                        const body=section.querySelector('h2').getBoundingClientRect();
                        return [nav.getBoundingClientRect().bottom,body.top,body.bottom,innerHeight];
                    }""")
                    assert metrics[0]<=metrics[1]+1 and metrics[2]<=metrics[3]+1,(width,metrics)
                for i in (3,5):
                    control.select_option(index=i)
                    p.evaluate('async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}')
                    page_ok(p)
                    assert control.evaluate('(s,i)=>s.selectedIndex===i&&location.hash==="#"+s.value&&document.getElementById(s.value).querySelector("h2").textContent.trim()===s.selectedOptions[0].text',i)
                    assert p.locator('.sr-procedure-nav :is(button,select)').evaluate_all(
                        'els=>els.every(e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.width>=44&&r.height>=44})'),width
                    heading_visible()
                    if i==3 and width==320:screenshot(p,'procedure-320')
                p.locator('.sr-procedure-nav button').last.click()
                assert control.evaluate('s=>s.selectedIndex===6')
                p.locator('.sr-procedure-nav button').first.click()
                assert control.evaluate('s=>s.selectedIndex===5')
                p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                heading_visible()
                p.go_back(wait_until='commit')
                p.wait_for_function('document.getElementById("sr-procedure-select").selectedIndex===6')
                p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                heading_visible()
                page_ok(p)
                report['procedure_widths'].append(width)
            p.set_viewport_size({'width':320,'height':700})
            p.goto(base+'pages/pediatric-trauma/further-reading/the-physis.uk.html',wait_until='load')
            assert p.locator('.sr-top .sr-language').get_attribute('hreflang')=='en'
            p.locator('.sr-fullscreen').click()
            child=p.frame_locator('iframe.sr-fullscreen-frame')
            child.locator('.sr-reading-menu>summary').click()
            assert child.locator('.sr-reading-menu-panel .sr-language:visible').count()==0
            assert child.locator('.sr-reading-menu-panel .sr-theme button:visible').count()==2
            screenshot(p,'reading-menu-320')
            child.locator('.sr-reading-menu>summary').click()
            child.locator('.sr-fullscreen').click()
            p.locator('.sr-fullscreen-host').wait_for(state='detached')
            assert p.locator('.sr-top .sr-language').is_visible()
            assert not report['errors'],report['errors']
            serious=[(state,item) for state,items in report['axe'].items() for item in items if item[1] in ('critical','serious')]
            assert not serious,serious
            report['gallery_fit']=gallery_fit(b,base,screenshot)
            report['transport']=transport(b,base,root)
            report['step_deep_links']=step_deep_links(b,base,root,screenshot)
            report['reference_wrapping']=reference_wrapping(b,base,root)
            b.close()
    finally:
        server.shutdown();server.server_close()
        print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
