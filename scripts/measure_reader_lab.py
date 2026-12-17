#!/usr/bin/env python3
"""Synthetic Core Web Vitals via a local test-only web-vitals bundle, no analytics/network reporting."""
import argparse, functools, json, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
class Local(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
class Quiet(ThreadingHTTPServer):
    def handle_error(self,request,address):
        import sys
        if not issubclass(sys.exc_info()[0],(BrokenPipeError,ConnectionResetError)):super().handle_error(request,address)
def check(ok,msg):
    if not ok:raise ValueError(msg)
def measure(browser,url,profile,scenario,bundle):
    metrics={};issues=[]
    ctx=browser.new_context(viewport=profile['viewport'],device_scale_factor=1,reduced_motion='reduce')
    ctx.expose_binding('saveVital',lambda _,name,value:metrics.update({name:float(value)}))
    ctx.add_init_script(script=bundle+"""
        if (window===top && location.protocol==='http:') {
            for (const fn of [webVitals.onLCP,webVitals.onCLS,webVitals.onINP]){
                fn(({name,value})=>window.saveVital(name,value),{reportAllChanges:true});
            }
        }""")
    p=ctx.new_page();p.set_default_timeout(45000)
    cdp=ctx.new_cdp_session(p);cdp.send('Network.enable')
    cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
    if profile['cpu']>1:
        cdp.send('Emulation.setCPUThrottlingRate',{'rate':profile['cpu']})
        cdp.send('Network.emulateNetworkConditions',{'offline':False,'latency':profile['ms'],
            'downloadThroughput':profile['mbps']*1000000/8,'uploadThroughput':2000000/8})
    p.on('pageerror',lambda e:issues.append(str(e)[:160]))
    p.on('response',lambda r:issues.append([r.status,urlsplit(r.url).path]) if r.status>=400 else None)
    p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
    paths={'home':'ua/','search':'ua/fulltext-v100.html?q=ESIN','article':'pages/pediatric-trauma/distal-humerus/approach/posterior-approach-without-olecranon-osteotomy.uk.html'}
    p.goto(url+paths[scenario],wait_until='load')
    if scenario=='search':
        p.locator('.search-result').first.wait_for()
        check(p.locator('#query').input_value()=='ESIN','missing initial query')
    p.evaluate("""async()=>{await document.fonts.ready;
       await Promise.all([...document.images].filter(i=>i.getBoundingClientRect().top<innerHeight&&i.getBoundingClientRect().bottom>0).map(i=>i.decode().catch(()=>null)));
       await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));}""")
    ready=p.evaluate('performance.now()')
    p.wait_for_timeout(300)
    if scenario=='home':
        for model in ['girl','boy']:
            p.locator('[data-model="'+model+'"]').click()
            p.wait_for_function("m=>document.querySelector('.sr-dual-atlas').dataset.selectedModel===m",arg=model)
    elif scenario=='search':
        for term in ['Пулюй','13-M/3.1','ґіпс']:
            p.locator('#query').fill(term);p.locator('#query').press('Enter')
            p.locator('.search-result').first.wait_for()
    else:
        p.locator('main img.sr-tappable-image').first.click()
        p.locator('dialog.sr-gallery[open] img').evaluate('el=>el.decode()')
        p.keyboard.press('+');p.keyboard.press('Escape')
    p.wait_for_timeout(500)
    outcomes=p.evaluate("""()=>({requests:performance.getEntriesByType('resource').length,
          index:performance.getEntriesByType("resource").filter(e=>/fulltext-data\\.js|fulltext\\..*\\.bin/.test(e.name)).map(e=>[e.name.split("/").pop(),e.encodedBodySize,e.transferSize,e.duration]),
          encodedBodyBytes:performance.getEntriesByType('resource').reduce((s,e)=>s+e.encodedBodySize,0),
          format:performance.getEntriesByType('navigation')[0]?.type})""")
    if scenario=='search':check(len(outcomes['index'])==1,'expected only one index request')
    p.goto('about:blank');p.wait_for_timeout(150)
    ctx.close()
    return dict(profile=profile['name'],page=scenario,readyMs=ready,metrics=metrics,errors=issues,**outcomes)
def main(args):
    root=args.root.resolve();check(root.name=='ao-pediatric-reader','expected project path')
    package=json.loads((args.bundle.parent.parent/'package.json').read_text())
    check(package['name']=='web-vitals','not web-vitals')
    bundle=args.bundle.read_text().split('//# sourceMappingURL=')[0]
    server=Quiet(('127.0.0.1',0),functools.partial(Local,directory=str(root.parent)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/{root.name}/'
    profiles=[dict(name='local',viewport={'width':1366,'height':768},cpu=1,ms=0,mbps=None),
              dict(name='constrained',viewport={'width':360,'height':800},cpu=4,ms=45,mbps=20)]
    try:
        with sync_playwright() as pl:
            browser=pl.chromium.launch(executable_path=args.executable)
            report={'engine':'Chromium '+browser.version,'webVitals':package['version'],'transport':'cold uncompressed localhost',
                    'disclaimer':'Synthetic interactions, not field percentiles or physical devices. Missing metrics remain unscored.','profiles':profiles,'runs':[]}
            for profile in profiles:
                for trial in range(args.rounds):
                    for scene in ['home','search','article']:
                        x=measure(browser,base,profile,scene,bundle);report['runs'].append(x)
                        args.report.write_text(json.dumps(report,indent=2)+'\n')
                        print(profile['name'],trial,scene,x['metrics'],x['errors'],flush=True)
            browser.close()
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('bundle',type=Path);ap.add_argument('report',type=Path)
    ap.add_argument('--executable');ap.add_argument('--rounds',type=int,default=3)
    main(ap.parse_args())
