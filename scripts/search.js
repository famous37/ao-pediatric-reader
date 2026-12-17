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
const fold=s=>String(s).normalize('NFKC').toLowerCase().replace(/ґ/g,'г').replace(/[’‘ʼ`´]/g,"'").replace(/[‐‑‒–—−]/g,'-');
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
// Keep search normalization separate from the editorial text and its source.
const dictionary=globalThis.AO_SEARCH_TERMS||[];
const aliases=new Map();
const spellings=new Map();
for(const {queries,match} of dictionary){
 const words=[...new Set(match.map(norm))];
 for(const query of queries){
  const key=norm(query);
  aliases.set(key,words);
  if(/^\p{L}{5,25}$/u.test(key))spellings.set(key,query);
 }
}
const letter=c=>!!c&&/[\p{L}\p{N}]/u.test(c);
const exact=new Set(['кт','ct','мрт','mri','рентген','пулюй','esin','есін']);
function position(hay,word,start=0,boundary=true){
 let i=hay.indexOf(word,start);
 if(!boundary)return i;
 while(i>=0){
  if(!letter(hay[i-1])&&(!exact.has(word)||!letter(hay[i+word.length])))return i;
  i=hay.indexOf(word,i+1);
 }
 return -1;
}
function plan(raw){
 // Preserve classification codes and Latin names; no phonetic rewriting of identifiers.
 const parts=terms(raw.slice(0,300).replace(/(?:пулюївськ|рент[гґ]енівськ)(?:ий|ого|ому|і|их|ими)\s+знім(?:ок|ка|ку|ки|ків|ках|ками)(?!\p{L})/giu,'рентгенограма').replace(/\b[xX]\s+rays?\b/gi,'X-ray').replace(/\bSalter\s+Harris\b/gi,'Salter-Harris'));
 return parts.filter((word,i)=>!(word==='os'&&['femoris','humeri','tibiae','fibulae','radii','ulnae'].includes(parts[i+1])))
 .map(word=>({word,boundary:aliases.has(word),choices:aliases.get(word)||[word]}));
}
function locate(hay,part){
 let best=-1;
 for(const choice of part.choices){
  const index=position(hay,choice,0,part.boundary);
  if(index>=0&&(best<0||index<best))best=index;
 }
 return best;
}
// Offer, never silently substitute, one unambiguous edit to a known word.
function suggestion(parts){
 if(parts.length!==1||parts[0].boundary||!/^\p{L}{5,25}$/u.test(parts[0].word))return '';
 const word=parts[0].word;
 let candidate='';
 for(const [k,display] of spellings){
  if(Math.abs(k.length-word.length)>1)continue;
  let n=0;while(n<k.length&&k[n]===word[n])n++;
  const ok=k.length===word.length?
   (k.slice(n+1)===word.slice(n+1)||(k[n]===word[n+1]&&k[n+1]===word[n]&&k.slice(n+2)===word.slice(n+2))):
   (k.length>word.length?k.slice(n+1)===word.slice(n):k.slice(n)===word.slice(n+1));
  if(ok){if(candidate)return '';candidate=display;}
 }
 return candidate;
}
const regionOf=path=>{for(const [slug] of config.regions){if(path.includes('/'+slug+'/')||path.endsWith('/'+slug+'.html')||path.endsWith('/'+slug+'.uk.html'))return slug;}return 'general';};
const labelOf=Object.fromEntries([...config.regions,['general',config.general]]);
if(!Array.isArray(window.AO_FULLTEXT)){status.textContent=L.unavailable;return;}
// Row: [ukPath, enPath, section, ukTitle, enTitle, ukText, enText]
const meta=Array.isArray(window.AO_SEARCH_META)&&window.AO_SEARCH_META.length===window.AO_FULLTEXT.length?window.AO_SEARCH_META:null;
const index=window.AO_FULLTEXT.map((r,i)=>{
 const path=en?r[1]:r[0],m=meta&&meta[i],title=m?(en?m[2]:m[1]):(en?r[4]:r[3]);
 const region=m?m[0]:regionOf(r[0]);
 return {i,path,region,title,text:en?r[6]:r[5],titleHay:norm(title+' '+(en?r[4]:r[3])),
  tags:norm((labelOf[region]||'')+' '+(en?'':r[2])),bodyHay:null,pairHay:null};
});
const used=new Set(index.map(x=>x.region));
for(const [slug,label] of [...config.regions,['general',config.general]]){if(!used.has(slug))continue;const o=document.createElement('option');o.value=slug;o.textContent=label;section.append(o);}
if(lang)lang.value=en?'en':'uk';
function score(x,parts){
 let n=0;
 for(const part of parts){
  if(locate(x.titleHay,part)>=0){n+=12;continue;}
  if(locate(x.tags,part)>=0){n+=4;continue;}
  if(x.bodyHay===null)x.bodyHay=norm(x.text);
  if(locate(x.bodyHay,part)>=0){n+=3;continue;}
  // Search the exact bilingual counterpart without displaying a second article,
  // foreign metadata or fragments from another anatomical site.
  if(!part.boundary&&!(en?/[а-яіїєґ]/i:/[a-z]/i).test(part.word))return -1;
  if(x.pairHay===null){const r=window.AO_FULLTEXT[x.i];x.pairHay=norm((en?r[3]:r[4])+' '+(en?r[5]:r[6]));}
  if(locate(x.pairHay,part)<0)return -1;
  n++;
 }
 return n;
}
function search(parts,region){
 if(!parts.length)return [];
 const out=[],seen=new Set();
 for(const x of index){
  if(region&&x.region!==region)continue;
  const s=score(x,parts);
  if(s<0)continue;
  // Same prefix is NOT the same procedure. Only deduplicate a canonical article URL.
  const id=x.path.split('#')[0];
  if(seen.has(id))continue;
  seen.add(id);out.push({x,s});
 }
 return out.sort((a,b)=>b.s-a.s||a.x.i-b.x.i).map(r=>r.x);
}
function snippet(x,parts){
 const text=x.text,hay=x.bodyHay??(x.bodyHay=norm(text));
 let first=Infinity;
 for(const part of parts){const p=locate(hay,part);if(p>=0)first=Math.min(first,p);}
 // Only expand a full offset map when whitespace/compatibility folding moved positions.
 if(Number.isFinite(first)&&hay.length!==text.length)first=mappedText(text).starts[first]??0;
 const start=Math.max(0,(Number.isFinite(first)?first:0)-70),end=Math.min(text.length,start+240);
 return (start?'…':'')+text.slice(start,end)+(end<text.length?'…':'');
}
function highlight(node,text,parts){
 const map=mappedText(text),marks=[];
 for(const part of parts)for(const word of part.choices){
  if(word.length<2)continue;
  let i=position(map.value,word,0,part.boundary);
  while(i>=0){
   // Highlight the whole inflected spelling for a dictionary stem.
   let end=i+word.length;
   if(part.boundary)while(letter(map.value[end]))end++;
   marks.push([map.starts[i],map.ends[end-1]]);i=position(map.value,word,end,part.boundary);
  }
 }
 marks.sort((a,b)=>a[0]-b[0]||b[1]-a[1]);
 let pos=0;
 for(const [s,e] of marks){if(s<pos)continue;if(s>pos)node.append(text.slice(pos,s));const m=document.createElement('mark');m.textContent=text.slice(s,e);node.append(m);pos=e;}
 if(pos<text.length)node.append(text.slice(pos));
}
const params=()=>{const p=new URLSearchParams();if(q.value.trim())p.set('q',q.value);if(section.value)p.set('section',section.value);return p;};
const switcher=document.querySelector('.sr-top .sr-language');
function updateSwitch(){if(!switcher)return;const u=new URL(switcher.getAttribute('href'),location.href);u.search=params().toString();switcher.href=u.href;}
function remember(push=false){const p=params();updateSwitch();try{const u=new URL(location.href);u.search=p.toString();if(u.href!==location.href){if(push)history.pushState(null,'',u);else history.replaceState(history.state,'',u);}}catch{}}
let found=[],shown=0,submitted=[];
function renderNext(){const frag=document.createDocumentFragment();for(const x of found.slice(shown,shown+PAGE)){const el=document.createElement('article'),meta=document.createElement('small'),h=document.createElement('h2'),a=document.createElement('a'),p=document.createElement('p');el.className='search-result';meta.textContent=labelOf[x.region]||'';a.href=new URL(x.path,root).href;a.lang=en?'en':'uk';highlight(a,x.title,submitted);h.append(a);p.lang=a.lang;highlight(p,snippet(x,submitted),submitted);el.append(meta,h,p);frag.append(el);}results.append(frag);shown=Math.min(found.length,shown+PAGE);more.hidden=shown>=found.length;status.textContent=found.length?L.found.replace('{n}',found.length).replace('{shown}',shown):L.none;}
function run(save=true,push=false){results.replaceChildren();shown=0;submitted=plan(q.value);if(save)remember(push);if(!submitted.length){found=[];more.hidden=true;status.textContent=L.prompt;return;}found=search(submitted,section.value);renderNext();
 if(!found.length){
  const word=suggestion(submitted);
  if(!word)return;
  const button=document.createElement('button');button.type='button';button.className='sr-button sr-correction';
  button.textContent=(en?'Search for: ':'Шукати: ')+word;
  button.addEventListener('click',()=>{q.value=word;run(true,true);q.focus();});
  status.append(' ',button);
 }
}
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
