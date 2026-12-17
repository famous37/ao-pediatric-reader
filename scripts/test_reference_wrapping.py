"""Verify narrow-screen containment without dropping visible clinical reference text."""
import json,re
from bs4 import BeautifulSoup

RAW_NOTE=re.compile(r'<aside\b[^>]*\bclass=["\']editorial-note["\'][^>]*>.*?</aside>',re.I|re.S)
URL=re.compile(r'https?://[^\s<>()[\]]+')

def candidates(root):
    src=(root/'ua/fulltext-data.js').read_text(encoding='utf-8')
    pairs=json.loads(src.split('=',1)[1].strip().removesuffix(';'))
    if len(pairs)!=963:raise AssertionError('verify corpus size for source-note audit')
    out=[]
    for row in pairs:
        notes=RAW_NOTE.findall((root/row[0]).read_text(encoding='utf-8'))
        if any(URL.search(BeautifulSoup(n,'html.parser').get_text(' ',strip=True)) for n in notes):out.append(row[0])
    assert len(out)>=9,'unexpected loss of referenced source notes'
    return out

def exercise(browser,base,root,strict=True):
    page=browser.new_page(reduced_motion='reduce')
    paths=candidates(root);counts={};failures=[];archived=set();verified_http=set()
    try:
        for width,height in ((320,720),(375,780),(640,360),(1366,768)):
            page.set_viewport_size({'width':width,'height':height})
            count=0
            for path in paths:
                response=page.goto(base+path,wait_until='load')
                status=response.status if response is not None else None
                assert status==200 or (status==304 and path in verified_http),(path,status)
                if status==200:verified_http.add(path)
                page.locator('html.sr-ui-ready').wait_for()
                page.evaluate('async()=>{await document.fonts.ready;await new Promise(f=>requestAnimationFrame(()=>requestAnimationFrame(f)))}')
                state=page.evaluate("""()=>{const notes=[...document.querySelectorAll('main aside.editorial-note')].filter(n=>/https?:\\/\\//.test(n.textContent));const visible=notes.filter(n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden');return {visible:visible.length,any:notes.length,doc:document.documentElement.scrollWidth,
                  notes:visible.map(n=>[n.scrollWidth,n.clientWidth,Number.parseFloat(getComputedStyle(n).paddingInlineEnd)||0])};}""")
                assert state['any'],path
                if not state['visible']:archived.add(path)
                if state['doc']>width+1 or any(w>c+1 for w,c,_ in state['notes']):
                    failures.append({'route':path,'width':width,'document':state['doc'],'long_notes':[[w,c] for w,c,_ in state['notes'] if w>c+1]})
                count+=1
            counts[str(width)]=count
        if strict:
            assert not failures,failures
            assert len(paths)-len(archived)>=8,(paths,archived)
        return dict(routes=len(paths),cases=counts,failures=failures,archived=sorted(archived))
    finally:page.close()
