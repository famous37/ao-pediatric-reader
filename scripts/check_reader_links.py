#!/usr/bin/env python3
"""Walk every published HTML file and verify local targets, IDs and language routes."""
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import argparse,json
BASE='https://famous37.github.io/ao-pediatric-reader/'
ATTRS=('href','src','action','poster','data-ao-localized-svg','data-ao-original-png')
class Document(HTMLParser):
    def __init__(self,path):
        super().__init__();self.anchors=Counter();self.links=[];self.lang=None;self.images=0;self.missing_alt=0
        self.feed(path.read_text(encoding='utf8'));self.close()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='html':self.lang=a.get('lang')
        if tag=='img':
            self.images+=1
            if 'alt' not in a:self.missing_alt+=1
        if a.get('id'):self.anchors[a['id']]+=1
        if tag=='a' and a.get('name') and a['name']!=a.get('id'):self.anchors[a['name']]+=1
        for key in ATTRS:
            if key in a and a[key]:self.links.append((tag,key,a[key]))
        if a.get('srcset') and not a['srcset'].startswith('data:'):
            for src in a['srcset'].split(','):
                if src.strip():self.links.append((tag,'srcset',src.strip().split()[0]))
def inspect(root):
    root=root.resolve(); stats=Counter();issues=defaultdict(list);ids={}
    files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    def error(reason,*items):
        stats[reason]+=1
        if len(issues[reason])<8:issues[reason].append(items)
    def doc(page):
        if page not in ids:ids[page]=Document(root/page)
        return ids[page]
    for p in sorted(x for x in files if x.endswith('.html')):
        d=doc(p);stats['pages']+=1;stats['image_elements']+=d.images;stats['missing_alt']+=d.missing_alt
        if not d.lang:error('missing_lang',p)
        for key,num in d.anchors.items():
            if num>1:error('duplicate_id',p,key,num)
        for tag,key,raw in d.links:
            u=urlsplit(urljoin(BASE+p,raw.strip()))
            if u.scheme=='javascript':error('script_url',p,tag,key);continue
            if u.netloc!='famous37.github.io' or u.scheme!='https':
                stats['nonlocal_or_inline']+=1;continue
            if not u.path.startswith('/ao-pediatric-reader/'):
                stats['same_host_other_project']+=1;continue
            target=unquote(u.path[len('/ao-pediatric-reader/'):])
            if target.endswith('/') or not target:target+='index.html'
            stats['local_references']+=1
            if target not in files:
                error('missing_local',p,tag,key,raw[:140]);continue
            if target.endswith('.html') and u.fragment:
                stats['anchor_references']+=1
                fragment=unquote(u.fragment).split(':~:text=')[0]
                if fragment and fragment not in doc(target).anchors:error('missing_anchor',p,target,fragment[:100])
    return {'stats':dict(stats),'examples':dict(issues)}
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('site',type=Path)
    result=inspect(parser.parse_args().site)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result['stats'].get('pages') or result['examples']:raise SystemExit(1)
