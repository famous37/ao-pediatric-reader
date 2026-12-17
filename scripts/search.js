(async()=>{'use strict';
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
// Keep offsets exact for NFKC expansions (№/…/ﬁ) without allocating two
// full per-character arrays for a 20,000-character article just to show a snippet.
function sourceStart(text,offset){
 if(offset===0&&!/^\s/.test(text))return 0;
 if(!/\p{M}|[\u{10000}-\u{10ffff}]/u.test(text)){
  let p=Math.min(offset,text.length);
  for(let n=0;n<4;n++){
   const len=fold(text.slice(0,p)).replace(/\s+/g,' ').trimStart().length;
   if(len===offset&&p<text.length&&!/\s/.test(text[p]))return p;
   const next=p+offset-len;
   if(next===p||next<0||next>text.length)break;
   p=next;
  }
 }
 // A query beginning inside a compatibility expansion must still map
 // to the beginning of the source character, not a later position.
 return mappedText(text).starts[offset]??0;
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
function position(hay,word,start=0,boundary=true,whole=false){
 let i=hay.indexOf(word,start);
 if(!boundary)return i;
 while(i>=0){
  if(!letter(hay[i-1])&&((!whole&&!exact.has(word))||!letter(hay[i+word.length])))return i;
  i=hay.indexOf(word,i+1);
 }
 return -1;
}
function plan(raw){
 // Preserve classification codes and Latin names; no phonetic rewriting of identifiers.
 const tokens=norm(raw.slice(0,300).replace(/(?:пулюївськ|рент[гґ]енівськ)(?:ий|ого|ому|і|их|ими)\s+знім(?:ок|ка|ку|ки|ків|ках|ками)(?!\p{L})/giu,'рентгенограма').replace(/\b[xX]\s+rays?\b/gi,'X-ray').replace(/\bSalter\s+Harris\b/gi,'Salter-Harris')).split(' ').filter(Boolean);
 // Keep name particles with their headword. Short free substrings such as
 // "le" + "fort" must not match unrelated words like "leg" + "comfort".
 const parts=[];
 for(let i=0;i<tokens.length;i++){
  const word=tokens[i];
  if(/^(le|de|von|van|del|du)$/.test(word)&&/^[a-z]{3,}$/.test(tokens[i+1]||'')){
   parts.push(word+' '+tokens[++i]);continue;
  }
  if(!parts.includes(word))parts.push(word);
 }
 return parts.filter((word,i)=>!(word==='os'&&['femoris','humeri','tibiae','fibulae','radii','ulnae'].includes(parts[i+1])))
 .map((word,i)=>{
  const name=/^(le|de|von|van|del|du)[ -][a-z]{3,}$/.test(word);
  const grade=i>0&&/^(i{1,3}|iv|v|vi{1,3}|ix|x)$/.test(word);
  const choices=aliases.get(word)||(name?[word.replace('-',' '),word.replace(' ','-')]:[word]);
  return {word,boundary:aliases.has(word)||name||grade,whole:name||grade,choices,hasPhrase:choices.some(x=>x.includes(' '))};
 });
}
function locate(hay,part){
 let best=-1;
 for(const choice of part.choices){
  const index=position(hay,choice,0,part.boundary,part.whole);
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
// Keep the region, language and typed query consistent before the first network await.
function fillFilters(rows){
 if(!rows||section.options.length>1)return;
 const used=new Set(rows);
 for(const [slug,label] of [...config.regions,['general',config.general]]){if(!used.has(slug))continue;const o=document.createElement('option');o.value=slug;o.textContent=label;section.append(o);}
 const desired=new URLSearchParams(location.search).get('section');
 if(desired&&used.has(desired))section.value=desired;
}
if(lang)lang.value=en?'en':'uk';
if(Array.isArray(window.AO_SEARCH_META))fillFilters(window.AO_SEARCH_META.map(r=>r[0]));
// Store repeated sentences once, column by column. Joining on the exact
// delimiter recovers each unmodified text, including bilingual title pairs.
let foldedText;
function unpack(columns){
 const count=window.AO_SEARCH_META?.length;
 if(!count||!Array.isArray(columns)||columns.length!==7)throw Error('columns');
 const rows=Array.from({length:count},()=>[]),normalized=[];
 columns.forEach(([pool,refs],field)=>{
  if(!Array.isArray(pool)||!Array.isArray(refs)||refs.length!==count||pool.some(s=>typeof s!=='string'))throw Error('pool');
  const body=field>=5;
  const words=body?pool.map(norm):null;
  if(body)normalized.push([]);
  refs.forEach((ids,row)=>{
   if(!Array.isArray(ids)||!ids.length||ids.some(i=>!Number.isInteger(i)||i<0||i>=pool.length))throw Error('id');
   rows[row][field]=ids.map(i=>pool[i]).join(' ');
   if(body)normalized[field-5].push(ids.map(i=>words[i]).join(' '));
  });
 });
 foldedText=normalized;
 return rows;
}
// The compact transport is optional. Old cached pages still provide AO_FULLTEXT.
// Read only the exact first-party asset chosen by this generated shell.
async function fetchIndex(){
 const path=config.packedIndex;
 const ok=data=>Array.isArray(data)&&data.length===window.AO_SEARCH_META?.length&&
  data.every(row=>Array.isArray(row)&&row.length===7&&row.every(s=>typeof s==='string')&&
   row.slice(0,2).every(p=>/^(pages|supplement)\/[a-zA-Z0-9_./-]+\.html$/.test(p)&&!p.includes('..')));
 if(!/^navigation\/fulltext\.[a-f0-9]{16}\.bin$/.test(path||'')||root.origin!==location.origin)return;
 if(typeof globalThis.DecompressionStream==='function'&&globalThis.ReadableStream?.prototype?.pipeThrough&&
    globalThis.Response?.prototype?.arrayBuffer&&/^https?:$/.test(location.protocol)){
  const controller=typeof AbortController==='function'?new AbortController():null;
  const deadline=controller?setTimeout(()=>controller.abort(),45000):null;
  try{
   const response=await fetch(new URL(path,root),{credentials:'same-origin',redirect:'error',signal:controller?.signal});
   if(response.ok&&response.body){
    // CDN compression may already have been decoded. Never download another
    // copy after a full response, even if it did not pass validation.
    const bytes=new Uint8Array(await response.arrayBuffer());
    let data=new Response(bytes);
    if(bytes[0]===31&&bytes[1]===139)data=new Response(data.body.pipeThrough(new DecompressionStream('gzip')));
    const rows=unpack(await data.json());
    if(ok(rows))window.AO_FULLTEXT=rows;
    return;
   }
   if(response.status!==404)return;
  }catch{return;}finally{clearTimeout(deadline);}
  // A cached shell may be missing its binary; allow one legacy request after a 404.
 }
 await new Promise(resolve=>{
  const script=document.createElement('script');
  script.src=new URL('ua/fulltext-data.js?v='+path.split('.')[1],root).href;
  script.onload=script.onerror=()=>resolve();document.head.append(script);
 });
 if(!ok(window.AO_FULLTEXT))window.AO_FULLTEXT=null;
}
if(!Array.isArray(window.AO_FULLTEXT)&&config.packedIndex){
 const pending=new URLSearchParams(location.search);
 q.value=(pending.get('q')||'').slice(0,300);
 for(const c of form.elements)c.disabled=true;
 if(q.value)results.setAttribute('aria-busy','true');
 status.textContent=en?'Loading search…':'Завантаження пошуку…';
 await fetchIndex();
 results.removeAttribute('aria-busy');
 for(const c of form.elements)c.disabled=false;
}
if(!Array.isArray(window.AO_FULLTEXT)){status.textContent=L.unavailable;return;}
// Row: [ukPath, enPath, section, ukTitle, enTitle, ukText, enText]
const meta=Array.isArray(window.AO_SEARCH_META)&&window.AO_SEARCH_META.length===window.AO_FULLTEXT.length?window.AO_SEARCH_META:null;
const index=window.AO_FULLTEXT.map((r,i)=>{
 const path=en?r[1]:r[0],m=meta&&meta[i],title=m?(en?m[2]:m[1]):(en?r[4]:r[3]);
 const region=m?m[0]:regionOf(r[0]);
 return {i,path,region,title,text:en?r[6]:r[5],titleHay:norm(title+' '+(en?r[4]:r[3])),
  tags:norm((labelOf[region]||'')+' '+(en?'':r[2])),bodyHay:foldedText?foldedText[en?1:0][i]:null,pairHay:null};
});
fillFilters(index.map(x=>x.region));
function contains(hay,part){
 for(const choice of part.choices)if(position(hay,choice,0,part.boundary,part.whole)>=0)return true;
 return false;
}
function score(x,parts){
 let n=0;
 for(const part of parts){
  if(contains(x.titleHay,part)){n+=12;continue;}
  if(contains(x.tags,part)){n+=4;continue;}
  if(x.bodyHay===null)x.bodyHay=norm(x.text);
  if(contains(x.bodyHay,part)){n+=3;continue;}
  // Search the exact bilingual counterpart without displaying a second article,
  // foreign metadata or fragments from another anatomical site.
  if(!part.boundary&&!(en?/[а-яіїєґ]/i:/[a-z]/i).test(part.word))return -1;
  const r=window.AO_FULLTEXT[x.i];
  if(foldedText&&!part.hasPhrase){
   if(!contains(foldedText[en?0:1][x.i],part)&&!contains(norm(en?r[3]:r[4]),part))return -1;
  }else{
   if(x.pairHay===null)x.pairHay=norm((en?r[3]:r[4])+' '+(en?r[5]:r[6]));
   if(!contains(x.pairHay,part))return -1;
  }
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
 if(Number.isFinite(first)&&(hay.length!==text.length||/\p{M}|\s\s|^\s|\s$/u.test(text)))first=sourceStart(text,first);
 const start=Math.max(0,(Number.isFinite(first)?first:0)-70),end=Math.min(text.length,start+240);
 return {before:start>0,after:end<text.length,body:text.slice(start,end).trim()};
}
function highlight(node,text,parts){
 const normalized=norm(text),exactOffsets=normalized.length===text.length&&!/[\p{M}\u{10000}-\u{10ffff}]|^\s|\s$|\s\s/u.test(text)&&text.normalize('NFKC')===text;
 const map=exactOffsets?{value:normalized}:mappedText(text),marks=[];
 for(const part of parts)for(const word of part.choices){
  if(word.length<2)continue;
  let i=position(map.value,word,0,part.boundary,part.whole);
  while(i>=0){
   // Highlight the whole inflected spelling for a dictionary stem.
   let end=i+word.length;
   if(part.boundary)while(letter(map.value[end]))end++;
   marks.push(exactOffsets?[i,end]:[map.starts[i],map.ends[end-1]]);i=position(map.value,word,end,part.boundary,part.whole);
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
function renderNext(){const frag=document.createDocumentFragment();for(const x of found.slice(shown,shown+PAGE)){const el=document.createElement('article'),meta=document.createElement('small'),h=document.createElement('h2'),a=document.createElement('a'),p=document.createElement('p');el.className='search-result';meta.textContent=labelOf[x.region]||'';a.href=new URL(x.path,root).href;a.lang=en?'en':'uk';highlight(a,x.title,submitted);h.append(a);p.lang=a.lang;const excerpt=snippet(x,submitted);if(excerpt.before)p.append('…');highlight(p,excerpt.body,submitted);if(excerpt.after)p.append('…');el.append(meta,h,p);frag.append(el);}results.append(frag);shown=Math.min(found.length,shown+PAGE);more.hidden=shown>=found.length;status.textContent=found.length?L.found.replace('{n}',found.length).replace('{shown}',shown):L.none;}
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
