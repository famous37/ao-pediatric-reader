(()=>{'use strict';
const script=document.currentScript,root=new URL('../',script.src),key='ao-pediatric-l14:'+root.href,allowed=['light','dark'];
// A malformed legacy link must not interrupt initialization of the reader.
function safeURL(value,base=location.href){try{return new URL(value,base);}catch{return null;}}
function readerPath(url){
 if(!url||url.origin!==root.origin||!url.pathname.startsWith(root.pathname))return null;
 try{return decodeURIComponent(url.pathname.slice(root.pathname.length));}catch{return null;}
}
// Bounded background work; a failing asset never blocks the remaining queue.
function matchingParent(raw,from){
 if(!from||!Array.isArray(raw))return null;
 return raw.find(p=>p&&p.option===from&&typeof p.definition==='string'&&typeof p.diagnosis==='string')||null;
}
function assetQueue(limit){
 let running=0;const waiting=[];
 function pump(){
  while(running<limit&&waiting.length){
   const {job,resolve,reject}=waiting.shift();running++;
   Promise.resolve().then(job).then(resolve,reject).finally(()=>{running--;pump();});
  }
 }
 return job=>new Promise((resolve,reject)=>{waiting.push({job,resolve,reject});pump();});
}
const REGIONS=new Set(['proximal-humerus','humeral-shaft','distal-humerus','proximal-forearm','forearm-shaft','distal-forearm','proximal-femur','femoral-shaft','distal-femur','proximal-tibia','tibial-shaft','distal-tibia-fibula']);
const themeKey='ao-pediatric-theme:'+root.href,modelKey='ao-pediatric-model:'+root.href,positionKey='ao-pediatric-fullscreen-position:'+root.href;
function readingPosition(w){
 const y=Math.max(0,w.scrollY||0),doc=w.document;
 const anchors=[...doc.querySelectorAll('.sr-procedure-section[id],main .sr-section[id],main h2[id],main h3[id]')].filter(e=>e.getClientRects().length);
 const before=anchors.filter(e=>e.getBoundingClientRect().top<=0).sort((a,b)=>b.getBoundingClientRect().top-a.getBoundingClientRect().top)[0];
 return {y,id:before?.id||'',offset:before?-before.getBoundingClientRect().top:0};
}
function restoreReadingPosition(w,p){
 if(!p||!Number.isFinite(p.y))return;
 const anchor=p.id&&w.document.getElementById(p.id),offset=Number.isFinite(p.offset)?p.offset:0;
 const target=anchor&&anchor.getClientRects().length?w.scrollY+anchor.getBoundingClientRect().top+offset:p.y;
 w.scrollTo({top:Math.max(0,target),behavior:'instant'});
 w.document.dispatchEvent(new w.Event('sr-restore-position'));
}
function consumeReadingPosition(){
 let value;try{
  value=JSON.parse(sessionStorage.getItem(positionKey)||'null');
  if(!value)return;
  if(!value.position||!Number.isFinite(value.position.y)||!Number.isFinite(value.at)||Date.now()-value.at>30000||value.at>Date.now()+1000){sessionStorage.removeItem(positionKey);return;}
  if(value.url!==location.href)return;
  sessionStorage.removeItem(positionKey);
 }catch{return;}
 requestAnimationFrame(()=>requestAnimationFrame(()=>restoreReadingPosition(window,value.position)));
}
function preference(k){
 const choices=k===themeKey?['light','dark']:k===modelKey?['boy','girl']:null;
 const valid=v=>v&&(!choices||choices.includes(v));
 try{const v=localStorage.getItem(k);if(valid(v))return v;}catch{}
 try{const v=sessionStorage.getItem(k);if(valid(v))return v;}catch{}
 return null;
}
function rememberPreference(k,v){try{localStorage.setItem(k,v);}catch{}try{sessionStorage.setItem(k,v);}catch{}}
let memoryTheme=null;const read=()=>{let data={};try{data=JSON.parse(localStorage.getItem(key)||'{}')||{};}catch{}const pref=preference(themeKey)||memoryTheme||document.documentElement.dataset.aoTheme;return {...data,theme:pref==='dark'?'dark':'light'};};
function apply(mode){
 if(!allowed.includes(mode))mode='light';
 const h=document.documentElement,bg=mode==='dark'?'#111f29':'#f4f8f7';
 if(h.dataset.aoTheme!==mode)h.dataset.aoTheme=mode;
 const scheme=mode==='light'?'only light':'dark';if(h.style.colorScheme!==scheme)h.style.colorScheme=scheme;
 h.style.backgroundColor=bg;
 for(const [name,value] of [['color-scheme',mode],['theme-color',bg]]){
  const meta=document.querySelector('meta[name="'+name+'"]');if(meta&&meta.content!==value)meta.content=value;
 }
 document.querySelectorAll('.sr-theme button').forEach(b=>{const value=String(b.dataset.theme===mode);if(b.getAttribute('aria-pressed')!==value)b.setAttribute('aria-pressed',value);});
}
function set(mode){if(!allowed.includes(mode))return;memoryTheme=mode;rememberPreference(themeKey,mode);const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy&&legacy.value!==mode){legacy.value=mode;legacy.dispatchEvent(new Event('change',{bubbles:true}));}try{localStorage.setItem(key,JSON.stringify({...read(),theme:mode}));}catch{}apply(mode);}
apply(read().theme);
function enhance(){
const routes=window.AO_READER_ROUTES||{};
const uk=document.documentElement.lang!=='en';
for(const a of document.querySelectorAll('main a[href],header a[href]')){
 const u=safeURL(a.href),path=readerPath(u);
 if(path===null)continue;
 // R43: the archived card catalogues are superseded by the regional fracture pages.
 const catalog=path.match(/^catalog\/([a-z-]+?)(?:\.uk)?\.html$/);
 if(catalog&&REGIONS.has(catalog[1])){const to=new URL('navigation/'+(uk?'uk':'en')+'/'+catalog[1]+'.html',root);to.hash=u.hash;a.href=to.href;continue;}
 if(routes[path]&&(uk?!path.endsWith('.uk.html'):path.endsWith('.uk.html'))){
  if(/^(EN\s*·|UA\s*·|English$|Українська$|Англійський каталог|← Англійський каталог)/i.test(a.textContent.trim())){a.dataset.srRedundant='true';continue;}
  const to=new URL(routes[path],root);to.hash=u.hash;to.search=u.search;
  const parent=u.searchParams.get('sr-from');
  if(parent){if(routes[parent])to.searchParams.set('sr-from',routes[parent]);else to.searchParams.delete('sr-from');}
  a.href=to.href;
 }
}

const lang=document.documentElement.lang==='en'?'en':'uk';
// R35: an accessible route directly to the actual reading content.
const mainLandmark=document.querySelector('main');
const topBar=document.querySelector('.sr-top');
const compactReading=Boolean(topBar&&document.body.hasAttribute('data-sr-stage')&&document.documentElement.classList.contains('sr-fullscreen-child'));
if(compactReading)document.documentElement.classList.add('sr-compact-reading');
if(mainLandmark&&topBar){
 if(!mainLandmark.id)mainLandmark.id='sr-reading-content';
 const skip=document.createElement('a');skip.className='sr-skip-link';skip.href='#'+mainLandmark.id;skip.textContent=uk?'До основного вмісту':'Skip to content';
 skip.addEventListener('click',e=>{e.preventDefault();document.dispatchEvent(new Event('sr-keep-navigation'));mainLandmark.tabIndex=-1;mainLandmark.focus({preventScroll:true});mainLandmark.scrollIntoView({block:'start',behavior:'auto'});});
 document.querySelectorAll('.ao-l16-skip').forEach(a=>{a.hidden=true;a.tabIndex=-1;});topBar.before(skip);
 const current=new URL(location.href);
 for(const link of topBar.querySelectorAll('nav a:not(.sr-language)')){
  const url=new URL(link.href);
  if(url.pathname===current.pathname||url.pathname.endsWith('/index.html')&&url.pathname.slice(0,-10)===current.pathname)link.setAttribute('aria-current','page');
 }
 const language=topBar.querySelector('.sr-language');if(language){language.setAttribute('aria-label',uk?'Перейти до англійської версії':'Switch to Ukrainian');language.hreflang=uk?'en':'uk';language.lang=uk?'en':'uk';}
}
// R45: global navigation and an independently accessible clinical return.
if(topBar){
 const h=document.documentElement;
 const context=document.createElement('div');context.className='sr-scroll-context';context.hidden=true;
 context.setAttribute('role','navigation');context.setAttribute('aria-label',uk?'Навігація розділом':'Section navigation');
 const back=document.createElement('a');back.className='sr-scroll-back';back.hidden=true;
 back.textContent=uk?'Назад':'Back';context.append(back);
 const contextLinks=document.createElement('div');contextLinks.className='sr-scroll-links';context.append(contextLinks);
 const up=document.createElement('button');up.type='button';up.className='sr-scroll-start';
 up.setAttribute('aria-label',uk?'На початок сторінки':'Back to top');up.title=up.getAttribute('aria-label');
 up.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 7-7 7 7M12 5v14"/></svg><span>'+(uk?'На початок':'To top')+'</span>';
 up.addEventListener('click',()=>{show(true);topBar.querySelector('.sr-brand')?.focus({preventScroll:true});window.scrollTo({top:0,behavior:'instant'});});context.append(up);topBar.append(context);
 const backOrigin=()=>document.querySelector('.sr-article-nav .sr-back[href],main .sr-nav-row .sr-back[href]');
 const origins=()=>[...document.querySelectorAll('.sr-steps a[href],.sr-article-tabs a[href],.sr-module-tabs a[href],.sr-path-context a[href]')].filter(a=>!topBar.contains(a)&&!a.closest('[hidden],[data-sr-redundant]'));
 let signature='',previous=Math.max(0,scrollY),direction=0,distance=0,queued=false,visible=true,holdUntil=0,lastClearance='',lastProcedure='';
 const labelOf=a=>a.querySelector('.sr-step-label')?.textContent.trim()||a.textContent.trim();
 function contextualKey(value){if(!value)return '';const u=safeURL(value);if(!u)return value;u.searchParams.delete('sr-from');return u.href;}
 function syncLinks(){
  const parent=backOrigin(),links=origins();
  back.hidden=!parent;if(parent)back.href=parent.href;else back.removeAttribute('href');
  // Deduplicate by actual target; preserve the most descriptive active route.
  const unique=new Map();
  for(const source of links){
   const label=labelOf(source),current=source.getAttribute('aria-current');
   if(!label||!source.href||contextualKey(source.href)===contextualKey(parent?.href))continue;
   const key=contextualKey(source.href),old=unique.get(key);
   if(!old||current&&current!=='false'||source.closest('.sr-article-tabs')&&!old.current)unique.set(key,{source,label,current});
  }
  const entries=[...unique.values()];
  const next=JSON.stringify(entries.map(x=>[x.source.href,x.label,x.current]));
  if(next===signature)return;signature=next;
  const focused=contextLinks.contains(document.activeElement)?document.activeElement.href:null,offset=contextLinks.scrollLeft;
  contextLinks.replaceChildren();
  for(const {source,label,current} of entries){
   const a=document.createElement('a');a.href=source.href;a.textContent=label;
   if(current&&current!=='false')a.setAttribute('aria-current',current);
   a.addEventListener('click',e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0)return;
    // Delegate in-page tabs to the actual control, not a parallel router.
    if(source.closest('.sr-module-tabs')){
     e.preventDefault();holdUntil=performance.now()+1000;source.click();syncLinks();measure();
     const section=document.getElementById(source.hash.slice(1));
     if(section)requestAnimationFrame(()=>{section.scrollIntoView({block:'start',behavior:'instant'});});
    }
   });contextLinks.append(a);
  }
  contextLinks.scrollLeft=offset;
  if(focused){const replacement=[...contextLinks.children].find(a=>a.href===focused);(replacement||up).focus({preventScroll:true});}
  const active=contextLinks.querySelector('[aria-current]');
  if(active&&!focused){const l=active.offsetLeft,r=l+active.offsetWidth;if(l<contextLinks.scrollLeft)contextLinks.scrollLeft=l;else if(r>contextLinks.scrollLeft+contextLinks.clientWidth)contextLinks.scrollLeft=r-contextLinks.clientWidth;}
 }
 function measure(){
  const height=visible?topBar.offsetHeight+(context.hidden?0:context.offsetHeight):0;
  const procedure=document.querySelector('.sr-procedure-nav');
  const clearance=height+'px',proc=procedure?procedure.offsetHeight+12+'px':'0px';
  if(clearance!==lastClearance){lastClearance=clearance;h.style.setProperty('--sr-sticky-clearance',clearance);}
  if(proc!==lastProcedure){lastProcedure=proc;h.style.setProperty('--sr-procedure-clearance',proc);}
 }
 function show(value){
  // The fullscreen host owns inert state while its iframe is open.
  if(h.classList.contains('sr-reader-expanded'))return;
  visible=value;topBar.classList.toggle('sr-nav-away',!value);if(!value){const menu=topBar.querySelector('.sr-reading-menu');if(menu)menu.open=false;}
  topBar.inert=!value;updateContext();measure();
 }
 // When a short landscape viewport opens a step, leave room for its heading.
 // Scrolling up still restores the contextual row as usual.
 let stepHoldUntil=0;
 function updateContext(){
  if(compactReading||performance.now()<stepHoldUntil){context.hidden=true;return;}
  const enable=visible&&Math.max(0,scrollY)>topBar.offsetHeight+32;
  if(enable){const wasHidden=context.hidden;context.hidden=false;if(wasHidden)syncLinks();}
  else{if(context.contains(document.activeElement))topBar.querySelector('.sr-brand')?.focus({preventScroll:true});context.hidden=true;}
 }
 function tick(){
  queued=false;const y=Math.max(0,scrollY),delta=y-previous;previous=y;
  if(h.classList.contains('sr-reader-expanded')||document.querySelector('.sr-gallery[open],.ao-l14-dialog[open]')||window.visualViewport?.scale>1.05){direction=distance=0;return;}
  if(y<=12){direction=distance=0;show(true);return;}
  if(performance.now()<holdUntil){show(true);return;}
  if(Math.abs(delta)<1)return;
  const sign=Math.sign(delta);if(sign!==direction){direction=sign;distance=0;}distance+=Math.abs(delta);
  const keyboardFocus=topBar.contains(document.activeElement)&&document.activeElement.matches(':focus-visible');
  if(direction<0&&distance>=12)show(true);
  else if(direction>0&&distance>=24&&y>topBar.offsetHeight&&!keyboardFocus)show(false);
  else{updateContext();measure();}
 }
 addEventListener('scroll',()=>{if(!queued){queued=true;requestAnimationFrame(tick);}},{passive:true});
 addEventListener('resize',()=>{updateContext();measure();},{passive:true});
 addEventListener('pageshow',()=>{previous=Math.max(0,scrollY);direction=distance=0;show(true);if(!context.hidden)syncLinks();});
 const routeChanged=()=>{if(visible){updateContext();if(!context.hidden)syncLinks();measure();}};
 addEventListener('hashchange',routeChanged);addEventListener('popstate',routeChanged);document.addEventListener('sr-route-change',routeChanged);document.addEventListener('sr-restore-position',()=>{previous=Math.max(0,scrollY);direction=distance=0;holdUntil=performance.now()+450;show(true);});
 document.addEventListener('sr-keep-navigation',e=>{
  holdUntil=performance.now()+1000;
  stepHoldUntil=e.detail?.procedure&&matchMedia('(max-height: 420px) and (orientation: landscape)').matches?holdUntil:0;
  show(true);
  // A procedure jump can start above the threshold for the contextual links.
  // Measure the layer that will be present at the destination before scrolling.
  if(e.detail?.procedure&&!compactReading&&!stepHoldUntil&&context.hidden){
   context.hidden=false;syncLinks();measure();
  }
 });
 document.addEventListener('keydown',e=>{if(!document.querySelector('dialog[open]')&&(e.key==='Tab'||e.key==='Home'||e.key==='Escape'))show(true);});
 if(typeof ResizeObserver==='function'){const observer=new ResizeObserver(measure);observer.observe(topBar);observer.observe(context);document.addEventListener('sr-route-change',()=>{const p=document.querySelector('.sr-procedure-nav');if(p)observer.observe(p);});}
 show(true);
}
const svg=(d)=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+d+'</svg>';
const icons={light:svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>'),dark:svg('<path d="M20 15.2A8.8 8.8 0 0 1 8.8 4 8.9 8.9 0 1 0 20 15.2Z"/>'),system:svg('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>')};
document.querySelectorAll('.sr-theme button[data-theme="system"]').forEach(b=>b.remove());
document.querySelectorAll('.sr-theme button').forEach(b=>{if(icons[b.dataset.theme])b.innerHTML=icons[b.dataset.theme];});
const glyphs={expand:svg('<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/>'),shrink:svg('<path d="M3 8h5V3m13 5h-5V3M8 21v-5H3m13 5v-5h5"/>'),close:svg('<path d="m6 6 12 12M18 6 6 18"/>'),right:svg('<path d="m9 18 6-6-6-6"/>'),left:svg('<path d="m15 18-6-6 6-6"/>'),info:svg('<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>')};
const themeBar=document.querySelector('.sr-theme');
if(themeBar){
 const b=document.createElement('button');b.type='button';b.className='sr-fullscreen sr-icon-button';themeBar.after(b);
 const isChild=()=>{try{return window.parent!==window&&window.parent.document.querySelector('iframe.sr-fullscreen-frame')?.contentWindow===window;}catch{return false;}};
 if(isChild())document.documentElement.classList.add('sr-fullscreen-child');
 let host=null,frame=null,entered=false,closing=false,previousPosition=null,readyFrame=null;
 const vv=window.visualViewport;
 function fitReader(){
  if(!host)return;
  const full=(document.fullscreenElement||document.webkitFullscreenElement)===host;
  // Native fullscreen uses the actual fullscreen containing block, not legacy 100vh.
  // In fallback mode use the visual viewport, including browser toolbar changes.
  if(full||!vv||Math.abs(vv.scale-1)>.01){for(const k of ['width','height','top','left'])host.style.removeProperty(k);return;}
  host.style.width=vv.width+'px';host.style.height=vv.height+'px';
  host.style.top=vv.offsetTop+'px';host.style.left=vv.offsetLeft+'px';
 }
 addEventListener('resize',fitReader,{passive:true});
 vv?.addEventListener('resize',fitReader,{passive:true});
 vv?.addEventListener('scroll',fitReader,{passive:true});
 const active=()=>Boolean(host||isChild());
 function sync(){const full=active(),label=full?(uk?'Вийти з повноекранного режиму':'Exit fullscreen'):(uk?'Повноекранний режим':'Fullscreen');b.innerHTML=full?glyphs.shrink:glyphs.expand;b.setAttribute('aria-label',label);b.title=label;b.setAttribute('aria-pressed',String(full));}
 const status=document.createElement('span');status.className='sr-fullscreen-status';status.hidden=true;status.setAttribute('role','status');themeBar.parentElement.append(status);
 const native=()=>document.fullscreenElement||document.webkitFullscreenElement;
 function closeReader(){if(!host||closing)return;closing=true;let url=location.href,position=previousPosition;try{const child=frame.contentWindow,next=safeURL(child.location.href);if(readerPath(next)!==null&&child.document.documentElement.classList.contains('sr-ui-ready')){url=next.href;if(readyFrame===frame||url!==location.href)position=readingPosition(child);}}catch{}
  const old=host;host=null;frame=null;readyFrame=null;old.remove();document.documentElement.classList.remove('sr-reader-expanded');for(const n of document.querySelectorAll('[data-sr-fullscreen-inert]')){n.inert=false;n.removeAttribute('data-sr-fullscreen-inert');}
  const exit=document.exitFullscreen||document.webkitExitFullscreen;if(native()&&exit)Promise.resolve(exit.call(document)).catch(()=>{});
  entered=false;closing=false;sync();if(url!==location.href){try{sessionStorage.setItem(positionKey,JSON.stringify({url,position,at:Date.now()}));}catch{}location.assign(url);}else{restoreReadingPosition(window,position);b.focus({preventScroll:true});}
 }
 function nativeChange(){if(native()===host&&host)entered=true;else if(entered&&host&&!native())closeReader();fitReader();sync();}
 addEventListener('message',e=>{if(host&&e.origin===location.origin&&e.source===frame?.contentWindow&&e.data==='sr-exit-fullscreen')closeReader();});
 document.addEventListener('fullscreenchange',nativeChange);document.addEventListener('webkitfullscreenchange',nativeChange);
 b.addEventListener('click',async()=>{status.hidden=true;if(isChild()){window.parent.postMessage('sr-exit-fullscreen',location.origin);return;}if(host){closeReader();return;}
  previousPosition=readingPosition(window);host=document.createElement('div');host.className='sr-fullscreen-host';host.dataset.srLoading='true';host.setAttribute('aria-busy','true');frame=document.createElement('iframe');frame.className='sr-fullscreen-frame';frame.title=uk?'Повноекранний читач':'Fullscreen reader';frame.allow='fullscreen';frame.allowFullscreen=true;const initialUrl=location.href,openingFrame=frame,openingPosition=previousPosition;function onInitialLoad(){try{const child=openingFrame.contentWindow;if(frame!==openingFrame||!child||child.location.href!==initialUrl)return;openingFrame.removeEventListener('load',onInitialLoad);child.requestAnimationFrame(()=>child.requestAnimationFrame(()=>{if(frame!==openingFrame||child.location.href!==initialUrl)return;restoreReadingPosition(child,openingPosition);readyFrame=openingFrame;}));}catch{}}frame.addEventListener('load',onInitialLoad);const loadingHost=host;frame.addEventListener('load',()=>{try{if(readerPath(safeURL(openingFrame.contentWindow.location.href))!==null){delete loadingHost.dataset.srLoading;loadingHost.removeAttribute('aria-busy');}}catch{delete loadingHost.dataset.srLoading;loadingHost.removeAttribute('aria-busy');}});frame.src=initialUrl;host.append(frame);document.body.append(host);
  for(const n of [...document.body.children])if(n!==host&&!n.inert&&!n.matches('script,style,link')){n.inert=true;n.dataset.srFullscreenInert='true';}
  document.documentElement.classList.add('sr-reader-expanded');fitReader();sync();
  const enter=host.requestFullscreen||host.webkitRequestFullscreen;try{if(enter&&(document.fullscreenEnabled??document.webkitFullscreenEnabled)!==false){await enter.call(host,{navigationUI:'hide'});entered=Boolean(native());fitReader();}}catch{/* Expanded iframe remains usable if native fullscreen is denied. */}
  fitReader();frame?.focus();
 });sync();
 if(compactReading){
  const inner=themeBar.parentElement,nav=inner.querySelector('nav'),originalHome=inner.querySelector('.sr-brand')?.href||root.href;
  const back=document.createElement('a');back.className='sr-reading-back';back.href=originalHome;back.innerHTML=glyphs.left+'<span>'+(uk?'Назад':'Back')+'</span>';
  const menu=document.createElement('details');menu.className='sr-reading-menu';
  const summary=document.createElement('summary');summary.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg><span>'+(uk?'Меню':'Menu')+'</span>';summary.setAttribute('aria-label',uk?'Навігація й налаштування читача':'Reader navigation and settings');
  const panel=document.createElement('div');panel.className='sr-reading-menu-panel';
  const links=document.createElement('nav');links.className='sr-reading-routes';links.setAttribute('aria-label',uk?'Клінічні маршрути':'Clinical routes');
  if(nav)panel.append(nav);panel.append(links,themeBar);menu.append(summary,panel);
  inner.replaceChildren(back,menu,b);topBar.classList.add('sr-compact-top');
  const key=value=>{const url=safeURL(value);if(!url)return '';url.searchParams.delete('sr-from');return url.href;};
  function syncReadingMenu(){
   const original=document.querySelector('.sr-article-nav .sr-back[href]');back.href=original?.href||originalHome;
   const seen=new Set([key(back.href),key(location.href)]);
   if(nav)for(const a of nav.querySelectorAll('a[href]')){
    // Retain the paired language target for the normal header, never insert
    // a second language action into the compact Ukrainian reading surface.
    a.hidden=(uk && a.classList.contains('sr-language')) || key(a.href)===key(back.href);
    if(!a.hidden)seen.add(key(a.href));
   }
   links.replaceChildren();
   for(const source of document.querySelectorAll('.sr-article-nav .sr-steps a[href],.sr-article-nav .sr-article-tabs a[href],.sr-article-nav .sr-path-context a[href]')){
    const k=key(source.href),label=source.querySelector('.sr-step-label')?.textContent.trim()||source.textContent.trim();
    if(!label||!k||seen.has(k))continue;seen.add(k);
    const a=document.createElement('a');a.href=source.href;a.textContent=label;links.append(a);
   }
   links.hidden=!links.childElementCount;
  }
  document.addEventListener('sr-route-change',syncReadingMenu);syncReadingMenu();
  document.addEventListener('pointerdown',e=>{if(menu.open&&!menu.contains(e.target))menu.open=false;});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.open){menu.open=false;summary.focus({preventScroll:true});}});
  menu.addEventListener('toggle',()=>{if(menu.open)document.dispatchEvent(new Event('sr-keep-navigation'));});
 }
}
document.querySelectorAll('.sr-quick-close').forEach(b=>{b.classList.add('sr-icon-button');b.innerHTML=glyphs.close;});
// One Ukrainian vocabulary for controls imported from the source chrome.
const chromeLabels=uk?{'Skeleton':'Анатомія','Скелет':'Анатомія','Select treatment':'Вибір лікування','Select fracture type':'Виберіть тип перелому','Back to diagnosis':'До діягнозу','All treatment options':'Усі методи цього перелому','Clinical resources':'Клінічні матеріали','Anatomical map':'Анатомічна карта','Contents':'Зміст','Search':'Пошук','Back':'Назад','Close':'Закрити','Read more':'Докладніше','View technique':'Переглянути методику','Choose treatment':'Вибрати методику','Treatment options':'Вибір лікування','Fracture definition':'Визначення перелому','Source and authors':'Джерело та автори','Reading settings':'Налаштування читання','Reading tools':'Налаштування читання','Decrease font size':'Зменшити розмір шрифту','Increase font size':'Збільшити розмір шрифту','Previous section':'Попередній розділ','Next section':'Наступний розділ','Image viewer':'Перегляд ілюстрацій','Fullscreen':'Повноекранний режим','Exit fullscreen':'Вийти з повноекранного режиму'}:{'Скелет':'Anatomy','Анатомія':'Anatomy','Клінічні матеріали':'Clinical resources','Зміст':'Contents','Пошук':'Search','Назад':'Back','Закрити':'Close','Налаштування читання':'Reading settings'};
function localizeChrome(){
 const controls=document.querySelectorAll('.sr-top a,.sr-top button,.sr-article-nav a,.sr-procedure-nav button,.ao-l14-bar button,.ao-l14-bar a,.ao-l14-bar summary,body>header nav a,.sr-reader-tools summary,.sr-gallery-toolbar button,.sr-quick-close,.sr-model-switch button,.sr-credits>summary,.sr-method-meta>summary');
 for(const el of controls){
  for(const attr of ['aria-label','title']){const v=el.getAttribute(attr);if(v&&Object.prototype.hasOwnProperty.call(chromeLabels,v.trim()))el.setAttribute(attr,chromeLabels[v.trim()]);}
  if(el.childElementCount===0){const v=el.textContent.trim();if(Object.prototype.hasOwnProperty.call(chromeLabels,v))el.textContent=chromeLabels[v];}
 }
 if(uk)for(const b of document.querySelectorAll('.ao-l14-actions button[aria-label="Зменшити шрифт"],.ao-l14-actions button[aria-label="Збільшити шрифт"]'))b.setAttribute('aria-label',b.getAttribute('aria-label').replace('шрифт','розмір шрифту'));
}
const switcher=document.querySelector('.sr-language');
if(switcher){const target=safeURL(switcher.href);document.querySelectorAll('header a[href],main a[href],.ao-l14-actions a[href]').forEach(a=>{if(a===switcher)return;const u=safeURL(a.href);if(!u||!target)return;const label=a.textContent.trim();if(u.origin===target.origin&&u.pathname===target.pathname||/^(EN\s*[·:—-]?\s*(оригінал|original)?|English|UA|Українська)$/i.test(label))a.dataset.srRedundant='true';});}
// Clinical pages have two source layouts: main.article and main > div.article.
 // Normalize the rendered container only; immutable source bytes are preserved.
 const main=document.body.hasAttribute('data-sr-stage')?document.querySelector('main'):document.querySelector('main.article');
 if(main&&!main.classList.contains('article')){
  main.classList.add('article','sr-legacy-article');
  for(const inner of main.querySelectorAll(':scope > .article'))inner.classList.add('sr-legacy-inner');
 }
if(window.self!==window.top)document.documentElement.classList.add('sr-embedded');
if(main){
 // Use exact dimensions before loading lazy images. A generic frame moved the
 // treatment action while users were pressing it. No inline image is cropped.
 if(document.body.dataset.srImageSlots){
  try{
   const slots=JSON.parse(document.body.dataset.srImageSlots),images=main.querySelectorAll('img[src]');
   if(Array.isArray(slots)&&slots.length===images.length&&slots.every(pair=>Array.isArray(pair)&&pair.length===2&&pair.every(n=>Number.isFinite(n)&&n>0&&n<=32768))){
    images.forEach((img,i)=>{img.style.aspectRatio=slots[i][0]+' / '+slots[i][1];});
   }
  }catch{} // Older pages keep their existing aspect-ratio fallback.
 }
 // Inert source-site navigation placeholders have no usable href; the real AO source is retained in the header.
 for(const n of main.querySelectorAll('[data-action="Back Navigation"]'))if(!n.matches('a[href],button')&&!n.querySelector('a[href],button')&&/^(?:Перейти до джерела|Go to reference|Back)?$/i.test(n.textContent.trim()))n.dataset.srRedundant='true';
 // Restore exact treatment parent for shared techniques, including after language switching.
 const from=new URL(location.href).searchParams.get('sr-from');
 let parents=[];try{parents=JSON.parse(document.body.dataset.srParents||'[]');}catch{}
 const parent=matchingParent(parents,from);
 if(parent){
  const crumbLinks=[...document.querySelectorAll('.sr-article-nav .sr-crumb a')];
  if(crumbLinks.length>1)crumbLinks[1].href=new URL(parent.diagnosis,root).href;
  if(crumbLinks.length>2){crumbLinks[2].href=new URL(parent.option,root).href;if(parent.title)crumbLinks[2].textContent=parent.title;}
  const back=document.querySelector('.sr-back');if(back)back.href=new URL(parent.option,root).href;
  const stages=[...document.querySelectorAll('.sr-steps .sr-step')];
  const stageTargets=[null,parent.diagnosis,parent.option,location.href];
  for(let i=0;i<stages.length;i++){let step=stages[i];if(i>0&&stageTargets[i]){if(step.tagName!=='A'){const a=document.createElement('a');a.className=step.className;a.append(...step.childNodes);step.replaceWith(a);step=a;}step.href=new URL(stageTargets[i],root).href;step.removeAttribute('aria-disabled');}step.classList.toggle('sr-active',i===3);step.classList.toggle('sr-completed',i<3);if(i===3)step.setAttribute('aria-current','step');else step.removeAttribute('aria-current');}
  if(switcher&&routes[parent.option]){const to=new URL(switcher.href);to.searchParams.set('sr-from',routes[parent.option]);switcher.href=to.href;}
  const oldBack=document.querySelector('.sr-back-to-options');if(oldBack)oldBack.href=new URL(parent.option,root).href;
  let tabs=document.querySelector('.sr-article-tabs');
  if(!tabs){tabs=document.createElement('nav');tabs.className='sr-local-nav sr-article-tabs';tabs.setAttribute('aria-label',lang==='uk'?'Перелом і лікування':'Fracture and treatment');for(const title of lang==='uk'?['Визначення перелому','Вибір лікування']:['Fracture definition','Treatment options']){const a=document.createElement('a');a.textContent=title;tabs.append(a);}document.querySelector('.sr-article-nav')?.append(tabs);}
  const links=tabs.querySelectorAll('a');if(links.length===2){links[0].href=new URL(parent.definition,root).href;links[1].href=new URL(parent.option,root).href;links.forEach(a=>a.removeAttribute('aria-current'));}
  if(crumbLinks.length===2&&parent.title){const crumb=document.querySelector('.sr-crumb'),current=crumb?.querySelector('[aria-current="page"]');if(current){const a=document.createElement('a');a.href=new URL(parent.option,root).href;a.textContent=parent.title;const separator=document.createElement('span');separator.setAttribute('aria-hidden','true');separator.textContent='›';current.before(a,separator);}}

 }
 // Keep clinical corrections, translated legends and cautions. Only suppress
 // explicit presentation metadata; the immutable source HTML is untouched.
 const text=n=>n.textContent.trim();
 // R24: remove numbered figure provenance from the reading flow, never clinical captions.
 const figureProvenance=/^(?:(?:Англомовний|Англійський) оригінал|Оригінал англійською|English original|Original English(?: image)?|Original image|Оригінальне зображення|Оригінал (?:ілюстрації|PNG)|Двомовна графічна копія|Bilingual graphic copy)\s*(?:№|#|No\.?)\s*\d+(?:\s*\(UA\/EN\))?[\s.]*$/iu;
 const compactLabel=n=>n.textContent.replace(/\s+/g,' ').trim();
 const protectedClinical=n=>Boolean(n.closest('[data-clinical-warning]')||n.querySelector('[data-clinical-warning]'));
 for(const a of main.querySelectorAll('a[href]')){
  if(!figureProvenance.test(compactLabel(a)))continue;
  a.dataset.srRedundant='true';
  const p=a.parentElement;
  // Only hide wrappers that contain nothing besides the provenance link.
  if(p&&p.matches('p,small,span,div')&&p.children.length===1&&compactLabel(p)===compactLabel(a))p.dataset.srRedundant='true';
 }
 // Preserve the translated key, but replace technical headings with a clinical label.
 for(const n of main.querySelectorAll('strong,b,h3,h4,summary,.ua-caption-label')){
  if(/^(?:Український ключ до оригінальних написів|Український ключ до написів оригіналу|Ukrainian key to original labels)\s*:?$/iu.test(compactLabel(n)))n.textContent=uk?'Позначення':'Labels';
 }
 // R26: alt text is accessibility metadata, not an authored figure caption.
 // The legacy reader creates these labels from img.alt on every article.
 for(const n of main.querySelectorAll('.ua-caption,.ua-figcaption')){
  const label=n.querySelector(':scope > .ua-caption-label');
  if(label&&/^(?:Опис рисунка\s*\(UA;\s*переклад alt джерела\)|Редакційний опис рисунка\s*\(UA\)|Ілюстрація|Illustration|Image description)\s*:/iu.test(compactLabel(label))){
   n.dataset.srAutoAlt='true';
  }
 }
 // R38: keep technical provenance accessible in the existing source/author
 // disclosure, never as a full-width clinical warning. Preserve actual clinical notes.
 const technicalFigureNote=/^(?:Редакційна примітка\s*:\s*)?(?:Деякі вихідні alt-описи помилково стосуються щелепно-лицевої хірургії\. Позначено під відповідними рисунками; графічні файли не замінено\.|Окремі описи ілюстрацій у джерелі стосуються іншої анатомічної ділянки\. Перевіряйте їх відповідність клінічному контексту\.)$/iu;
 const archiveTechnical=(node)=>{
  if(protectedClinical(node)||node.querySelector('a,img,table'))return false;
  // Pure metadata stays in the immutable source HTML, not in any visible UI.
  node.dataset.srRedundant='true';node.dataset.srTechnical='true';return true;
 };
 const invalid=/Некоректний вихідний альтернативний опис|не використовувати як клінічний підпис|incorrect (?:source |original )?(?:alt|alternative description)/i;
 const correct=/^(?:Редакційний (?:візуальний )?опис(?: рисунка)?\s*(?:\(UA\))?|Графічна легенда\s*\(UA\))\s*:\s*/i;
 // R36: concise clinical cautions, never suppress a substantive discrepancy.
 for(const note of main.querySelectorAll('.editorial-note,.ua-clinical-editorial,.ua-editorial > p,:scope > p')){
   if(protectedClinical(note))continue;
   const copy=compactLabel(note);
   if(technicalFigureNote.test(copy)&&archiveTechnical(note))continue;
   const bridgeMismatch=/^(?:Редакційна примітка\s*:\s*)?картка лікування в оригіналі називає мостоподібний остеосинтез,\s*але альтернативний опис останньої ілюстрації\s*[—–-]\s*компресійний остеосинтез\.\s*Обидва формулювання збережено окремо;\s*перевіряти відповідну методику\.?$/iu;
   if(bridgeMismatch.test(copy)&&!note.querySelector('a,img,table')){
     note.textContent='Ілюстрація: опис у джерелі не відповідає назві методики. Звірте її з описом мостоподібного остеосинтезу.';
     note.classList.add('sr-compact-caution','sr-verified-mismatch');note.dataset.clinicalWarning='true';
   }
   else if(!note.querySelector('a,img,table')&&/^(?:Редакційна примітка\s*:\s*)?(?:Формулювання англомовного джерела збережено в EN|Оригінальну мініатюру збережено|Оригінальний опис збережено без змін|Оригінальний опис перекладено без підміни|Оригінальні зображення збережено без змін|Графічні файли не замінено|Original image preserved|Original wording retained)\.?$/iu.test(copy))note.dataset.srRedundant='true';
 }
 for(const note of main.querySelectorAll('.editorial-note,.ua-clinical-editorial')){
   if(protectedClinical(note))continue;
   const walker=document.createTreeWalker(note,NodeFilter.SHOW_TEXT);let first=walker.nextNode();while(first&&!first.nodeValue.trim())first=walker.nextNode();
   if(first)first.nodeValue=first.nodeValue.replace(/^\s*(Редакційна примітка|Editorial note)\s*:\s*/i,'').replace(/^\s*Графічна легенда\s*\(UA\)\s*:\s*/i,'Позначення: ');
   if(note.matches('.ua-clinical-editorial'))for(const a of note.querySelectorAll('a')){
     if(/^Переглянути версію \d+\s*[×x]\s*\d+$/i.test(text(a)))a.textContent='Переглянути ілюстрацію';
   }
   for(const n of note.childNodes)if(n.nodeType===3)n.nodeValue=n.nodeValue.replace(/\s*\(той самий шлях джерела AO, інша ширина; оригінальну мініатюру збережено\)\.?/g,'').replace(/\s*Формулювання англомовного джерела збережено в EN\.\s*/g,' ');
 }
 if(uk){
  for(const n of main.querySelectorAll('[class^="ua-graphic-localization-"]')){
   const copy=text(n);
   // A number or version is technical; inline bilingual terminology is clinical.
   if(/^Двомовна графічна копія №\s*\d+\s*\(UA\/EN\)\s*·?\s*Оригінал вище збережено\.?$/i.test(copy)){n.dataset.srRedundant='true';continue;}
   n.classList.add('sr-figure-legend');
   for(const a of n.querySelectorAll('a'))if(/^Двомовна графічна копія №\s*\d+\s*\(UA\/EN\)$/i.test(text(a)))a.textContent='Ілюстрація UA/EN';
   for(const t of n.childNodes)if(t.nodeType===3)t.nodeValue=t.nodeValue.replace(/^\s*·\s*Двомовні позначення\s*:/i,' · Позначення:').replace(/\s*·?\s*Оригінал вище збережено\.?\s*$/i,'');
  }
  for(const img of main.querySelectorAll('img')){
   const parent=img.parentElement;if(!parent)continue;
   const caps=[...parent.children].filter(n=>n.matches('.ua-caption,.ua-figcaption'));
   const corrected=caps.find(n=>!invalid.test(text(n))&&correct.test(text(n)));
   const bad=caps.filter(n=>invalid.test(text(n)));
   if(bad.length){
    for(const n of bad)n.dataset.srRedundant='true';
    const description=corrected?text(corrected).replace(correct,'').trim(): 'Ілюстрація; опис джерела некоректний.';
    img.alt=description;img.dataset.srCorrectedAlt='true';
    // A source alt known to be incorrect must never silently become a clinical caption.
    // Keep a compact visible warning if a verified replacement is not present.
    if(!corrected&&!parent.querySelector(':scope > .sr-image-caution')){
     const warning=document.createElement('p');warning.className='sr-image-caution';warning.dataset.clinicalWarning='true';
     warning.textContent='Опис джерела не відповідає ілюстрації. Потрібна клінічна перевірка.';
     img.after(warning);
    }
   }else if(correct.test(img.alt||'')){img.alt=img.alt.replace(correct,'').replace(/\s*Оригінальний alt джерела некоректний\.?\s*$/i,'');}
   for(const n of caps){
    if(n.dataset.srRedundant)continue;
    const label=n.querySelector('.ua-caption-label'),strong=n.querySelector(':scope > strong');
    // Remove only the redundant label; retain the meaningful caption.
    if(label)label.textContent='';
    if(strong&&correct.test(text(strong)))strong.textContent='';
    const walker=document.createTreeWalker(n,NodeFilter.SHOW_TEXT);let first=walker.nextNode();while(first&&!first.nodeValue.trim())first=walker.nextNode();
    if(first)first.nodeValue=first.nodeValue.replace(/^\s*Ілюстрація\s*:\s*/iu,'');
    const value=text(n);
    if(/^\d{2}[a-z]?\s*[-/]?\s*[a-z]\s*[-/]?\s*\d+$/i.test(value))n.dataset.srRedundant='true';
   }
   // Keep source description in HTML; do not repeat it in clinical reading flow.
   for(const n of parent.querySelectorAll(':scope > .ua-source-alt'))n.dataset.srRedundant='true';
  }
  // Keep alt and corrected accessibility descriptions on images; do not print
  // legacy generated captions or the original-alt disclosure in the reading flow.
  for(const n of main.querySelectorAll('[data-sr-auto-alt],.ua-source-alt'))n.dataset.srRedundant='true';
  for(const n of main.querySelectorAll('[class^="ua-graphic-localization-"]')){
   if(n.dataset.srRedundant)continue;
   const copy=[...n.childNodes].filter(t=>t.nodeType!==1||!t.dataset.srRedundant).map(t=>t.textContent).join('').trim();
   if(!copy||/^[\s·.,;:—–-]+$/u.test(copy))n.dataset.srRedundant='true';
  }
  document.querySelectorAll('.ao-caption-toggle').forEach(n=>n.dataset.srRedundant='true');
  // Hide old controls only where the new gallery has a verified original/UA pair.
  for(const n of main.querySelectorAll('.ao-v82-controls')){
   const img=[...n.parentElement.children].find(x=>x.matches('img[data-ao-localized-svg][data-ao-original-png]'));
   if(img&&window.HTMLDialogElement)n.dataset.srRedundant='true';
  }
 }
 for(const n of main.querySelectorAll('.image-unavailable')){
  for(const t of n.childNodes)if(t.nodeType===3)t.nodeValue=t.nodeValue.replace(/Ілюстрація недоступна у цій інсталяції\. Не замінено іншим рисунком\./g,'Ілюстрація недоступна.').replace(/Ілюстрація недоступна\. Не замінено іншим рисунком\./g,'Ілюстрація недоступна.');
  for(const a of n.querySelectorAll('a'))if(/^Оригінал \(потрібен інтернет\)$/i.test(text(a)))a.textContent='Ориґінал AO';
 }
 // Source editorial blocks may contain substantive warnings. Keep accessible and
 // move only clearly repeated source-availability/alt-provenance paragraphs.
 for(const aside of main.querySelectorAll(':scope > aside.ua-editorial')){
  const h=aside.querySelector(':scope > h2');if(h)h.dataset.srRedundant='true';
  for(const p of aside.querySelectorAll(':scope > p')){
   const value=text(p);
   if(document.body.dataset.srOptions==='true'&&main.querySelector('[data-source-lacuna="indications"]')&&/^У наданому MHTML заголовки «Main indications» є, але текст показань у цих блоках відсутній\. Не додано показань від редактора; див\. окремі статті методик та оригінальне джерело\.$/i.test(value))p.dataset.srRedundant='true';
   if(technicalFigureNote.test(compactLabel(p))&&!p.dataset.srTechnical)archiveTechnical(p);
  }
  const content=[...aside.children].filter(n=>n!==h&&!n.dataset.srRedundant);
  if(!content.length&&aside.children.length>1&&!aside.hasAttribute('data-clinical-warning')&&!aside.querySelector('[data-clinical-warning]'))aside.dataset.srRedundant='true';
 }
if(document.body.dataset.srOptions==='true'){
main.classList.add('sr-options-main');const articles=[...main.querySelectorAll(':scope > article')];const urls=new Set();
// Apply only exact label pairs emitted by the generator's shared UK glossary.
// Never rewrite a paragraph, warning, attribution, treatment link, code or quantity.
if(uk&&document.body.dataset.srMethodLabels){
 let forms;
 try{forms=JSON.parse(document.body.dataset.srMethodLabels);}catch{}
 const revised=old=>forms&&Object.prototype.hasOwnProperty.call(forms,old)&&typeof forms[old]==='string'?forms[old]:old;
 for(const item of articles){
  for(const h of item.querySelectorAll(':scope > h2')){
   if(!h.childElementCount&&!h.closest('[lang="en"]')){
    const next=revised(h.textContent);if(next!==h.textContent)h.textContent=next;
   }
  }
  for(const img of item.querySelectorAll('img[alt]')){
   if(img.closest('[lang="en"]'))continue;
   const next=revised(img.alt);if(next!==img.alt)img.alt=next;
  }
 }
}
const emptyIndications=new Map();
for(const item of articles){
 const h=[...item.querySelectorAll('h2,h3,h4')].find(n=>/^(Основні показання|Main indications)$/i.test(n.textContent.trim()));
 if(!h)continue;
 const box=h.parentElement,others=[...box.children].filter(n=>n!==h&&n.textContent.trim()&&!n.matches('[data-source-lacuna="indications"]'));
 if(!others.length&&!item.querySelector('[data-source-lacuna="indications"]')&&!h.nextElementSibling?.textContent.trim())emptyIndications.set(item,h);
}
const missing=articles.filter(a=>a.querySelector('[data-source-lacuna="indications"]')||emptyIndications.has(a));
if(missing.length){
 const note=document.createElement('details');note.className='sr-availability-note';
 const summary=document.createElement('summary'),message=document.createElement('p');
 const all=missing.length===articles.length;
 summary.innerHTML=glyphs.info;
 summary.append(document.createTextNode(all?(uk?'Показання не наведено':'Indications not listed'):(uk?'Показання подано не всюди':'Some indications not listed')));
 message.textContent=(all?
  (uk?'У цій версії немає тексту показань до цих методик.':'This edition lacks the indications for these procedures.'):
  (uk?'У цій версії немає тексту показань до окремих методик.':'This edition lacks the indications for some procedures.'))+
  (uk?' Це не означає, що клінічних показань немає. Звіртеся з описом методики та ориґіналом AO.':' This does not mean there are no clinical indications. Check the procedure description and the original AO reference.');
 note.append(summary,message);main.prepend(note);
 for(const a of missing){
  const n=a.querySelector('[data-source-lacuna="indications"]'),h=n?.previousElementSibling||emptyIndications.get(a);
  if(missing.length===articles.length){if(n)n.dataset.srRedundant='true';if(h?.matches('h2,h3,h4'))h.dataset.srRedundant='true';}
  else if(n)n.textContent=uk?'Показання не наведено.':'Indications not specified.';
  else if(h){const p=document.createElement('p');p.className='sr-indication-note';p.textContent=uk?'Показання не наведено.':'Indications not specified.';h.after(p);}
 }
}

let declaredTargets=null;try{const raw=document.body.getAttribute('data-sr-method-targets');if(raw!==null){const parsed=JSON.parse(raw);if(Array.isArray(parsed))declaredTargets=new Set(parsed);}}catch{}
const optionPath=readerPath(safeURL(location.href));
function addParentLink(a,legacy=false){
 const target=safeURL(a.href),dest=readerPath(target);
 if(!optionPath||dest===null||dest===optionPath)return;
 if(declaredTargets?declaredTargets.has(dest):(legacy&&routes[optionPath]&&routes[dest])){target.searchParams.set('sr-from',optionPath);a.href=target.href;}
}
const revisions=new Set();
try{const paths=JSON.parse(document.body.dataset.srUnderRevision||'[]');if(Array.isArray(paths))for(const path of paths)if(declaredTargets?.has(path))revisions.add(path);}catch{}
function routeKey(a){const u=safeURL(a.href);if(!u)return a.href;u.searchParams.delete('sr-from');return u.href;}
for(const item of articles){
item.classList.add('sr-method-card');
const links=[...item.querySelectorAll('a[data-original-href]')].filter(a=>/^(Методика на редакції AO$|Відкрити опис методики|Обрати методику|Вибрати методику|Переглянути методику|Choose treatment|Read more|View technique|Treatment technique)/i.test(a.textContent.trim()));
for(const a of links){
 const notice=revisions.has(readerPath(safeURL(a.href)))||a.textContent.trim()==='Методика на редакції AO';
 urls.add(routeKey(a));a.classList.add('sr-method-cta');
 a.textContent=notice?(uk?'AO переглядає опис методики':'Under revision by AO'):(uk?'Вибрати методику':'Choose treatment');
 addParentLink(a,true);
}
if(declaredTargets)for(const a of item.querySelectorAll('a[href]'))addParentLink(a);
const ratings=[...item.querySelectorAll('p')].filter(p=>/^(Рівень (?:навичок|хірургічної майстерності):|Оснащення:|Skill level:|Equipment:)/i.test(p.textContent.trim()));
if(ratings.length){const d=document.createElement('details');d.className='sr-method-meta';const s=document.createElement('summary');s.textContent=lang==='uk'?'Навички та оснащення':'Skills and equipment';for(const p of ratings)p.textContent=p.textContent.replace(/\s*\((?:показник джерела|source indicator)\)/gi,'');d.append(s,...ratings);item.append(d);}
for(const n of item.querySelectorAll('[data-source-lacuna="indications"]')){n.classList.add('sr-indication-note');}
}
for(const list of main.querySelectorAll(':scope > ul,:scope > ol')){const a=[...list.querySelectorAll('a[href]')];if(a.length>0&&a.every(x=>urls.has(routeKey(x)))&&list.querySelectorAll('li').length===a.length){list.dataset.srRedundant='true';const h=list.previousElementSibling;if(h?.matches('h2,h3')&&/^(Методики лікування|Treatment options|Treatment techniques)$/i.test(h.textContent.trim()))h.dataset.srRedundant='true';}}
}
}
if(main){
 // The build has verified exact AO source identity and raster dimensions.
 // Upgrade only unlocalized raster previews; retain the original on failure.
 const previewImages=[...main.querySelectorAll('img[src]')].filter(img=>!img.dataset.aoLocalizedSvg&&!img.closest('button,a'));
 if(previewImages.length){
  const queue=assetQueue(3);
  const upgrade=index=>{
   const candidates=new Map();
   for(const img of previewImages){
    const old=safeURL(img.src,root),path=readerPath(old);if(path===null)continue;
    const best=index[path];if(!best)continue;
    const url=safeURL(best,root);if(readerPath(url)===null||url.href===old.href)continue;
    candidates.set(img,{old,url});
   }
   const schedule=img=>{
    const item=candidates.get(img);if(!item)return;
    candidates.delete(img);
    queue(()=>new Promise(resolve=>{
     if(!img.isConnected||img.src!==item.old.href){resolve();return;}
     const candidate=new Image();candidate.decoding='async';
     const done=()=>resolve();
     candidate.onload=()=>{
      if(candidate.naturalWidth&&img.isConnected&&img.src===item.old.href){img.dataset.srPreviewOriginal=img.getAttribute('src');img.src=item.url.href;img.dataset.srPreviewQuality='verified';}
      done();
     };
     candidate.onerror=done;candidate.src=item.url.href;
    })).catch(()=>{});
   };
   // Upgrade images close to the viewport first. Keep the verified source
   // available immediately, including on slow connections or asset failure.
   if(typeof IntersectionObserver==='function'){
    const observer=new IntersectionObserver(entries=>{for(const entry of entries)if(entry.isIntersecting){observer.unobserve(entry.target);schedule(entry.target);}},{rootMargin:'600px 0px'});
    for(const img of candidates.keys())observer.observe(img);
   }else for(const img of [...candidates.keys()])schedule(img);
   // A keyboard user may open an image before the observer runs.
   main.addEventListener('focusin',e=>{if(candidates.has(e.target))schedule(e.target);});
  };
  const pageIndex=document.getElementById('sr-page-previews');
  if(pageIndex){try{upgrade(JSON.parse(pageIndex.textContent));}catch{}}
  else{
   const indexUrl=new URL(script.src);indexUrl.pathname=indexUrl.pathname.replace(/theme(\.[^.]+)?\.js$/,'previews$1.json');
   fetch(indexUrl).then(r=>{if(!r.ok)throw Error();return r.json();}).then(upgrade).catch(()=>{});
  }
 }
 const sectionSelector='div[data-id],section[data-id]';
 const candidates=[...main.querySelectorAll(sectionSelector)].filter(n=>n.querySelector(':scope > h2'));
 const topSections=candidates.filter(n=>!candidates.some(p=>p!==n&&p.contains(n)));
 if(topSections.length){
  main.classList.add('sr-procedure-main');
  for(const [i,sec] of topSections.entries()){
   sec.classList.add('sr-procedure-section');if(!sec.id){const slug=(sec.dataset.id||'').replace(/[^a-z0-9_-]/gi,'');const id='sr-section-'+(slug||i+1);sec.id=document.getElementById(id)?id+'-'+(i+1):id;}
   for(const row of [...sec.children].filter(n=>n.tagName==='DIV')){
    const children=[...row.children];if(children.length!==2)continue;
    const text=children[0],fig=children[1];
    if(text.querySelector('p,ul,ol,h3')&&fig.querySelector('img')&&!fig.querySelector('h3')){row.classList.add('sr-clinical-row');fig.classList.add('sr-clinical-figure');}
   }
  }
  const nav=document.createElement('nav');nav.className='sr-procedure-nav';nav.setAttribute('aria-label',uk?'Розділи методики':'Procedure sections');
  const label=document.createElement('label');label.textContent=uk?'Розділи методики':'Procedure sections';const select=document.createElement('select');select.setAttribute('aria-label',label.textContent);
  for(const sec of topSections){const o=document.createElement('option');o.value=sec.id;o.textContent=sec.querySelector(':scope > h2').textContent.trim();select.append(o);}
  const jump=(n,remember=true)=>{const s=topSections[n];if(!s)return;select.selectedIndex=n;nav._srJumpUntil=performance.now()+(remember?1000:0);document.dispatchEvent(new CustomEvent('sr-keep-navigation',{detail:{procedure:true}}));if(remember&&location.hash!=='#'+s.id)history.pushState(null,'','#'+s.id);s.scrollIntoView({behavior:remember&&!matchMedia('(prefers-reduced-motion: reduce)').matches?'smooth':'instant',block:'start'});state();};
  const prev=document.createElement('button'),next=document.createElement('button');prev.type=next.type='button';prev.innerHTML=glyphs.left;next.innerHTML=glyphs.right;prev.classList.add('sr-icon-button');next.classList.add('sr-icon-button');prev.setAttribute('aria-label',uk?'Попередній розділ':'Previous section');next.setAttribute('aria-label',uk?'Наступний розділ':'Next section');
  const counter=document.createElement('span');counter.className='sr-procedure-count';
  const state=()=>{prev.disabled=select.selectedIndex===0;next.disabled=select.selectedIndex===topSections.length-1;counter.textContent=(select.selectedIndex+1)+' / '+topSections.length;const link=document.querySelector('.sr-language');if(link){const target=new URL(link.href);target.hash=topSections[select.selectedIndex]?.id||'';link.href=target.href;}};
  prev.onclick=()=>jump(select.selectedIndex-1);next.onclick=()=>jump(select.selectedIndex+1);select.onchange=()=>jump(select.selectedIndex);state();
  label.className='sr-only';label.htmlFor='sr-procedure-select';select.id='sr-procedure-select';nav.append(label,prev,select,next,counter);main.before(nav);
  const legacyToc=document.querySelector('.ao-l16-toc');if(legacyToc)legacyToc.dataset.srRedundant='true';
  let ticking=false;const follow=()=>{if(ticking||performance.now()<(nav._srJumpUntil||0))return;ticking=true;requestAnimationFrame(()=>{ticking=false;// Use the actual destination inset. Otherwise native deep links that
   // stop 24px below the toolbar incorrectly select the previous section.
   const inset=parseFloat(getComputedStyle(topSections[0]).scrollMarginTop)||0;
   const boundary=Math.max(nav.getBoundingClientRect().bottom+20,inset+2,90);let n=0;for(let i=0;i<topSections.length;i++){if(topSections[i].getBoundingClientRect().top<=boundary)n=i;else break;}if(select.selectedIndex!==n){select.selectedIndex=n;state();}});};
  addEventListener('scroll',follow,{passive:true});addEventListener('resize',follow);
  // Native scroll restoration runs after popstate in some engines. Coalesce the
  // matching hashchange and use the active hash in the next layout, not the old Y.
  let restoreFrame=0;
  const restore=()=>{
   if(restoreFrame)cancelAnimationFrame(restoreFrame);
   restoreFrame=requestAnimationFrame(()=>{
    restoreFrame=0;
    const hash=location.hash.slice(1),n=topSections.findIndex(s=>s.id===hash);
    if(n>=0)jump(n,false);
   });
  };
  addEventListener('hashchange',restore);addEventListener('popstate',restore);if(location.hash)restore();
 }
 if(window.HTMLDialogElement){
  const localImage=(value)=>{if(typeof value!=='string'||!value.trim())return null;const u=safeURL(value,document.baseURI);return readerPath(u)!==null&&/\.(png|svg|jpe?g|webp)$/i.test(u.pathname)?u.href:null;};
  const imgs=[...main.querySelectorAll('img[src]')].filter(img=>!img.closest('a,button')&&localImage(img.getAttribute('src')));
  // An image linked to its own raster/SVG is also a gallery item. A link to
  // an article or any other destination retains its original navigation.
  for(const img of main.querySelectorAll('a[href] > img[src]')){
   const a=img.parentElement,src=localImage(img.getAttribute('src')),href=localImage(a.getAttribute('href'));
   if(!src||!href||![src,localImage(img.dataset.aoOriginalPng),localImage(img.dataset.aoLocalizedSvg)].includes(href))continue;
   if(a.children.length!==1||a.textContent.trim())continue;
   a.replaceWith(img);imgs.push(img);
  }
  imgs.sort((a,b)=>a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1);
  if(imgs.length){
   // Load the first gallery image even when it starts below the viewport.
   // Later images remain lazy; CSS reserves their aspect ratio until decoded.
   imgs[0].loading='eager';
   for(const img of imgs)img.decoding='async';
   const dlg=document.createElement('dialog');dlg.className='sr-image-dialog sr-gallery';dlg.setAttribute('aria-label',uk?'Перегляд ілюстрацій':'Image viewer');
   const toolbar=document.createElement('div');toolbar.className='sr-gallery-toolbar';const count=document.createElement('span');count.className='sr-gallery-count';count.setAttribute('aria-live','polite');
   const canvas=document.createElement('div');canvas.className='sr-gallery-canvas';canvas.tabIndex=0;canvas.setAttribute('aria-label',uk?'Область зображення':'Image canvas');
   const normalizeAlt=s=>(s||'').normalize('NFKC').trim().toLocaleLowerCase(uk?'uk':'en').replace(/[\s\p{P}]+/gu,' ').trim();
   const altCounts=new Map();
   for(const img of imgs){const k=normalizeAlt(img.alt);if(k)altCounts.set(k,(altCounts.get(k)||0)+1);}
   const large=document.createElement('img'),caption=document.createElement('p'),notice=document.createElement('p');caption.className='sr-gallery-caption';notice.className='sr-gallery-status';notice.setAttribute('role','status');notice.hidden=true;
   // R27: one coordinate system for wheel, mouse, pen, touch and keyboard.
   const zoomIcon=svg('<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5M10.5 8v5m-2.5-2.5h5"/>');
   const minusIcon=svg('<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5M8 10.5h5"/>');
   const fitIcon=svg('<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/><rect x="8" y="8" width="8" height="8" rx="1"/>');
   const control=(icon,label,fn)=>{const b=document.createElement('button');b.type='button';b.className='sr-icon-button';b.innerHTML=icon;b.title=label;b.setAttribute('aria-label',label);b.onclick=fn;return b;};
   let index=0,original=false,active=null,scale=1,dx=0,dy=0,bw=0,bh=0,gesture=null,lastTap=null,locked=false,multiTouch=false;
   const pointers=new Map(),clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
   const close=control(glyphs.close,uk?'Закрити':'Close',()=>dlg.close());close.classList.add('sr-gallery-close');
   const prev=control(glyphs.left,uk?'Попередня ілюстрація':'Previous image',()=>show(index-1));
   const next=control(glyphs.right,uk?'Наступна ілюстрація':'Next image',()=>show(index+1));
   const magnify=control(zoomIcon,uk?'Збільшити':'Zoom',()=>zoomTo(scale*1.5));
   const reduce=control(minusIcon,uk?'Зменшити':'Zoom out',()=>zoomTo(scale/1.5));
   const fit=control(fitIcon,uk?'Вмістити':'Fit',()=>resetView());
   const level=document.createElement('span');level.className='sr-gallery-level';level.setAttribute('aria-label',uk?'Масштаб':'Zoom level');
   const translation=control('EN',uk?'Показати ориґінальну ілюстрацію':'Show original image',()=>{original=!original;render(true);});translation.classList.add('sr-gallery-language');
   function paint(){
    const mx=Math.max(0,(bw*scale-canvas.clientWidth)/2),my=Math.max(0,(bh*scale-canvas.clientHeight)/2);
    dx=clamp(dx,-mx,mx);dy=clamp(dy,-my,my);
    large.style.width=bw+'px';large.style.height=bh+'px';
    large.style.transform='translate3d('+dx+'px,'+dy+'px,0) scale('+scale+')';
    canvas.dataset.zoom=scale.toFixed(3);canvas.classList.toggle('sr-gallery-zoom',scale>1.001);
    magnify.disabled=scale>=12;reduce.disabled=scale<=1.001;fit.disabled=scale<=1.001;
    level.textContent=Math.round(scale*100)+'%';
   }
   function measure(){
    if(!dlg.open||!large.naturalWidth||!large.naturalHeight||!canvas.clientWidth||!canvas.clientHeight)return;
    const old=bw,ratio=Math.min((canvas.clientWidth-8)/large.naturalWidth,(canvas.clientHeight-8)/large.naturalHeight);
    bw=large.naturalWidth*Math.max(.001,ratio);bh=large.naturalHeight*Math.max(.001,ratio);
    if(old){dx*=bw/old;dy*=bw/old;}paint();
   }
   function resetView(){scale=1;dx=dy=0;paint();}
   function zoomTo(value,x=0,y=0){
    const nextScale=clamp(value,1,12),k=nextScale/scale;
    dx=x-(x-dx)*k;dy=y-(y-dy)*k;scale=nextScale;paint();
   }
   const point=e=>{const r=canvas.getBoundingClientRect();return {x:e.clientX-r.left-r.width/2,y:e.clientY-r.top-r.height/2};};
   const midpoint=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2});
   const distance=(a,b)=>Math.max(1,Math.hypot(a.x-b.x,a.y-b.y));
   function beginGesture(){
    const p=[...pointers.values()];
    if(p.length>=2){multiTouch=true;const m=midpoint(p[0],p[1]);gesture={kind:'pinch',scale,dx,dy,mid:m,dist:distance(p[0],p[1])};lastTap=null;}
    else if(p.length===1)gesture={kind:'drag',start:p[0],dx,dy,moved:false,time:performance.now(),swipe:scale<=1.001};
    else gesture=null;
   }
   canvas.addEventListener('pointerdown',e=>{
    if(e.pointerType==='mouse'&&e.button!==0)return;
    e.preventDefault();canvas.focus({preventScroll:true});
    if(!pointers.size)multiTouch=false;pointers.set(e.pointerId,point(e));try{canvas.setPointerCapture(e.pointerId);}catch{}beginGesture();
    canvas.classList.add('sr-gallery-dragging');
   });
   canvas.addEventListener('pointermove',e=>{
    if(!pointers.has(e.pointerId)||!gesture)return;
    const p=point(e);pointers.set(e.pointerId,p);
    if(gesture.kind==='pinch'&&pointers.size>=2){
     const a=[...pointers.values()],m=midpoint(a[0],a[1]);
     scale=clamp(gesture.scale*distance(a[0],a[1])/gesture.dist,1,12);
     const k=scale/gesture.scale;dx=m.x-(gesture.mid.x-gesture.dx)*k;dy=m.y-(gesture.mid.y-gesture.dy)*k;paint();
    }else if(gesture.kind==='drag'){
     const x=p.x-gesture.start.x,y=p.y-gesture.start.y;
     if(Math.hypot(x,y)>7)gesture.moved=true;
     if(scale>1.001){dx=gesture.dx+x;dy=gesture.dy+y;paint();}
    }
   });
   function endPointer(e,cancel=false){
    if(!pointers.has(e.pointerId))return;
    const p=point(e),g=gesture;const wasSingle=pointers.size===1;
    pointers.delete(e.pointerId);try{if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);}catch{}
    if(!cancel&&!multiTouch&&wasSingle&&g?.kind==='drag'){
     const x=p.x-g.start.x,y=p.y-g.start.y,elapsed=performance.now()-g.time;
     if(g.swipe&&scale<=1.001&&elapsed<650&&Math.abs(x)>65&&Math.abs(x)>Math.abs(y)*1.5){show(index+(x<0?1:-1));lastTap=null;}
     else if(!g.moved&&elapsed<350&&e.pointerType!=='mouse'){
      if(lastTap&&performance.now()-lastTap.time<320&&Math.hypot(p.x-lastTap.x,p.y-lastTap.y)<32){zoomTo(scale>1.001?1:2.5,p.x,p.y);lastTap=null;}
      else lastTap={...p,time:performance.now()};
     }else lastTap=null;
    }
    beginGesture();if(!pointers.size){canvas.classList.remove('sr-gallery-dragging');multiTouch=false;}
   }
   canvas.addEventListener('pointerup',e=>endPointer(e));canvas.addEventListener('pointercancel',e=>endPointer(e,true));canvas.addEventListener('lostpointercapture',e=>endPointer(e,true));
   canvas.addEventListener('wheel',e=>{e.preventDefault();const p=point(e),delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1);zoomTo(scale*Math.exp(-clamp(delta,-240,240)*.003),p.x,p.y);},{passive:false});
   canvas.addEventListener('dblclick',e=>{e.preventDefault();const p=point(e);zoomTo(scale>1.001?1:2.5,p.x,p.y);});
   large.draggable=false;
   function render(preserveView=false){
    const img=imgs[index],ua=localImage(img.dataset.aoLocalizedSvg),en=localImage(img.dataset.aoOriginalPng),paired=Boolean(ua&&en);
    translation.hidden=!paired;translation.textContent=original?'UA':'EN';translation.setAttribute('aria-pressed',String(original));
    const label=original?(uk?'Показати українську ілюстрацію':'Show localized image'):(uk?'Показати ориґінальну ілюстрацію':'Show original image');translation.setAttribute('aria-label',label);translation.title=label;
    const description=img.alt||'';large.alt=description;caption.textContent='';caption.hidden=true;notice.hidden=true;notice.replaceChildren();
    // Preserve accessible alt but never repeat automatic article titles below images.
    if(!preserveView){scale=1;dx=dy=0;bw=bh=0;paint();}
    const src=paired?(original?en:ua):localImage(img.getAttribute('src'));canvas.dataset.srLoading='true';canvas.setAttribute('aria-busy','true');large.src=src;
    if(large.complete&&large.naturalWidth){delete canvas.dataset.srLoading;canvas.removeAttribute('aria-busy');measure();}
   }
   function show(i){if(i<0||i>=imgs.length)return;index=i;original=!uk;lastTap=null;count.textContent=(index+1)+' / '+imgs.length;prev.disabled=index===0;next.disabled=index===imgs.length-1;render();}
   const group=(cls,...nodes)=>{const g=document.createElement('div');g.className=cls;g.append(...nodes);return g;};
   close.autofocus=true;toolbar.append(group('sr-gallery-pagination',prev,count,next),group('sr-gallery-tools',reduce,level,magnify,fit,translation),close);canvas.append(large);dlg.append(toolbar,canvas,caption,notice);document.body.append(dlg);
   large.addEventListener('load',()=>{delete canvas.dataset.srLoading;canvas.removeAttribute('aria-busy');notice.hidden=true;measure();});
   large.addEventListener('error',()=>{delete canvas.dataset.srLoading;canvas.removeAttribute('aria-busy');if(dlg.open){
    notice.replaceChildren();notice.append(uk?'Не вдалося завантажити ілюстрацію. ':'Image could not be loaded. ');
    const retry=document.createElement('button');retry.type='button';retry.className='sr-button';retry.textContent=uk?'Повторити':'Retry';retry.onclick=()=>{const src=large.getAttribute('src');if(src){canvas.dataset.srLoading='true';canvas.setAttribute('aria-busy','true');large.removeAttribute('src');large.src=src;notice.hidden=true;}};notice.append(retry);notice.hidden=false;
   }});
   if(window.ResizeObserver)new ResizeObserver(measure).observe(canvas);else addEventListener('resize',measure);
   dlg.addEventListener('close',()=>{delete canvas.dataset.srLoading;canvas.removeAttribute('aria-busy');large.removeAttribute('src');pointers.clear();gesture=null;lastTap=null;multiTouch=false;canvas.classList.remove('sr-gallery-dragging');if(locked){document.documentElement.classList.remove('sr-gallery-open');locked=false;}active?.focus({preventScroll:true});});
   dlg.addEventListener('keydown',e=>{
    if(e.altKey||e.ctrlKey||e.metaKey)return;
    if(['+','=','-','0','Home'].includes(e.key)){e.preventDefault();if(e.key==='-' )zoomTo(scale/1.5);else if(e.key==='0'||e.key==='Home')resetView();else zoomTo(scale*1.5);return;}
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
    if(e.target===canvas&&scale>1.001){e.preventDefault();dx+=(e.key==='ArrowLeft'?60:e.key==='ArrowRight'?-60:0);dy+=(e.key==='ArrowUp'?60:e.key==='ArrowDown'?-60:0);paint();}
    else if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1));}
   });
   for(const [i,img] of imgs.entries()){
    img.classList.add('sr-tappable-image');img.tabIndex=0;if(img.hasAttribute('title')&&/^(?:[\w-]+_){2,}[\w.-]+$/u.test(img.title)){img.dataset.srSourceTitle=img.title;img.removeAttribute('title');}img.setAttribute('role','button');img.setAttribute('aria-haspopup','dialog');img.setAttribute('aria-label',(uk?'Збільшити ілюстрацію: ':'Enlarge image: ')+(img.alt||String(i+1)));
    img.dataset.srGalleryIndex=String(i);
   }
   // One delegated click and keyboard handler replaces two listeners per image.
   const openImage=img=>{
    const i=Number(img.dataset.srGalleryIndex);if(dlg.open||!Number.isInteger(i)||imgs[i]!==img||!img.getClientRects().length)return;
    active=img;dlg.showModal();document.documentElement.classList.add('sr-gallery-open');locked=true;show(i);close.focus({preventScroll:true});requestAnimationFrame(measure);
   };
   main.addEventListener('click',e=>{const img=e.target.closest('img[data-sr-gallery-index]');if(img)openImage(img);});
   main.addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;const img=e.target.closest('img[data-sr-gallery-index]');if(img){e.preventDefault();openImage(img);}});
   // Remove only graphical label text actually repeated in the localized SVG.
   // Keep the source in the DOM as the accessible description; clinical notes
   // and incomplete/missing graphics remain visible without modification.
   if(uk){
    const normalize=s=>(s||'').normalize('NFKC').toLocaleLowerCase('uk').replace(/[\s\p{P}\p{S}]+/gu,'');
    const cache=new Map(),svgQueue=assetQueue(3);
    function svgText(url){if(!cache.has(url))cache.set(url,svgQueue(()=>fetch(url).then(r=>{if(!r.ok)throw Error();return r.text();})).then(raw=>{
      const doc=new DOMParser().parseFromString(raw,'image/svg+xml');
      return normalize([...doc.querySelectorAll('text')].map(n=>n.textContent).join(' '));
    }).catch(()=>''));return cache.get(url);}
    let legendId=0;
    for(const legend of main.querySelectorAll('.sr-figure-legend,.ua-clinical-editorial')){
     if(legend.closest('[data-clinical-warning]')||legend.querySelector('[data-clinical-warning]'))continue;
     const value=legend.textContent.split(/Позначення\s*:/i).slice(1).join(':').trim();
     if(!value||!/[А-ЯІЇЄҐа-яіїєґ]/.test(value))continue;
     if(legend.matches('.ua-clinical-editorial')&&!/^Позначення\s*:/i.test(legend.textContent.trim()))continue;
     const image=[...legend.parentElement.children].find(n=>n.matches('img[data-ao-localized-svg]'));
     const url=image&&localImage(image.dataset.aoLocalizedSvg);if(!url)continue;
     const fragments=value.split(/;\s*|\s+[—–]\s+/).map(normalize).filter(Boolean);
     if(!fragments.length)continue;
     svgText(url).then(labels=>{
      if(!labels||!fragments.every(t=>labels.includes(t)))return;
      const hide=()=>{if(!image.complete||!image.naturalWidth||legend.closest('[data-clinical-warning]'))return;
       if(!legend.id){do{legend.id='sr-duplicate-legend-'+(++legendId);}while(document.querySelectorAll('#'+legend.id).length>1);}
       const ids=new Set((image.getAttribute('aria-describedby')||'').split(/\s+/).filter(Boolean));ids.add(legend.id);image.setAttribute('aria-describedby',[...ids].join(' '));// The matched translation can resolve after a step deep link has landed.
       // Keep the exact viewport anchor only while it is still at the requested
       // inset. Never scroll back to the heading once the reader moved away.
       const target=location.hash&&document.getElementById(location.hash.slice(1));
       const pinned=target?.classList?.contains('sr-procedure-section')&&
         (legend.compareDocumentPosition(target)&Node.DOCUMENT_POSITION_FOLLOWING)&&
         Math.abs(target.getBoundingClientRect().top-parseFloat(getComputedStyle(target).scrollMarginTop))<=2;
       const oldTop=pinned?target.getBoundingClientRect().top:0;
       legend.dataset.srDuplicateLabels='true';
       if(pinned){
        const shift=target.getBoundingClientRect().top-oldTop;
        if(Math.abs(shift)>=1)window.scrollBy({top:shift,behavior:'instant'});
       }
      };
      image.addEventListener('load',hide,{once:true});hide();
      image.addEventListener('error',()=>{delete legend.dataset.srDuplicateLabels;},{once:true});
     });
    }
   }
   // Retire the old button only after its associated image can open the new gallery.
   // Nonduplicate clinical labels and captions stay visible.
   for(const img of imgs){
    let node=img.nextElementSibling;
    while(node&&!node.matches('img,article,section,div,h1,h2,h3,h4,ul,ol,table')){
     if(node.matches('.ao-l14-image-button,.sr-figure-open,.ua-source-alt'))node.dataset.srRedundant='true';
     if(node.matches('.ao-v82-controls')&&localImage(img.dataset.aoOriginalPng)&&localImage(img.dataset.aoLocalizedSvg))node.dataset.srRedundant='true';
     node=node.nextElementSibling;
    }
   }
  }
 }

 // R37: place a verified illustration discrepancy next to the actual method,
 // not above the entire treatment directory. Never remove the clinical warning.
 for(const note of main.querySelectorAll('.sr-verified-mismatch')){
  const cards=[...main.querySelectorAll('.sr-method-card')];
  const matching=cards.filter(card=>[...card.querySelectorAll('h2,h3,h4')].some(h=>/мостоподібн|bridge plat/i.test(h.textContent)));
  if(matching.length===1){
   const card=matching[0],cta=card.querySelector('.sr-method-cta');
   if(cta){cta.before(note);}else card.append(note);
  }
 }
 // Source article indexes use nested headers and duplicate Read more links.
 // Convert only cards with one unambiguous article target, preserving all
 // other links and the associated medical image.
 for(const card of main.querySelectorAll('article[data-offset]')){
  const title=card.querySelector('header h2');if(!title)continue;
  const links=[...card.querySelectorAll('a[href]')].filter(a=>/^(Докладніше|Детальніше|Read more|Learn more|See details)$/i.test(a.textContent.trim()));
  if(!links.length||new Set(links.map(a=>a.href)).size!==1)continue;
  card.classList.add('sr-related-card');const primary=links.find(a=>a.closest('footer'))||links[links.length-1];
  primary.classList.add('sr-button','sr-primary','sr-related-cta');primary.textContent=uk?'Відкрити статтю':'Open article';
  primary.setAttribute('aria-label',(uk?'Відкрити статтю: ':'Open article: ')+title.textContent.trim());
  const arrow=document.createElement('span');arrow.className='sr-link-arrow';arrow.setAttribute('aria-hidden','true');arrow.innerHTML=glyphs.right;primary.append(arrow);
  for(const a of links)if(a!==primary)a.dataset.srRedundant='true';
 }
 // Only exact duplicate page headings are removed from the reading flow.
 const pageTitle=document.querySelector('body > header h1')?.textContent.trim();
 if(pageTitle)for(const h of main.querySelectorAll('h1'))if(h.textContent.trim()===pageTitle)h.dataset.srRedundant='true';
}
const bar=document.querySelector('.ao-l14-bar');
if(bar&&!bar.querySelector('.sr-toolbar-details')){
const details=document.createElement('details');details.className='sr-toolbar-details';const summary=document.createElement('summary');summary.textContent=lang==='uk'?'Налаштування читання':'Reading settings';details.append(summary);[...bar.children].forEach(n=>details.append(n));bar.append(details);
bar.querySelectorAll('.ao-l14-actions a').forEach(a=>{if(/^(Зміст|Пошук|Contents|Search|EN\s*·)/i.test(a.textContent.trim()))a.dataset.srRedundant='true';});
}
if(main&&!bar&&lang==='en'){
 const panel=document.createElement('details');panel.className='sr-toolbar-details sr-reader-tools';const summary=document.createElement('summary');summary.textContent='Reading settings';const controls=document.createElement('div');controls.className='sr-reading-controls';const value=document.createElement('span');value.setAttribute('aria-live','polite');
 const font=()=>[15,17,19,21,23].includes(read().font)?read().font:17;
 const update=n=>{document.documentElement.style.setProperty('--ao-reading-font',n+'px');value.textContent=n+' px';};
 for(const [label,delta,name] of [['A−',-2,'Decrease font size'],['A+',2,'Increase font size']]){const b=document.createElement('button');b.type='button';b.textContent=label;b.setAttribute('aria-label',name);b.onclick=()=>{const n=Math.min(23,Math.max(15,font()+delta));try{localStorage.setItem(key,JSON.stringify({...read(),font:n}));}catch{}update(n);};controls.append(b);if(delta<0)controls.append(value);}
 panel.append(summary,controls);main.before(panel);update(font());
}
const tabs=document.querySelector('.sr-module-tabs');
if(tabs){
const links=[...tabs.querySelectorAll('a[href^="#"]')],panels=links.map(a=>document.getElementById(a.hash.slice(1))).filter(Boolean);
const langLink=document.querySelector('.sr-language');
function show(id,restore=false){
 let targetId=id;try{targetId=decodeURIComponent(id);}catch{}
 const target=document.getElementById(targetId),card=target?.matches('.sr-card')?target:null,resource=target?.matches('details.sr-resource')?target:null;
 const section=target?.closest('.sr-section');if(section)id=section.id;
 if(!panels.some(p=>p.id===id))id=panels[0]?.id;
 panels.forEach(p=>p.hidden=p.id!==id);
 links.forEach(a=>{if(a.hash==='#'+id)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');});
 document.querySelectorAll('.sr-card[data-return-target]').forEach(n=>n.removeAttribute('data-return-target'));
 if(card)card.dataset.returnTarget='true';if(resource)resource.open=true;
 if(restore&&(card||resource))requestAnimationFrame(()=>target.scrollIntoView({block:card?'center':'start',behavior:'auto'}));
 if(langLink){const url=new URL(langLink.href);url.hash=card?.id||resource?.id||id||'';langLink.href=url.href;}
 document.dispatchEvent(new Event('sr-route-change'));
}
show(location.hash.slice(1),true);links.forEach(a=>a.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(location.hash!==a.hash)history.pushState(null,'',a.hash);show(a.hash.slice(1));}));addEventListener('hashchange',()=>show(location.hash.slice(1),true));addEventListener('popstate',()=>show(location.hash.slice(1),true));
}
// R42: preserve expanded topic and anatomical group across UA/EN, reload and back.
const directory=document.querySelector('.sr-grouped-directory');
if(directory){
 const language=document.querySelector('.sr-language');
 const groups=[...directory.querySelectorAll(':scope > details.sr-directory-group')];
 function selected(){
  let id;try{id=decodeURIComponent(location.hash.slice(1));}catch{return null;}
  const target=document.getElementById(id);return target&&directory.contains(target)?target:null;
 }
 function syncDirectory(restore=true){
  const target=selected();
  if(restore&&target){
   let item=target;
   while(item&&directory.contains(item)){if(item.matches('details'))item.open=true;item=item.parentElement;}
  }
  if(language){const url=new URL(language.href);url.hash=target?.id||'';language.href=url.href;}
 }
 function setDirectoryHash(id){
  const url=new URL(location.href);url.hash=id||'';history.replaceState(history.state,'',url.href);syncDirectory(false);
 }
 for(const group of groups){
  group.querySelector(':scope > summary').addEventListener('click',e=>{
   e.preventDefault();const willOpen=!group.open;
   groups.forEach(n=>n.open=n===group&&willOpen);
   setDirectoryHash(willOpen?group.id:'');
  });
  for(const region of group.querySelectorAll('.sr-directory-region')){
   region.querySelector(':scope > summary').addEventListener('click',e=>{
    e.preventDefault();const willOpen=!region.open;
    group.querySelectorAll('.sr-directory-region').forEach(n=>n.open=n===region&&willOpen);
    setDirectoryHash(willOpen?region.id:group.id);
   });
  }
 }
 syncDirectory();window.addEventListener('hashchange',()=>syncDirectory());window.addEventListener('popstate',()=>syncDirectory());window.addEventListener('pageshow',()=>syncDirectory());
}
// R37: deliberate single-finger horizontal swipes on the reading surface.
// Keep the OS edge-back gesture, vertical scrolling, pinch and image viewer native.
if(mainLandmark){
 let touch=null,ignoreClickUntil=0;
 const excluded='a,button,input,select,textarea,label,summary,details,img,svg,canvas,video,table,pre,code,[contenteditable],.sr-table-scroll,.sr-gallery,.sr-owner-atlas,.sr-quick-panel,.sr-tappable-image';
 const cancel=()=>{touch=null;};
 mainLandmark.addEventListener('touchstart',e=>{
  cancel();if(e.touches.length!==1||e.target.closest(excluded)||window.visualViewport?.scale>1.05||document.querySelector('.sr-gallery[open]'))return;
  const p=e.touches[0],w=document.documentElement.clientWidth;
  if(p.clientX<28||p.clientX>w-28||window.getSelection()?.toString())return;
  touch={id:p.identifier,x:p.clientX,y:p.clientY,time:performance.now(),vertical:false};
 },{passive:true});
 mainLandmark.addEventListener('touchmove',e=>{
  if(!touch)return;if(e.touches.length!==1){cancel();return;}
  const p=e.touches[0],dx=Math.abs(p.clientX-touch.x),dy=Math.abs(p.clientY-touch.y);
  if(dy>22&&dy>dx*1.1)touch.vertical=true;
 },{passive:true});
 mainLandmark.addEventListener('touchcancel',cancel,{passive:true});
 mainLandmark.addEventListener('touchend',e=>{
  const start=touch;cancel();if(!start||start.vertical||e.touches.length||window.getSelection()?.toString()||document.querySelector('.sr-gallery[open]'))return;
  const p=[...e.changedTouches].find(t=>t.identifier===start.id);if(!p)return;
  const dx=p.clientX-start.x,dy=p.clientY-start.y;
  if(performance.now()-start.time>700||Math.abs(dx)<Math.max(85,Math.min(150,innerWidth*.23))||Math.abs(dx)<Math.abs(dy)*2.2)return;
  const direction=dx<0?1:-1;
  const nav=document.querySelector('.sr-module-tabs');
  const articleTabs=document.querySelector('.sr-article-tabs');
  const procedure=document.querySelector('.sr-procedure-nav');
  let action=null;
  if(nav){
   const links=[...nav.querySelectorAll('a')],i=links.findIndex(a=>a.getAttribute('aria-current')==='true');action=links[i+direction]||null;
  }else if(procedure){
   const buttons=procedure.querySelectorAll('button');const b=buttons[direction>0?1:0];if(b&&!b.disabled)action=b;
  }else if(articleTabs){
   const links=[...articleTabs.querySelectorAll('a')],i=links.findIndex(a=>a.getAttribute('aria-current')==='page');
   if(i>=0)action=links[i+direction]||null;
  }
  if(!action&&direction<0&&!nav&&!procedure)action=document.querySelector('.sr-back[href]');
  if(!action)return;
  ignoreClickUntil=performance.now()+350;action.click();
 },{passive:true});
 mainLandmark.addEventListener('click',e=>{if(performance.now()<ignoreClickUntil&&e.isTrusted){e.preventDefault();e.stopPropagation();}},true);
}
// R39: remove the separate editorial caution panel from every clinical page.
// Keep genuine safety notes in the clinical flow; retain any unclassified
// substantive editorial material within the existing closed author/source panel.
if(main){
 const header=document.querySelector('body > header');
 const sourceArchive=()=>{
  if(!header)return null;
  let credits=header.querySelector('.sr-credits');
  if(!credits){credits=document.createElement('details');credits.className='sr-credits';const summary=document.createElement('summary');summary.textContent=uk?'Джерело та автори':'Source and authors';credits.append(summary);header.append(credits);}
  let archive=credits.querySelector('.sr-source-provenance');
  if(!archive){archive=document.createElement('div');archive.className='sr-source-provenance';credits.append(archive);}
  return archive;
 };
 for(const aside of main.querySelectorAll('.ua-editorial')){
  if(aside.matches('[data-clinical-warning]')){aside.classList.remove('ua-editorial');continue;}
  for(const warning of aside.querySelectorAll('[data-clinical-warning]')){
   if(warning.parentElement.closest('[data-clinical-warning]'))continue;
   aside.before(warning);
  }
  // An editorial panel is not a medical section. Preserve any remaining
  // material without displaying a separate caution card.
  const remaining=[...aside.childNodes].filter(n=>n.nodeType===3?!!n.textContent.trim():n.nodeType===1&&!n.matches('h2,h3,h4')&&!n.dataset.srRedundant);
  if(remaining.length){
   const archive=sourceArchive();
   if(!archive)continue;
   const group=document.createElement('div');group.className='sr-editorial-archive';
   group.append(...remaining);archive.append(group);
  }
  aside.dataset.srRedundant='true';aside.dataset.srEditorialPanel='true';
 }
 for(const note of main.querySelectorAll('.sr-verified-mismatch,.sr-image-caution')){
  if(note.closest('[data-clinical-warning]'))continue;
  // The source-description discrepancy remains accessible, but is not
  // a separate card in the treatment pathway. The technique title is unchanged.
  const archive=sourceArchive();if(!archive)continue;
  const copy=document.createElement('p');copy.textContent=note.textContent.trim();archive.append(copy);
  note.dataset.srRedundant='true';note.dataset.srEditorialPanel='true';
 }
 for(const aside of main.querySelectorAll('aside.editorial-note')){
  if(aside.matches('[data-clinical-warning]')||aside.querySelector('[data-clinical-warning],img,table'))continue;
  const content=[...aside.children].filter(n=>!n.matches('h2,h3,h4')&&!n.dataset.srRedundant);
  const direct=[...aside.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim();
  if(!content.length&&!direct&&aside.querySelector('[data-sr-technical]'))aside.dataset.srRedundant='true';
 }
}
// Use one SVG chevron for the entire disclosure system. Existing native
// details behavior and accessible names are preserved.
for(const summary of document.querySelectorAll('.sr-resource>summary,.sr-credits>summary,.sr-toolbar-details>summary,.sr-method-meta>summary,.sr-availability-note>summary,.ao-l16-toc>summary')){
 if(summary.querySelector('.sr-disclosure-icon'))continue;
 const icon=document.createElement('span');icon.className='sr-disclosure-icon';icon.setAttribute('aria-hidden','true');icon.innerHTML=glyphs.right;
 summary.append(icon);
}
// R41: real return routes and source-specific editorial cleanup.
if(main){
 const sourceArticle='https://www.drshlemko.com/2026/05/paediatric-fractures-dislocations-and.html';
 const diagnosis=document.querySelector('.sr-article-tabs a:first-child[href]')||document.querySelector('.sr-steps .sr-step:nth-child(2)[href]');
 const back=document.querySelector('.sr-article-nav .sr-back[href]');
 for(const node of main.querySelectorAll('[data-action="Back Navigation"]')){
  const label=(node.dataset.label||node.textContent).trim();
  const isDiagnosis=/^(?:Go to diagnosis|Back to diagnosis|(?:Перейти |Повернутися )?до ді[ая]гнозу)$/iu.test(label);
  const isReference=/^(?:Go to reference|Back to reference|Перейти до джерела|До клінічних матеріалів)$/iu.test(label);
  if(!isDiagnosis&&!isReference)continue;
  const destination=isDiagnosis?(diagnosis||back):back;
  if(!destination){node.dataset.srRedundant='true';continue;}
  const link=document.createElement('a');link.className='sr-button sr-article-return';link.href=destination.href;
  link.dataset.srReturn=isDiagnosis?'diagnosis':'reference';
  link.textContent=isDiagnosis?(uk?'До діягнозу':'Back to diagnosis'):(uk?'До клінічних матеріалів':'Back to clinical resources');
  node.replaceWith(link);
 }
 // Pure source/packaging notes are not clinical content. Preserve all
 // original source bytes, all linked content and explicit clinical warnings.
 for(const node of main.querySelectorAll('aside.editorial-note,.editorial-note,.ua-clinical-editorial')){
  if(node.closest('[data-clinical-warning]')||node.querySelector('img,table,a,[data-clinical-warning]'))continue;
  const value=node.textContent.replace(/\s+/g,' ').trim();
  if(/^(?:Редакційна примітка\s*:\s*)?(?:Таблиця строків зрощення у джерелі подана як ілюстрація|The healing times table is provided as an illustration)/iu.test(value)&&/ZIP V14|реєстрі|archive/i.test(value)){
   node.dataset.srRedundant='true';node.dataset.srTechnical='true';continue;
  }
  if(node.matches('aside.editorial-note')&&/^(?:Редакційна примітка\s*:\s*)?(?:Графічні файли не замінено|Original image preserved|Working translation)\.?$/iu.test(value)){
   node.dataset.srRedundant='true';node.dataset.srTechnical='true';
  }
 }
 // The AO PDF was visually checked column-by-column; empty cells remain
 // empty (shown as an em dash). Do not equate return to school with union.
 if(/\/further-reading\/healing-times(?:\.uk)?\.html$/.test(location.pathname)){
  const rows=[
   ['Фаланги кисті','Phalanges','','',10,'Контрольована мобілізація','Controlled mobilisation','20',''],
   ['П’ясткові кістки II–IV','Metacarpals II–IV','','',10,'Контрольована мобілізація','Controlled mobilisation','20',''],
   ['I п’ясткова кістка','First metacarpal','','',14,'','','','28'],
   ['Променева кістка','Radius','Дистальний відділ','Distal',21,'Відносна іммобілізація за стабільного перелому','Relative immobilisation if stable','','35'],
   ['Променева кістка','Radius','Діяфіз','Shaft',42,'Скоротити строк у дітей до 6 років','Shorten if age under 6','','56'],
   ['Променева кістка','Radius','Шийка','Neck',20,'Раніша мобілізація за стабільності','Mobilise earlier if stable or stabilised','35',''],
   ['Ліктьова кістка','Ulna','Дистальний відділ','Distal',21,'Відносна іммобілізація за стабільного перелому','Relative immobilisation if stable','','35'],
   ['Ліктьова кістка','Ulna','Діяфіз','Shaft',42,'Скоротити строк у дітей до 6 років','Shorten if age under 6','','56'],
   ['Ліктьова кістка','Ulna','Проксимальний відділ','Proximal',21,'','','','35'],
   ['Плечова кістка','Humerus','Надвиростковий','Supracondylar',21,'Достатньо також після репозиції та фіксації спицями','Also after reduction and wiring','35',''],
   ['Плечова кістка','Humerus','Латеральний виросток','Lateral condyle',28,'Можливе повільне зрощення','May heal slowly','','42'],
   ['Плечова кістка','Humerus','Медіальний надвиросток','Medial epicondyle',21,'Мобілізація можлива до рентгенологічного зрощення','Mobilisation may precede radiographic union','35',''],
   ['Плечова кістка','Humerus','Діяфіз','Shaft',42,'Скоротити строк у дітей до 6 років','Shorten if age under 6','','70'],
   ['Плечова кістка','Humerus','Проксимальний відділ','Proximal',21,'Обережна мобілізація під час зрощення','Gentle mobilisation during healing','35',''],
   ['Ключиця','Clavicle','','',21,'','','','35'],
   ['Таз','Pelvis','','',42,'','','42','84'],
   ['Стегнова кістка','Femur','Проксимальний відділ','Proximal',42,'Зазвичай фіксують','Generally fixed','42','84'],
   ['Стегнова кістка','Femur','Діяфіз','Shaft',42,'Скоротити строк у дітей до 6 років','Shorten if age under 6','42','84'],
   ['Стегнова кістка','Femur','Дистальний відділ','Distal',42,'','','42','84'],
   ['Великогомілкова кістка','Tibia','Проксимальний відділ','Proximal',42,'','','35|cast','56'],
   ['Великогомілкова кістка','Tibia','Діяфіз','Shaft',42,'','','28|cast','56'],
   ['Великогомілкова кістка','Tibia','Дистальний епіфіз','Distal epiphysis',35,'','','21|cast','56'],
   ['Малогомілкова кістка','Fibula','Діяфіз','Shaft',0,'За ізольованого ушкодження','Isolated injury','immediate','21'],
   ['Гомілковостопний суглоб','Ankle','','','0–21','За стабільного ушкодження','If stable','immediate','35'],
   ['Стопа','Foot','Плеснові кістки','Metatarsals',21,'Скоротити строк у дітей до 6 років','Shorten if age under 6','','35'],
   ['Стопа','Foot','Фаланги','Phalanges',14,'','','','21']
  ];
  const figure=main.querySelector('img[data-image-id="ab501f1f42c58dc15597"],img[title="00_Essential_Concepts_Ped_Fracturecare_X080_i020"],img[data-sr-source-title="00_Essential_Concepts_Ped_Fracturecare_X080_i020"]');
  if(figure){
   const block=document.createElement('div');block.className='sr-healing-reference';
   const title=document.createElement('h3');title.textContent=uk?'Орієнтовні строки (дні)':'Approximate intervals (days)';block.append(title);
   const scroll=document.createElement('div');scroll.className='sr-table-scroll';scroll.tabIndex=0;scroll.setAttribute('role','region');scroll.setAttribute('aria-label',title.textContent);
   const table=document.createElement('table');table.dataset.srHealingTable='true';const thead=table.createTHead(),header=thead.insertRow();
   for(const label of uk?['Кістка / ділянка','Тип / сегмент','Іммобілізація','Навантаження','Повернення до спорту','Особливості']:['Bone / region','Type / segment','Immobilisation','Weight bearing','Return to sport','Notes']){const cell=document.createElement('th');cell.scope='col';cell.textContent=label;header.append(cell);}
   const body=table.createTBody();const format=v=>v==='immediate'?(uk?'Негайно':'Immediate'):String(v).includes('|cast')?String(v).replace('|cast',uk?' у ґіпсі':' in cast'):v===''?'—':String(v);
   for(const r of rows){const tr=body.insertRow();for(const value of [r[uk?0:1],r[uk?2:3],r[4],r[7],r[8],r[uk?5:6]])tr.insertCell().textContent=format(value);}
   scroll.append(table);block.append(scroll);
   const clinical=document.createElement('p');clinical.textContent=uk?'Строки орієнтовні; рішення про навантаження і спорт залежать від стабільности перелому, клінічного стану та контрольного обстеження.':'Intervals are approximate; loading and return to sport depend on fracture stability, clinical findings and follow-up.';block.append(clinical);
   const link=document.createElement('a');link.className='sr-button';link.href=sourceArticle;link.rel='noopener noreferrer';link.textContent=uk?'Вікова таблиця лікування дитячих переломів — В. Шлемко':'Age-stratified paediatric fracture management — V. Shlemko';block.append(link);
   const container=figure.parentElement;container.before(block);
   const original=document.createElement('details');original.className='sr-resource sr-healing-original';const summary=document.createElement('summary');summary.textContent=uk?'Ілюстрація AO':'AO illustration';original.append(summary);container.before(original);original.append(container);
   for(const n of main.querySelectorAll('.ua-clinical-editorial'))if(/^Уточнення до рисунка\s*:\s*Дрібні написи та частково перекриті клітинки/iu.test(n.textContent.trim())){n.dataset.srRedundant='true';n.dataset.srTechnical='true';}
  }
 }
}

// R42: shared chevrons for resource links, including dynamically inserted controls.
for(const link of document.querySelectorAll('.sr-resource li > a[href],.sr-topic[href]')){
 if(link.querySelector('.sr-link-arrow'))continue;
 const arrow=document.createElement('span');arrow.className='sr-link-arrow';arrow.setAttribute('aria-hidden','true');arrow.innerHTML=glyphs.right;link.append(arrow);
}
for(const summary of document.querySelectorAll('.sr-resource > summary')){
 if(summary.querySelector('.sr-disclosure-icon'))continue;
 const arrow=document.createElement('span');arrow.className='sr-disclosure-icon';arrow.setAttribute('aria-hidden','true');arrow.innerHTML=glyphs.right;summary.append(arrow);
}
// R51: one shared observer for the entire table surface.
const tableUpdates=new Map();
const tableObserver=window.ResizeObserver?new ResizeObserver(entries=>{const updates=new Set(entries.map(e=>tableUpdates.get(e.target)).filter(Boolean));for(const update of updates)update();}):null;
if(!tableObserver)addEventListener('resize',()=>{for(const update of new Set(tableUpdates.values()))update();},{passive:true});
// R48: use a single scroll wrapper and semantic naming across every table surface.
for(const [index,table] of [...document.querySelectorAll('main table')].entries()){
 if(table.parentElement?.closest('table'))continue;
 let wrap=table.closest('.sr-table-scroll,.sr-table');
 if(!wrap){wrap=document.createElement('div');table.before(wrap);wrap.append(table);}
 wrap.classList.add('sr-table-scroll');
 const label=table.caption?.textContent.trim()||table.getAttribute('aria-label')||(uk?'Таблиця ':'Table ')+(index+1);
 const update=()=>{
  const overflow=wrap.scrollWidth>wrap.clientWidth+2;
  wrap.classList.toggle('sr-table-overflow',overflow);
  if(overflow){wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label',label);}
  else if(document.activeElement!==wrap){wrap.removeAttribute('tabindex');wrap.removeAttribute('role');wrap.removeAttribute('aria-label');}
 };
 tableUpdates.set(wrap,update);tableUpdates.set(table,update);if(tableObserver){tableObserver.observe(wrap);tableObserver.observe(table);}
 wrap.addEventListener('blur',update);update();
}
// Protected clinical cautions take precedence over legacy presentation flags.
for(const warning of document.querySelectorAll('main [data-clinical-warning]')){
 for(let n=warning;n&&n!==mainLandmark;n=n.parentElement){
  delete n.dataset.srRedundant;delete n.dataset.srTechnical;delete n.dataset.srEditorialPanel;delete n.dataset.srAutoAlt;delete n.dataset.srDuplicateLabels;
 }
}
// Loading indicators never block the article or alter source image dimensions.
const rootElement=document.documentElement;
const imageRoot=document.querySelector('main');
if(imageRoot){
 const updateImage=img=>{if(!img.matches('img[src],img[srcset]'))return;img.toggleAttribute('data-sr-image-loading',!img.complete);};
 const finishImage=e=>{if(e.target.tagName==='IMG')e.target.removeAttribute('data-sr-image-loading');};
 imageRoot.addEventListener('load',finishImage,true);imageRoot.addEventListener('error',finishImage,true);
 for(const img of imageRoot.querySelectorAll('img'))updateImage(img);
 if(typeof MutationObserver==='function')new MutationObserver(records=>{for(const r of records){
  if(r.type==='attributes')updateImage(r.target);
  else for(const n of r.addedNodes)if(n.nodeType===1){if(n.tagName==='IMG')updateImage(n);for(const img of n.querySelectorAll('img'))updateImage(img);}
 }}).observe(imageRoot,{subtree:true,childList:true,attributes:true,attributeFilter:['src','srcset']});
}
let pendingTimer;
const clearPending=()=>{rootElement.classList.remove('sr-page-pending','sr-booting');clearTimeout(pendingTimer);};
addEventListener('pageshow',clearPending);
document.addEventListener('click',e=>{
 if(e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
 const a=e.target.closest('a[href]');if(!a||a.hasAttribute('download')||(a.target&&a.target!=='_self'))return;
 const dest=safeURL(a.href);if(readerPath(dest)===null||dest.pathname===location.pathname)return;
 rootElement.classList.add('sr-page-pending');clearTimeout(pendingTimer);pendingTimer=setTimeout(clearPending,10000);
});
localizeChrome();document.dispatchEvent(new Event('sr-route-change'));consumeReadingPosition();
rootElement.classList.add('sr-ui-ready');rootElement.classList.remove('sr-booting');
}
function init(){
const quick=document.querySelector('.sr-quick-panel');let current=null;
const artwork=document.querySelector('.sr-owner-art'),fallback=document.querySelector('[data-map-fallback]'),atlas=document.querySelector('.sr-owner-atlas');
const dual=document.querySelector('.sr-dual-atlas');
const uk=document.documentElement.lang!=='en';
const language=document.querySelector('.sr-top .sr-language');
const motion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';
function modelFailure(){
 document.documentElement.classList.add('sr-art-unavailable');if(fallback)fallback.open=true;
}
if(artwork&&fallback){artwork.addEventListener('error',modelFailure);if(artwork.complete&&!artwork.naturalWidth)modelFailure();}
if(dual&&artwork){
 const buttons=[...dual.querySelectorAll('.sr-model-switch button')],status=dual.querySelector('.sr-model-status');
 const visibleStatus=document.createElement('div');visibleStatus.className='sr-model-error';visibleStatus.hidden=true;visibleStatus.setAttribute('role','status');dual.querySelector('.sr-map-intro').after(visibleStatus);
 let models={};try{models=JSON.parse(dual.dataset.models||'{}');}catch{}
 let request=0,desired=null;
 function stored(){const value=preference(modelKey)||desired||document.documentElement.dataset.srPreferredModel;return value==='girl'?'girl':'boy';}
 function selectModel(name,persist=true){
  const model=models[name];if(!model)return;
  desired=name;
  if(persist){rememberPreference(modelKey,name);document.documentElement.dataset.srPreferredModel=name;}
  const ticket=++request;
  const modelUrl=new URL(model.src,document.baseURI).href;
  dual.dataset.pendingModel=name;dual.setAttribute('aria-busy','true');visibleStatus.hidden=true;
  const finish=()=>{delete dual.dataset.pendingModel;dual.removeAttribute('aria-busy');};
  const applyModel=()=>{
   if(ticket!==request)return;
   if(artwork.src!==modelUrl)artwork.src=model.src;
   artwork.alt=model.alt;dual.dataset.selectedModel=name;
   for(const [zone,point] of Object.entries(model.joints)){
    const g=dual.querySelector('[data-leader="'+zone+'"]');if(!g)continue;
    const [x,y]=point;g.querySelector('path').setAttribute('d','M'+x+' '+y+' L'+g.dataset.endX+' '+g.dataset.endY);g.querySelector('circle').setAttribute('cx',x);g.querySelector('circle').setAttribute('cy',y);
   }
   buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.model===name)));
   document.documentElement.dataset.srPreferredModel=name;
   if(status)status.textContent=model.alt;
   document.documentElement.classList.remove('sr-art-unavailable');if(fallback)fallback.open=false;
   visibleStatus.hidden=true;finish();positionPanel();
  };
  const failure=()=>{
   if(ticket!==request)return;finish();
   if(!artwork.complete||!artwork.naturalWidth)modelFailure();
   visibleStatus.replaceChildren();visibleStatus.append(uk?'Не вдалося завантажити модель. ':'Could not load the model. ');
   const retry=document.createElement('button');retry.type='button';retry.className='sr-button';retry.textContent=uk?'Повторити':'Retry';retry.onclick=()=>selectModel(name,false);visibleStatus.append(retry);visibleStatus.hidden=false;
   if(status)status.textContent=visibleStatus.textContent;
  };
  if(modelUrl===artwork.src&&artwork.complete&&artwork.naturalWidth){applyModel();return;}
  const preload=new Image();preload.onload=applyModel;preload.onerror=failure;preload.src=modelUrl;
 }
 buttons.forEach(b=>b.addEventListener('click',()=>selectModel(b.dataset.model)));
 selectModel(stored(),false);
 addEventListener('storage',e=>{if(e.key===modelKey){const name=stored();if(name!==desired||name!==dual.dataset.selectedModel)selectModel(name,false);}});
 addEventListener('pageshow',()=>{if(stored()!==dual.dataset.selectedModel)selectModel(stored(),false);});
}
function zoneHash(){
 const m=location.hash.match(/^#(?:map|zone)-([a-z-]+)$/);return m?m[1]:null;
}
function rememberZone(zone){
 if(!atlas)return;
 const url=new URL(location.href);
 if(zone)url.hash='map-'+zone;else if(zoneHash())url.hash='';else return;
 try{if(url.href!==location.href)history.replaceState(history.state,'',url.href);}catch{}
 if(language){const to=new URL(language.href);to.hash=zone?'map-'+zone:'';language.href=to.href;}
}
function reset(){
 document.querySelectorAll('.sr-zone').forEach(n=>{n.removeAttribute('aria-current');if(n.hasAttribute('aria-expanded'))n.setAttribute('aria-expanded','false');});
 document.querySelectorAll('.sr-zone-group').forEach(n=>n.removeAttribute('data-selected'));
 document.querySelectorAll('[data-leader]').forEach(n=>n.removeAttribute('data-active'));
 if(quick)quick.hidden=true;atlas?.classList.remove('sr-selection-open');
}
function closeZone(restoreFocus=false,remember=true){
 const previous=current;reset();current=null;if(remember)rememberZone(null);
 if(restoreFocus)previous?.focus({preventScroll:true});
}
function openZone(a,{focus=true,remember=true}={}){
 const target=document.getElementById('zone-'+a.dataset.zone);if(!target)return;
 reset();current=a;
 a.setAttribute('aria-current','location');target.setAttribute('data-selected','true');
 if(quick&&a.classList.contains('sr-owner-zone')){
  a.setAttribute('aria-expanded','true');
  document.querySelector('[data-leader="'+a.dataset.zone+'"]')?.setAttribute('data-active','true');
  const heading=quick.querySelector('h2'),links=quick.querySelector('.sr-quick-links');heading.textContent=target.querySelector('h2').textContent;
  links.replaceChildren(...[...target.querySelectorAll('.sr-region')].map(n=>{const link=n.cloneNode(true);link.className='sr-quick-link';const arrow=link.querySelector('span[aria-hidden]');if(arrow)arrow.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>';return link;}));
  quick.hidden=false;atlas?.classList.add('sr-selection-open');positionPanel();
  if(focus)heading.focus({preventScroll:true});
  if(focus&&window.self!==window.top&&quick.getBoundingClientRect().bottom>innerHeight)quick.scrollIntoView({behavior:motion(),block:'nearest'});
 }else if(focus){target.tabIndex=-1;target.focus({preventScroll:true});}
 if(remember)rememberZone(a.dataset.zone);
}
document.querySelectorAll('.sr-zone').forEach(a=>a.addEventListener('click',e=>{
 if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
 if(!document.getElementById('zone-'+a.dataset.zone))return;
 if(quick&&a.classList.contains('sr-owner-zone'))e.preventDefault();
 if(current===a&&quick&&!quick.hidden){closeZone(true);return;}
 openZone(a);
}));
function positionPanel(){
 if(!quick||quick.hidden||!current||!atlas)return;
 const r=atlas.getBoundingClientRect(),a=current.getBoundingClientRect();
 const top=Math.max(8,Math.min(r.height-quick.offsetHeight-8,a.top-r.top));quick.style.setProperty('--sr-panel-top',top+'px');
}
addEventListener('resize',positionPanel);
if(typeof ResizeObserver==='function'&&atlas&&quick){const observer=new ResizeObserver(positionPanel);observer.observe(atlas);observer.observe(quick);}
document.addEventListener('pointerdown',e=>{
 if(!quick||quick.hidden||quick.contains(e.target)||e.target.closest('.sr-zone,.sr-model-switch,.sr-top'))return;
 closeZone(false);
});
quick?.querySelector('.sr-quick-close')?.addEventListener('click',()=>closeZone(true));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&quick&&!quick.hidden){e.preventDefault();closeZone(true);}});
function restoreZone(){
 if(!atlas)return;
 const zone=zoneHash(),a=zone&&[...atlas.querySelectorAll('.sr-zone')].find(n=>n.dataset.zone===zone);
 if(a&&current!==a)openZone(a,{focus:false,remember:false});else if(!a&&current)closeZone(false,false);
 if(a&&location.hash.startsWith('#zone-'))rememberZone(zone);
 if(language){const to=new URL(language.href);to.hash=a?'map-'+zone:'';language.href=to.href;}
}
addEventListener('pageshow',restoreZone);addEventListener('hashchange',restoreZone);addEventListener('popstate',restoreZone);restoreZone();
enhance();const initial=read().theme==='dark'?'dark':'light';const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy){if(legacy.value!==initial)set(initial);legacy.addEventListener('change',()=>apply(legacy.value));legacy.closest('label').hidden=true;}apply(initial);document.querySelectorAll('.sr-theme button').forEach(b=>b.addEventListener('click',()=>set(b.dataset.theme)));addEventListener('storage',e=>{if(e.key===key||e.key===themeKey){const mode=read().theme;apply(mode);const control=document.querySelector('.ao-l15-theme-label select');if(control&&control.value!==mode){control.value=mode;control.dispatchEvent(new Event('change',{bubbles:true}));}}});addEventListener('pageshow',()=>apply(read().theme||'light'));}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();
/* R28: anchored resource shortcuts expose their matching disclosure. */
(()=>{const reveal=()=>{if(!location.hash)return;let id;try{id=decodeURIComponent(location.hash.slice(1));}catch{return;}const target=document.getElementById(id);if(target?.matches('details.sr-resource')){target.open=true;requestAnimationFrame(()=>target.scrollIntoView({block:'start',behavior:'auto'}));}};if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',reveal,{once:true});else reveal();window.addEventListener('hashchange',reveal);})();
