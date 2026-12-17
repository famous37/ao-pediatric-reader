#!/usr/bin/env python3
"""Check actual bilingual treatment menus, AO identities, availability and return routes."""
import argparse,functools,json,shutil,threading
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from build_navigation import SRC,local,ui_spelling

def check(ok,hint):
    if not ok:raise AssertionError(hint)

def read_rows(path):
    return json.loads(path.read_text(encoding='utf8').split('=',1)[1].strip().removesuffix(';'))

def expected(site,rows,stats):
    records=[]
    pairs={a:b for a,b,*_ in rows}
    for path,other,*_ in rows:
        if 'data-sr-options="true"' not in (site/path).read_text(encoding='utf8'):continue
        pair=[]
        for lang,name in (('uk',path),('en',other)):
            dom=BeautifulSoup((site/name).read_text(encoding='utf8'),'html.parser')
            check(dom.body.get('data-sr-options')=='true' and dom.html['lang']==lang,name)
            changes=json.loads(dom.body.get('data-sr-method-labels','{}'))
            found={};cards=[]
            def label(s,kind):
                val=ui_spelling(s) if lang=='uk' else s
                if s!=val:found[s]=val;stats[kind]+=1
                return val
            for node in dom.select('main > article'):
                heading=node.find('h2',recursive=False)
                check(heading and not heading.find(True),name+' rich heading requires review')
                targets=node.select('a[data-original-href]')
                check(len(targets)==1,name)
                a=targets[0];dst=local(name,a['href']);origin=a['data-original-href']
                check(dst and dst in (pairs if lang=='uk' else pairs.values()),(name,dst))
                check(origin.startswith(SRC+'/') and origin in {e['href'] for e in
                    BeautifulSoup((site/dst).read_text(encoding='utf8'),'html.parser').select('header a[href]')},(name,dst))
                imgs=node.select('img')
                def alt(i):
                    value=i['alt']
                    if lang=='uk' and value.startswith('Редакційний візуальний опис (UA): '):
                        good=i.parent.select_one('p.ua-caption > strong')
                        check(good and good.get_text(strip=True)=='Редакційний візуальний опис (UA):',name)
                        clean=good.parent.get_text(strip=True).removeprefix(good.get_text(strip=True)).strip()
                        check(clean and clean in value and 'le fort' not in clean.lower(),name+' stale source description')
                        stats['verified_corrected_alts']+=1
                        return clean
                    return label(value,'alternatives')
                cards.append(dict(title=label(heading.get_text(),'titles'),
                    alt=[alt(i) for i in imgs],target=dst,origin=origin,
                    text=(('AO переглядає опис методики' if lang=='uk' else 'Under revision by AO')
                        if origin==SRC+'/distal-humerus/13-e-41m/open-reduction-screw-fixation'
                        else ('Вибрати методику' if lang=='uk' else 'Choose treatment'))))
                stats[lang+'_methods']+=1
            check(cards and changes==found,(name,len(changes),len(found)))
            pair.append((lang,name,cards));stats[lang+'_pages']+=1
        for ua,en in zip(pair[0][2],pair[1][2],strict=True):
            check(ua['origin']==en['origin'] and pairs[ua['target']]==en['target'],(path,ua['target'],en['target']))
        records.extend(pair)
    check((stats['uk_pages'],stats['en_pages'],stats['uk_methods'],stats['en_methods'])==(121,121,474,474),stats)
    return records

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

class Server(ThreadingHTTPServer):
    def handle_error(self,*args):
        import sys
        if not issubclass(sys.exc_info()[0],(BrokenPipeError,ConnectionResetError)):super().handle_error(*args)

def delayed_geometry(browser,base,width,items):
    # Hold real image requests until after the first layout, then measure the
    # same viewport and hit targets, without adding a timing-only sleep.
    page=browser.new_page(viewport={'width':width,'height':710},reduced_motion='reduce')
    waiting=[];release=False;errors=[]
    page.on('response',lambda r:errors.append([r.status,urlsplit(r.url).path]) if r.status>=400 else None)
    page.on('pageerror',lambda e:errors.append(str(e)[:140]))
    def handle(r):
        if not r.request.url.startswith(base):r.abort();return
        if not release and r.request.resource_type=='image':waiting.append(r)
        else:r.continue_()
    page.route('**/*',handle)
    def box():
        return page.locator('main > article.sr-method-card').evaluate_all("""cards=>cards.slice(0,3).map(c=>{
           const link=c.querySelector('a.sr-method-cta');
           const img=c.querySelector('img');
           return [link.getBoundingClientRect().top+scrollY,img.getBoundingClientRect().height,img.naturalWidth,img.complete];
        })""")
    def stable():page.evaluate("""async()=>{await document.fonts.ready;
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));}""")
    try:
        option='supplement/4ce8af29ddb8e9e96ae2.uk.html'
        page.goto(base+option,wait_until='domcontentloaded')
        page.locator('html.sr-ui-ready').wait_for()
        imgs=page.locator('main > article.sr-method-card img')
        page.locator('a.sr-method-cta').first.scroll_into_view_if_needed()
        stable();before=box()
        check(waiting and not before[0][2],('expected a deferred decode',before))
        release=True
        for r in waiting:r.continue_()
        for ix in range(3):
            img=imgs.nth(ix);img.scroll_into_view_if_needed()
            page.wait_for_function('i=>i.complete&&i.naturalWidth>0',arg=img.element_handle())
        stable();after=box()
        result={'width':width,'before':before,'after':after,'max_shift':max(abs(a[0]-b[0]) for a,b in zip(before,after,strict=True))}
        items.append(result)
        print(result,flush=True)
        check(result['max_shift']<1,result)
        check(not errors,errors)
        return result
    finally:page.close()


def test(site,engine,sample,report,shots,executable):
    stats=Counter();errors=[];rows=read_rows(site/'ua/fulltext-data.js')
    records=expected(site,rows,stats)
    handler=functools.partial(Quiet,directory=str(site.parent))
    server=Server(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/{site.name}/'
    if shots:shots.mkdir(exist_ok=True,parents=True)
    try:
        with sync_playwright() as pl:
            if not executable and engine=='chromium':
                executable=shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium')
            b=getattr(pl,engine).launch(executable_path=executable)
            p=b.new_page(viewport={'width':320,'height':710},reduced_motion='reduce')
            p.set_default_timeout(10000)
            p.on('pageerror',lambda e:errors.append(str(e)[:140]))
            p.on('response',lambda r:errors.append([r.status,urlsplit(r.url).path]) if r.status>=400 else None)
            p.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base) else route.abort())
            for i,(lang,name,want) in enumerate(records):
                if sample and i//2%20 and not any(s in name for s in ('4ce8af29ddb8e9e96ae2','13d6800565f91cb73363')):continue
                res=p.goto(base+name,wait_until='load')
                check(res and res.status==200 and p.url==base+name,name)
                p.locator('html.sr-ui-ready').wait_for()
                actual=p.locator('main > article.sr-method-card').evaluate_all("""(els,base)=>els.map(article=>{
                    const cta=article.querySelectorAll('a.sr-method-cta');
                    if(cta.length!==1||cta[0].getBoundingClientRect().height<44)return null;
                    return {title:article.querySelector(':scope > h2').textContent,alt:[...article.querySelectorAll('img')].map(i=>i.alt),
                        text:cta[0].textContent,target:cta[0].href.split('?')[0].slice(base.length),origin:cta[0].dataset.originalHref};
                })""",base)
                check(actual==want,(name,'wrong label or link',[i for i,(a,w) in enumerate(zip(actual,want)) if a!=w][:6]))
                if '13d6800565f91cb73363' in name:
                    gap=p.locator('.sr-method-cta[href*="135401e475cdd0087332"]')
                    check(gap.count()==1 and gap.is_visible() and 'AO' in gap.inner_text(),name+' missing protocol')
                    stats['revision_notices']+=1
                    if shots:
                        gap.scroll_into_view_if_needed()
                        p.screenshot(path=shots/f'revision-{lang}-320.png',animations='disabled')
                note=p.locator('.sr-availability-note');summary=note.locator('summary')
                check(note.count()==1 and not note.get_attribute('open') and summary.is_visible(),name+' disclosure')
                check(('Показання не наведено' if lang=='uk' else 'Indications not listed') in summary.inner_text(),name)
                check(('клінічних показань немає' if lang=='uk' else 'no clinical indications') in note.locator('p').text_content(),name)
                check(p.locator('main > article [data-source-lacuna="indications"]:visible').count()==0,name)
                check(p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),name+' viewport')
                stats[lang+'_rendered_pages']+=1;stats[lang+'_rendered_cards']+=len(want)
            # Follow the same anatomical entry, diagnosis and procedure links as the reader.
            for width,height in [(320,710),(1280,800)]:
                p.set_viewport_size({'width':width,'height':height})
                p.goto(base+'ua/',wait_until='load')
                p.locator('.sr-zone[data-zone=hip]').click()
                p.locator('.sr-quick-link[href*="femoral-shaft"]').click()
                p.wait_for_url('**/navigation/uk/femoral-shaft.html')
                p.locator('h3 a[href*="ddf7ed8fdf2e905efd8f.uk.html"]').click()
                p.wait_for_url('**/supplement/ddf7ed8fdf2e905efd8f.uk.html')
                p.locator('.sr-steps a[href*="4ce8af29ddb8e9e96ae2.uk.html"]').click()
                option='supplement/4ce8af29ddb8e9e96ae2.uk.html'
                p.wait_for_url(base+option)
                details=p.locator('.sr-availability-note')
                details.locator('summary').focus()
                p.keyboard.press('Enter');check(details.locator('p').is_visible(),width)
                if shots:
                    details.scroll_into_view_if_needed()
                    p.screenshot(path=shots/f'indications-{width}.png',animations='disabled')
                p.keyboard.press('Enter')
                check(not details.locator('p').is_visible(),width)
                expected_links=next(cards for lng,path,cards in records if path==option)
                for card in expected_links[:3]:
                    link=p.locator('.sr-method-cta[data-original-href="'+card['origin']+'"]')
                    check(link.count()==1,card['target'])
                    p.locator('html.sr-ui-ready').wait_for()
                    link.evaluate("el=>el.scrollIntoView({behavior:'instant',block:'center'})")
                    p.evaluate("""async()=>{await document.fonts.ready;
                          await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))}""")
                    hit=link.evaluate("""a=>{const r=a.getBoundingClientRect();
                          return a.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}""")
                    check(hit,(engine,width,card['target'],'centre obstructed'))
                    try:
                        link.click();p.wait_for_url(base+card['target']+'*')
                    except Exception:
                        print('Method click failed:',engine,width,card['target'],p.url,flush=True)
                        raise
                    p.locator('html.sr-ui-ready').wait_for()
                    check(parse_qs(urlsplit(p.url).query).get('sr-from')==[option],(width,p.url))
                    check(p.locator('.sr-steps .sr-step[aria-current=step]').inner_text().strip().endswith('Методика'),p.url)
                    check(p.locator('.sr-back').evaluate('e=>e.href')==base+option,(width,p.url))
                    p.locator('.sr-back').click()
                    p.wait_for_url(base+option)
                    stats['reader_roundtrips']+=1
            check(stats['revision_notices']==2,stats)
            check(not errors,errors)
            geometry=[]
            for w in (320,1280):delayed_geometry(b,base,w,geometry)
            data=dict(engine=engine,geometry=geometry,version=b.version,counts=dict(stats),errors=errors)
            if report:report.write_text(json.dumps(data,indent=2)+'\n')
            print(json.dumps(data));b.close()
    finally:server.shutdown();server.server_close()

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('site',type=Path);ap.add_argument('--browser',choices=['chromium','webkit','firefox'],default='chromium')
    ap.add_argument('--sample',action='store_true');ap.add_argument('--output',type=Path);ap.add_argument('--screenshots',type=Path)
    ap.add_argument('--executable')
    args=ap.parse_args();test(args.site.resolve(),args.browser,args.sample,args.output,args.screenshots,args.executable)
