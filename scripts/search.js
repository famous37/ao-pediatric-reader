(()=>{'use strict';
// Full-text search for the unified reader. One script serves UA and EN pages;
// results are limited to the page language and filtered by anatomical region.
const $=id=>document.getElementById(id);
const form=$('search-form'),q=$('query'),lang=$('language'),section=$('section-filter'),status=$('status'),results=$('results'),more=$('more'),clear=$('clear');
const configNode=$('sr-search-config');
if(!form||!q||!section||!status||!results||!more||!configNode)return;
const config=JSON.parse(configNode.textContent);
const en=document.documentElement.lang==='en',L=config.labels,root=new URL(config.root,location.href);
const PAGE=30;
const fold=s=>String(s).normalize('NFKC').toLowerCase().replace(/[’‘ʼ`´]/g,"'").replace(/[‐‑‒–—−]/g,'-');
const norm=s=>fold(s).replace(/\s+/g,' ').trim();
// Match normalized text while retaining offsets into the exact original display text.
function mappedText(text){
 let value='',starts=[],ends=[],pos=0;
 // Normalize a base letter together with its combining marks, e.g. І + ◌̈ → Ї.
 for(const ch of String(text).match(/\P{M}\p{M}*|\p{M}+/gu)||[]){
  const end=pos+ch.length;
  for(const c of fold(ch)){
   const space=/\s/u.test(c);
   if(space&&(!value||value.endsWith(' '))){if(value)ends[ends.length-1]=end;continue;}
   const piece=space?' ':c;
   value+=piece;
   for(let i=0;i<piece.length;i++){starts.push(pos);ends.push(end);}
  }
  pos=end;
 }
 if(value.endsWith(' ')){value=value.slice(0,-1);starts.pop();ends.pop();}
 return {value,starts,ends};
}
function matchRanges(text,t){
 const map=mappedText(text),marks=[];
 for(const word of t){
  if(!word)continue;
  let p=map.value.indexOf(word);
  while(p>=0){marks.push([map.starts[p],map.ends[p+word.length-1]]);p=map.value.indexOf(word,p+word.length);}
 }
 return marks.sort((a,b)=>a[0]-b[0]||b[1]-a[1]);
}
const terms=v=>[...new Set(norm(v).split(' ').filter(Boolean))];
const regionOf=path=>{for(const [slug] of config.regions){if(path.includes('/'+slug+'/')||path.endsWith('/'+slug+'.html')||path.endsWith('/'+slug+'.uk.html'))return slug;}return 'general';};
const labelOf=Object.fromEntries([...config.regions,['general',config.general]]);
if(!Array.isArray(window.AO_FULLTEXT)){status.textContent=L.unavailable;return;}
// Row: [ukPath, enPath, section, ukTitle, enTitle, ukText, enText]
const meta=Array.isArray(window.AO_SEARCH_META)&&window.AO_SEARCH_META.length===window.AO_FULLTEXT.length?window.AO_SEARCH_META:null;
const index=window.AO_FULLTEXT.map((r,i)=>{
 const path=en?r[1]:r[0],m=meta&&meta[i],title=m?(en?m[2]:m[1]):(en?r[4]:r[3]);
 return {i,path,region:m?m[0]:regionOf(r[0]),title,text:en?r[6]:r[5],titleHay:en?norm((m?m[2]+' ':'')+r[4]):norm(r[2]+' '+(m?m[1]+' ':'')+r[3]),bodyHay:null};
});
const used=new Set(index.map(x=>x.region));
for(const [slug,label] of [...config.regions,['general',config.general]]){if(!used.has(slug))continue;const o=document.createElement('option');o.value=slug;o.textContent=label;section.append(o);}
if(lang)lang.value=en?'en':'uk';
function score(x,t){
 let n=0;
 for(const w of t){
  if(x.titleHay.includes(w)){n+=8;continue;}
  if(x.bodyHay===null)x.bodyHay=norm(x.text);
  if(!x.bodyHay.includes(w))return -1;
  n++;
 }
 return n;
}
function search(value,region){const t=terms(value);if(!t.length)return [];const out=[];for(const x of index){if(region&&x.region!==region)continue;const s=score(x,t);if(s>=0)out.push({x,s});}const seen=new Set();return out.sort((a,b)=>b.s-a.s||a.x.i-b.x.i).map(r=>r.x).filter(x=>{const k=x.path.split('#')[0];const d=x.title+'\u0000'+x.text.slice(0,400);if(seen.has(k)||seen.has(d))return false;seen.add(k);seen.add(d);return true;});}
function snippet(text,t){
 const map=mappedText(text);let first=Infinity;
 for(const word of t){const p=map.value.indexOf(word);if(p>=0)first=Math.min(first,map.starts[p]);}
 const start=Math.max(0,(Number.isFinite(first)?first:0)-70),end=Math.min(text.length,start+240);
 return (start?'…':'')+text.slice(start,end)+(end<text.length?'…':'');
}
function highlight(node,text,t){
 const marks=matchRanges(text,t.filter(w=>w.length>=2));let pos=0;
 for(const [s,e] of marks){if(s<pos)continue;if(s>pos)node.append(text.slice(pos,s));const m=document.createElement('mark');m.textContent=text.slice(s,e);node.append(m);pos=e;}
 if(pos<text.length)node.append(text.slice(pos));
}
const params=()=>{const p=new URLSearchParams();if(q.value.trim())p.set('q',q.value);if(section.value)p.set('section',section.value);return p;};
const switcher=document.querySelector('.sr-top .sr-language');
function updateSwitch(){if(!switcher)return;const u=new URL(switcher.getAttribute('href'),location.href);u.search=params().toString();switcher.href=u.href;}
function remember(push=false){const p=params();updateSwitch();try{const u=new URL(location.href);u.search=p.toString();if(u.href!==location.href){if(push)history.pushState(null,'',u);else history.replaceState(history.state,'',u);}}catch{}}
let found=[],shown=0,submitted=[];
function renderNext(){const frag=document.createDocumentFragment();for(const x of found.slice(shown,shown+PAGE)){const el=document.createElement('article'),meta=document.createElement('small'),h=document.createElement('h2'),a=document.createElement('a'),p=document.createElement('p');el.className='search-result';meta.textContent=labelOf[x.region]||'';a.href=new URL(x.path,root).href;a.lang=en?'en':'uk';highlight(a,x.title,submitted);h.append(a);p.lang=a.lang;highlight(p,snippet(x.text,submitted),submitted);el.append(meta,h,p);frag.append(el);}results.append(frag);shown=Math.min(found.length,shown+PAGE);more.hidden=shown>=found.length;status.textContent=found.length?L.found.replace('{n}',found.length).replace('{shown}',shown):L.none;}
function run(save=true,push=false){results.replaceChildren();shown=0;submitted=terms(q.value);if(save)remember(push);if(!submitted.length){found=[];more.hidden=true;status.textContent=L.prompt;return;}found=search(q.value,section.value);renderNext();}
function restore(){
 const initial=new URLSearchParams(location.search);
 q.value=(initial.get('q')||'').slice(0,300);
 const wanted=initial.get('section');section.value=wanted&&[...section.options].some(o=>o.value===wanted)?wanted:'';
 updateSwitch();run(false);
}
form.addEventListener('submit',e=>{e.preventDefault();run(true,true);});
more.addEventListener('click',renderNext);
section.addEventListener('change',()=>{if(q.value.trim())run(true,true);else remember(true);});
clear.addEventListener('click',()=>{q.value='';section.value='';found=[];shown=0;results.replaceChildren();more.hidden=true;remember(true);status.textContent=L.prompt;q.focus();});
q.addEventListener('input',updateSwitch);
addEventListener('popstate',restore);
restore();
})();
