(()=>{'use strict';
const script=document.currentScript,root=new URL('../',script.src),key='ao-pediatric-l14:'+root.href,allowed=['light','dark','system'];
let memoryTheme=null;const read=()=>{try{return JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{return memoryTheme?{theme:memoryTheme}:{}}};
function apply(mode){if(!allowed.includes(mode))mode='system';document.documentElement.dataset.aoTheme=mode;const dark=mode==='dark'||(mode==='system'&&matchMedia('(prefers-color-scheme:dark)').matches);document.documentElement.style.colorScheme=dark?'dark':'light';document.documentElement.style.backgroundColor=dark?'#111f29':'#f4f8f7';document.querySelectorAll('.sr-theme button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.theme===mode)));}
function set(mode){if(!allowed.includes(mode))return;memoryTheme=mode;const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy&&legacy.value!==mode){legacy.value=mode;legacy.dispatchEvent(new Event('change',{bubbles:true}));}else{try{localStorage.setItem(key,JSON.stringify({...read(),theme:mode}));}catch{}}apply(mode);}
function enhance(){
const routes=window.AO_READER_ROUTES||{};
const uk=document.documentElement.lang!=='en';
for(const a of document.querySelectorAll('main a[href],header a[href]')){
 const u=new URL(a.href,location.href);
 if(!u.href.startsWith(root.href))continue;
 const path=decodeURIComponent(u.pathname.slice(root.pathname.length));
 if(routes[path]&&(uk?!path.endsWith('.uk.html'):path.endsWith('.uk.html'))){
  if(/^(EN\s*·|UA\s*·|English$|Українська$|Англійський каталог|← Англійський каталог)/i.test(a.textContent.trim())){a.dataset.srRedundant='true';continue;}
  const to=new URL(routes[path],root);to.hash=u.hash;to.search=u.search;a.href=to.href;
 }
}

const lang=document.documentElement.lang==='en'?'en':'uk';
const svg=(d)=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+d+'</svg>';
const icons={light:svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>'),dark:svg('<path d="M20 15.2A8.8 8.8 0 0 1 8.8 4 8.9 8.9 0 1 0 20 15.2Z"/>'),system:svg('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>')};
document.querySelectorAll('.sr-theme button').forEach(b=>{if(icons[b.dataset.theme])b.innerHTML=icons[b.dataset.theme];});
const glyphs={expand:svg('<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/>'),shrink:svg('<path d="M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5"/>'),close:svg('<path d="m6 6 12 12M18 6 6 18"/>'),right:svg('<path d="m9 18 6-6-6-6"/>'),left:svg('<path d="m15 18-6-6 6-6"/>'),info:svg('<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>')};
const themeBar=document.querySelector('.sr-theme');
if(themeBar){
 const b=document.createElement('button');b.type='button';b.className='sr-fullscreen sr-icon-button';themeBar.after(b);
 const active=()=>Boolean(document.fullscreenElement||document.webkitFullscreenElement);
 function sync(){const full=active();const enabled=document.fullscreenEnabled??document.webkitFullscreenEnabled;const label=full?(uk?'Вийти з повноекранного режиму':'Exit fullscreen'):enabled?(uk?'Повноекранний режим':'Fullscreen'):(uk?'Відкрити читач окремо':'Open standalone reader');b.innerHTML=full?glyphs.shrink:glyphs.expand;b.setAttribute('aria-label',label);b.title=label;b.setAttribute('aria-pressed',String(full));}
 const status=document.createElement('span');status.className='sr-fullscreen-status';status.hidden=true;status.setAttribute('role','status');themeBar.parentElement.append(status);
 b.addEventListener('click',async()=>{status.hidden=true;try{if(active()){const exit=document.exitFullscreen||document.webkitExitFullscreen;await exit.call(document);}else{const enter=document.documentElement.requestFullscreen||document.documentElement.webkitRequestFullscreen;const enabled=document.fullscreenEnabled??document.webkitFullscreenEnabled;if(!enter||enabled===false){if(window.self!==window.top){window.open(location.href,'_blank','noopener');return;}throw Error('Fullscreen unavailable');}await enter.call(document.documentElement);}}catch{status.textContent=uk?'Повноекранний режим недоступний у цьому браузері.':'Fullscreen is unavailable in this browser.';status.hidden=false;}sync();});
 document.addEventListener('fullscreenchange',sync);document.addEventListener('webkitfullscreenchange',sync);sync();
}
document.querySelectorAll('.sr-quick-close').forEach(b=>{b.classList.add('sr-icon-button');b.innerHTML=glyphs.close;});
const switcher=document.querySelector('.sr-language');
if(switcher){const target=new URL(switcher.href,location.href);document.querySelectorAll('header a,main a,.ao-l14-actions a').forEach(a=>{if(a===switcher)return;const u=new URL(a.href,location.href);const label=a.textContent.trim();if(u.origin===target.origin&&u.pathname===target.pathname||/^(EN\s*[·:—-]?\s*(оригінал|original)?|English|UA|Українська)$/i.test(label))a.dataset.srRedundant='true';});}
const main=document.querySelector('main.article');
if(window.self!==window.top)document.documentElement.classList.add('sr-embedded');
if(main){
 // Preserve every clinically relevant caution. Strip presentation-only editorial labels,
 // not the caution itself. Known provenance/translation labels are nonclinical.
 for(const note of main.querySelectorAll('.editorial-note,.ua-clinical-editorial')){
   const walker=document.createTreeWalker(note,NodeFilter.SHOW_TEXT);const first=walker.nextNode();
   if(first)first.nodeValue=first.nodeValue.replace(/^\s*(Редакційна примітка|Editorial note)\s*:\s*/i,'');
 }
 for(const p of main.querySelectorAll('.ua-clinical-editorial')){
   for(const a of p.querySelectorAll('a')){
     if(/^Переглянути версію \d+\s*[×x]\s*\d+$/i.test(a.textContent.trim()))a.textContent=uk?'Переглянути ілюстрацію':'View illustration';
   }
   for(const n of p.childNodes)if(n.nodeType===3)n.nodeValue=n.nodeValue.replace(/\s*\(той самий шлях джерела AO, інша ширина; оригінальну мініатюру збережено\)\.?/g,'');
 }
}

if(main){
if(lang==='uk'){
main.querySelectorAll('.ua-source-alt,.ao-v82-controls,[class^="ua-graphic-localization-"]').forEach(n=>n.dataset.srRedundant='true');
main.querySelectorAll('.ua-caption,.ua-figcaption').forEach(n=>{const label=n.querySelector('.ua-caption-label');const value=n.textContent.replace(label?.textContent||'','').trim();if(label)label.textContent='Ілюстрація: ';if(/^\d{2}[a-z]?\s*[-/]?\s*[a-z]\s*[-/]?\s*\d+$/i.test(value))n.dataset.srRedundant='true';});
}
main.querySelectorAll('.ao-l14-image-button').forEach(b=>{const image=b.previousElementSibling;if(image?.tagName==='IMG'){image.classList.add('sr-tappable-image');image.addEventListener('click',()=>b.click());}b.textContent=lang==='uk'?'Збільшити':'Zoom';b.insertAdjacentHTML('afterbegin',svg('<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5M10.5 8v5m-2.5-2.5h5"/>'));});
if(document.body.dataset.srOptions==='true'){
main.classList.add('sr-options-main');const articles=[...main.querySelectorAll(':scope > article')];const urls=new Set();
const missing=articles.filter(a=>a.querySelector('[data-source-lacuna="indications"]'));
if(missing.length){
 const note=document.createElement('details');note.className='sr-availability-note';const summary=document.createElement('summary');summary.innerHTML=glyphs.info+(uk?'Доступність показань':'Availability of indications');const message=document.createElement('p');
 message.textContent=missing.length===articles.length?(uk?'Показання в джерелі не наведено. Перелік методик не є рекомендацією для всіх випадків.':'Indications are not provided in the source. Listed methods are not recommendations for every case.'):(uk?'Для деяких методик показання в джерелі не наведено.':'Indications are not provided for some methods.');
 note.append(summary,message);main.prepend(note);
 for(const a of missing){
  const n=a.querySelector('[data-source-lacuna="indications"]');
  if(missing.length===articles.length){n.dataset.srRedundant='true';const h=n.previousElementSibling;if(h?.matches('h3,h4'))h.dataset.srRedundant='true';}
  else n.textContent=uk?'Показання не наведено.':'Indications not provided.';
 }
}

for(const item of articles){
item.classList.add('sr-method-card');
const links=[...item.querySelectorAll('a[data-original-href]')].filter(a=>/^(Відкрити опис методики|Read more|View technique|Treatment technique)/i.test(a.textContent.trim()));
for(const a of links){urls.add(a.href);a.classList.add('sr-method-cta');a.textContent=uk?'Обрати методику':'Choose treatment';}
const ratings=[...item.querySelectorAll('p')].filter(p=>/^(Рівень навичок:|Оснащення:|Skill level:|Equipment:)/i.test(p.textContent.trim()));
if(ratings.length){const d=document.createElement('details');d.className='sr-method-meta';const s=document.createElement('summary');s.textContent=lang==='uk'?'Навички та оснащення':'Skills and equipment';for(const p of ratings)p.textContent=p.textContent.replace(/\s*\(показник джерела\)/g,'');d.append(s,...ratings);item.append(d);}
for(const n of item.querySelectorAll('[data-source-lacuna="indications"]')){n.classList.add('sr-indication-note');}
}
for(const list of main.querySelectorAll(':scope > ul,:scope > ol')){const a=[...list.querySelectorAll('a[href]')];if(a.length>0&&a.every(x=>urls.has(x.href))&&list.querySelectorAll('li').length===a.length){list.dataset.srRedundant='true';const h=list.previousElementSibling;if(h?.matches('h2,h3')&&/^(Методики лікування|Treatment options|Treatment techniques)$/i.test(h.textContent.trim()))h.dataset.srRedundant='true';}}
}
}
if(main){
 const topSections=[...main.children].filter(n=>n.matches('div[data-id],section[data-id]')&&n.querySelector(':scope > h2'));
 if(topSections.length){
  main.classList.add('sr-procedure-main');
  for(const [i,sec] of topSections.entries()){
   sec.classList.add('sr-procedure-section');if(!sec.id)sec.id='sr-procedure-'+(i+1);
   for(const row of [...sec.children].filter(n=>n.tagName==='DIV')){
    const children=[...row.children];if(children.length!==2)continue;
    const text=children[0],fig=children[1];
    if(text.querySelector('p,ul,ol,h3')&&fig.querySelector('img')&&!fig.querySelector('h3'))row.classList.add('sr-clinical-row');
   }
  }
  const nav=document.createElement('nav');nav.className='sr-procedure-nav';nav.setAttribute('aria-label',uk?'Розділи методики':'Procedure sections');
  const label=document.createElement('label');label.textContent=uk?'Розділи методики':'Procedure sections';const select=document.createElement('select');select.setAttribute('aria-label',label.textContent);
  for(const sec of topSections){const o=document.createElement('option');o.value=sec.id;o.textContent=sec.querySelector(':scope > h2').textContent.trim();select.append(o);}
  const jump=(n)=>{const s=topSections[n];if(!s)return;select.selectedIndex=n;s.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'start'});};
  const prev=document.createElement('button'),next=document.createElement('button');prev.type=next.type='button';prev.innerHTML=glyphs.left;next.innerHTML=glyphs.right;prev.classList.add('sr-icon-button');next.classList.add('sr-icon-button');prev.setAttribute('aria-label',uk?'Попередній розділ':'Previous section');next.setAttribute('aria-label',uk?'Наступний розділ':'Next section');
  const state=()=>{prev.disabled=select.selectedIndex===0;next.disabled=select.selectedIndex===topSections.length-1;};
  prev.onclick=()=>{jump(select.selectedIndex-1);state();};next.onclick=()=>{jump(select.selectedIndex+1);state();};select.onchange=()=>{jump(select.selectedIndex);state();};state();
  label.className='sr-only';label.htmlFor='sr-procedure-select';select.id='sr-procedure-select';nav.append(label,prev,select,next);main.before(nav);
  const legacyToc=document.querySelector('.ao-l16-toc');if(legacyToc)legacyToc.dataset.srRedundant='true';
  if('IntersectionObserver'in window){const observer=new IntersectionObserver(entries=>{const hit=entries.filter(e=>e.isIntersecting).sort((a,b)=>a.boundingClientRect.top-b.boundingClientRect.top)[0];if(hit){select.value=hit.target.id;state();}},{rootMargin:'-5% 0px -65% 0px'});topSections.forEach(s=>observer.observe(s));}
 }
 if(!main.querySelector('.ao-l14-image-button')&&window.HTMLDialogElement){
  const dlg=document.createElement('dialog');dlg.className='sr-image-dialog';const close=document.createElement('button');close.type='button';close.textContent=uk?'Закрити':'Close';const large=document.createElement('img'),caption=document.createElement('p');dlg.append(close,large,caption);document.body.append(dlg);close.onclick=()=>dlg.close();let active=null;dlg.addEventListener('close',()=>active?.focus());
  for(const img of main.querySelectorAll('img[src]')){if(img.closest('a,button'))continue;const b=document.createElement('button');b.type='button';b.className='ao-l14-image-button';b.innerHTML=svg('<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5"/>')+(uk?'Переглянути':'View');b.onclick=()=>{active=b;large.src=img.currentSrc||img.src;large.alt=img.alt;caption.textContent=img.alt;dlg.showModal();};img.after(b);}
 }
}
const bar=document.querySelector('.ao-l14-bar');
if(bar&&!bar.querySelector('.sr-toolbar-details')){
const details=document.createElement('details');details.className='sr-toolbar-details';const summary=document.createElement('summary');summary.textContent=lang==='uk'?'Налаштування читання':'Reading tools';details.append(summary);[...bar.children].forEach(n=>details.append(n));bar.append(details);
bar.querySelectorAll('.ao-l14-actions a').forEach(a=>{if(/^(Зміст|Пошук|Contents|Search|EN\s*·)/i.test(a.textContent.trim()))a.dataset.srRedundant='true';});
}
const tabs=document.querySelector('.sr-module-tabs');
if(tabs){
const links=[...tabs.querySelectorAll('a[href^="#"]')],panels=links.map(a=>document.getElementById(a.hash.slice(1))).filter(Boolean);
const langLink=document.querySelector('.sr-language');
function show(id,restore=false){const card=id.startsWith('fracture-')?document.getElementById(id):null;const section=card?.closest('.sr-section');if(section)id=section.id;if(!panels.some(p=>p.id===id))id=panels[0]?.id;panels.forEach(p=>p.hidden=p.id!==id);links.forEach(a=>{if(a.hash==='#'+id)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');});document.querySelectorAll('.sr-card[data-return-target]').forEach(n=>n.removeAttribute('data-return-target'));if(card){card.dataset.returnTarget='true';if(restore)requestAnimationFrame(()=>card.scrollIntoView({block:'center',behavior:'auto'}));}if(langLink){const target=new URL(langLink.href);target.hash=card?.id||id||'';langLink.href=target.href;}}
show(location.hash.slice(1),true);links.forEach(a=>a.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(location.hash!==a.hash)history.pushState(null,'',a.hash);show(a.hash.slice(1));}));addEventListener('hashchange',()=>show(location.hash.slice(1),true));addEventListener('popstate',()=>show(location.hash.slice(1),true));
}
document.documentElement.classList.add('sr-ui-ready');
}
function init(){
const quick=document.querySelector('.sr-quick-panel');let current=null;
const artwork=document.querySelector('.sr-owner-art'),fallback=document.querySelector('[data-map-fallback]');
if(artwork&&fallback){const fail=()=>{document.documentElement.classList.add('sr-art-unavailable');fallback.open=true;};artwork.addEventListener('error',fail,{once:true});if(artwork.complete&&!artwork.naturalWidth)fail();}

const motion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';
function reset(){document.querySelectorAll('.sr-zone').forEach(n=>{n.removeAttribute('aria-current');if(n.hasAttribute('aria-expanded'))n.setAttribute('aria-expanded','false');});document.querySelectorAll('.sr-zone-group').forEach(n=>n.removeAttribute('data-selected'));document.querySelectorAll('[data-leader]').forEach(n=>n.removeAttribute('data-active'));if(quick)quick.hidden=true;document.querySelector('.sr-owner-atlas')?.classList.remove('sr-selection-open');}
document.querySelectorAll('.sr-zone').forEach(a=>a.addEventListener('click',e=>{
const target=document.getElementById('zone-'+a.dataset.zone);if(!target)return;
if(quick&&a.classList.contains('sr-owner-zone')){e.preventDefault();const again=current===a&&!quick.hidden;reset();if(again){current=null;return;}current=a;
a.setAttribute('aria-current','location');a.setAttribute('aria-expanded','true');target.setAttribute('data-selected','true');document.querySelector('[data-leader="'+a.dataset.zone+'"]')?.setAttribute('data-active','true');
const heading=quick.querySelector('h2'),links=quick.querySelector('.sr-quick-links');heading.textContent=target.querySelector('h2').textContent;links.replaceChildren(...[...target.querySelectorAll('.sr-region')].map(n=>{const link=n.cloneNode(true);link.className='sr-quick-link';const arrow=link.querySelector('span[aria-hidden]');if(arrow)arrow.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>';return link;}));
quick.hidden=false;const atlas=document.querySelector('.sr-owner-atlas');atlas?.classList.add('sr-selection-open');positionPanel();heading.focus({preventScroll:true});if(window.self!==window.top&&quick.getBoundingClientRect().bottom>innerHeight)quick.scrollIntoView({behavior:motion(),block:'nearest'});
}else{reset();a.setAttribute('aria-current','location');target.setAttribute('data-selected','true');target.tabIndex=-1;target.focus({preventScroll:true});}
}));
function positionPanel(){if(!quick||quick.hidden||!current)return;const atlas=quick.closest('.sr-owner-atlas');if(!atlas)return;const r=atlas.getBoundingClientRect(),a=current.getBoundingClientRect();const top=Math.max(8,Math.min(r.height-quick.offsetHeight-8,a.top-r.top));quick.style.setProperty('--sr-panel-top',top+'px');}
addEventListener('resize',positionPanel);
document.addEventListener('pointerdown',e=>{if(quick&&!quick.hidden&&!quick.contains(e.target)&&!e.target.closest('.sr-zone')){reset();current=null;}});
quick?.querySelector('.sr-quick-close')?.addEventListener('click',()=>{reset();current?.focus({preventScroll:true});current=null;});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&quick&&!quick.hidden){reset();current?.focus({preventScroll:true});current=null;}});
enhance();apply(read().theme||'system');document.querySelectorAll('.sr-theme button').forEach(b=>b.addEventListener('click',()=>set(b.dataset.theme)));const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy){legacy.addEventListener('change',()=>apply(legacy.value));legacy.closest('label').hidden=true;}addEventListener('storage',e=>{if(e.key===key)apply(read().theme||'system');});addEventListener('pageshow',()=>apply(read().theme||'system'));matchMedia('(prefers-color-scheme:dark)').addEventListener('change',()=>{if(read().theme==='system')apply('system');});}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();