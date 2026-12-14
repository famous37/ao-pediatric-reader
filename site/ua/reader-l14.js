(()=>{
'use strict';
const script=document.currentScript,root=new URL('../',script.src),page=script.dataset.page||'',other=script.dataset.other||'',key='ao-pediatric-l14:'+root.href;
const safe=p=>typeof p==='string'&&/^(pages\/|supplement\/)[\w/-]+\.uk\.html$/.test(p);
const title=(document.title||'').slice(0,300);let persistent=true;const empty=()=>({font:17,theme:"system",bookmarks:[],history:[],positions:{}});
function read(){try{const raw=JSON.parse(localStorage.getItem(key)||'null');if(!raw)return empty();const clean=a=>Array.isArray(a)?a.filter(x=>x&&safe(x.path)&&typeof x.title==='string').map(x=>({path:x.path,title:x.title.slice(0,300)})):[];let pos={};for(const [p,y] of Object.entries(raw.positions||{}))if(safe(p)&&Number.isFinite(y)&&y>=0)pos[p]=y;return {font:[15,17,19,21,23].includes(raw.font)?raw.font:17,theme:["system","light","dark"].includes(raw.theme)?raw.theme:"system",bookmarks:clean(raw.bookmarks).slice(0,300),history:clean(raw.history).slice(0,60),positions:pos};}catch(e){persistent=false;return empty();}}
let state=read();function save(){try{localStorage.setItem(key,JSON.stringify(state));}catch(e){persistent=false;}if(status)status.textContent=persistent?'Збереження на цьому пристрої':'Локальне сховище недоступне; зміни лише до закриття сторінки.';}
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};const btn=(text,fn)=>{const b=el('button',text);b.type='button';b.addEventListener('click',fn);return b;};const link=(text,path)=>{const a=el('a',text);a.href=new URL(path,root).href;return a;};
const bar=el('section',undefined,'ao-l14-bar');bar.setAttribute('aria-label','Налаштування читання');const status=el('small',undefined,'ao-l14-status');const actions=el('div',undefined,'ao-l14-actions');bar.append(actions,status);const header=document.querySelector('body > header');if(!header)return;header.after(bar);
const content=document.querySelector('main');
if(content){if(!content.id){let id='ao-l16-main',i=0;while(document.getElementById(id))id='ao-l16-main-'+(++i);content.id=id;}content.tabIndex=-1;const skip=el('a','Перейти до основного тексту','ao-l16-skip');skip.href='#'+content.id;skip.addEventListener('click',e=>{e.preventDefault();content.focus({preventScroll:true});content.scrollIntoView();});document.body.prepend(skip);}
status.setAttribute('role','status');
function font(){document.documentElement.style.setProperty('--ao-reading-font',state.font+'px');fontValue.textContent=state.font+' px';}const fontValue=el('span');fontValue.setAttribute('aria-live','polite');actions.append(btn('A−',()=>{state.font=Math.max(15,state.font-2);font();save();}),fontValue,btn('A+',()=>{state.font=Math.min(23,state.font+2);font();save();}),link('Зміст','ua/index.html'),link('Пошук','ua/fulltext-v100.html'));font();
const fontButtons=actions.querySelectorAll('button');fontButtons[0].setAttribute('aria-label','Зменшити шрифт');fontButtons[1].setAttribute('aria-label','Збільшити шрифт');
const themeLabel=el('label','Тема:');themeLabel.className='ao-l15-theme-label';const themeSelect=el('select');themeSelect.setAttribute('aria-label','Тема читача');for(const [v,label] of [['system','Системна'],['light','Світла'],['dark','Темна']]){const option=el('option',label);option.value=v;themeSelect.append(option);}themeLabel.append(themeSelect);actions.append(themeLabel);
function applyTheme(){document.documentElement.dataset.aoTheme=state.theme;themeSelect.value=state.theme;}themeSelect.addEventListener('change',()=>{if(['system','light','dark'].includes(themeSelect.value)){state.theme=themeSelect.value;applyTheme();save();}});applyTheme();
const panel=el('details',undefined,'ao-l14-panel');panel.append(el('summary','Закладки та історія'));bar.append(panel);
function render(){while(panel.children.length>1)panel.lastChild.remove();for(const [field,label] of [['bookmarks','Закладки'],['history','Останні статті']]){panel.append(el('h3',label));const list=el('ul');for(const item of state[field]){const li=el('li');li.append(link(item.title,item.path));if(field==='bookmarks')li.append(btn('Видалити',()=>{state.bookmarks=state.bookmarks.filter(x=>x.path!==item.path);save();render();mark();}));list.append(li);}if(!list.children.length)panel.append(el('p','Поки немає записів.'));else panel.append(list);}panel.append(btn('Очистити історію та позиції',()=>{state.history=[];state.positions={};save();render();}));}
let bookmark=null;function mark(){if(bookmark){const yes=state.bookmarks.some(x=>x.path===page);bookmark.textContent=yes?'★ У закладках':'☆ До закладок';bookmark.setAttribute('aria-pressed',String(yes));}}
if(safe(page)){const previous=state.positions[page];state.history=[{path:page,title},...state.history.filter(x=>x.path!==page)].slice(0,60);bookmark=btn('',()=>{if(state.bookmarks.some(x=>x.path===page))state.bookmarks=state.bookmarks.filter(x=>x.path!==page);else state.bookmarks=[{path:page,title},...state.bookmarks].slice(0,300);save();mark();render();});actions.append(bookmark);mark();if(other===page.replace(/\.uk\.html$/,'.html')){const en=link('EN · оригінал',other);en.lang='en';actions.append(en);}if(Number.isFinite(previous)&&previous>0&&!location.hash){actions.append(btn('Продовжити читання',()=>window.scrollTo({top:previous,behavior:'instant'})));}let timer,dirty=false;const record=()=>{if(!dirty)return;state.positions[page]=Math.max(0,Math.round(window.scrollY));save();};addEventListener('scroll',()=>{dirty=true;clearTimeout(timer);timer=setTimeout(record,350);},{passive:true});addEventListener('pagehide',()=>{clearTimeout(timer);record();});}
render();save();
if(safe(page)&&content){const headings=[...content.querySelectorAll('h2,h3')].filter(h=>h.textContent.trim()&&!h.closest('.ua-source-alt'));if(headings.length>1){const toc=el('details',undefined,'ao-l16-toc');toc.append(el('summary','Зміст статті'));const list=el('ul');for(const [i,h] of headings.entries()){if(!h.id){let id='ao-l16-heading-'+(i+1);while(document.getElementById(id))id+='x';h.id=id;}const li=el('li');li.className=h.tagName==='H3'?'ao-l16-subheading':'';const a=el('a',h.textContent.trim());a.href='#'+h.id;a.addEventListener('click',e=>{e.preventDefault();h.tabIndex=-1;h.focus({preventScroll:true});h.scrollIntoView();});li.append(a);list.append(li);}toc.append(list);bar.append(toc);}}
// Bulk reader upgrade: display the stored translated alt alongside the source alt.
if(safe(page)&&content){
 const captions=[...content.querySelectorAll('p.ua-editorial-caption')];
 for(const img of content.querySelectorAll('img[data-original-alt]')){
  const ua=(img.getAttribute('alt')||'').trim(),en=(img.getAttribute('data-original-alt')||'').trim();
  if(!ua||!en||!img.parentElement||img.closest('a,button'))continue;
  const parent=img.parentElement;
  let cap=[...parent.children].find(n=>n.matches('p.ua-caption,p.ua-figcaption'));
  let orig=[...parent.children].find(n=>n.matches('details.ua-source-alt'));
  if(!cap){cap=el('p',undefined,'ua-caption');cap.lang='uk';cap.append(el('span',img.getAttribute('data-editorial-alt')==='true'?'Редакційний опис рисунка (UA): ':'Опис рисунка (UA; переклад alt джерела): ','ua-caption-label'),document.createTextNode(ua));img.after(cap);}
  if(!orig){orig=el('details',undefined,'ua-source-alt');const p=el('p',en);p.lang='en';orig.append(el('summary','Оригінальний опис (EN)'),p);cap.after(orig);}
  captions.push(cap,orig);
 }
 if(captions.length){
  const captionButton=btn('Приховати підписи',()=>{const hide=captionButton.getAttribute('aria-pressed')!=='true';for(const n of captions)n.hidden=hide;captionButton.setAttribute('aria-pressed',String(hide));captionButton.textContent=hide?'Показати підписи':'Приховати підписи';});
  captionButton.setAttribute('aria-pressed','false');captionButton.className='ao-caption-toggle';actions.append(captionButton);
 }
}
// v82: static UA SVG, accessible local original link and reversible in-place EN toggle.
if(safe(page)&&content){
 for(const img of content.querySelectorAll('img[data-ao-localized-svg][data-ao-original-png]')){
  let controls=img.nextElementSibling;while(controls&&!controls.matches('.ao-v82-controls,img'))controls=controls.nextElementSibling;if(!controls||!controls.matches('.ao-v82-controls'))continue;
  const ua=img.dataset.aoLocalizedSvg,en=img.dataset.aoOriginalPng;
  const local=(path,ext)=>{try{const u=new URL(path,document.baseURI);return u.href.startsWith(root.href)&&u.pathname.endsWith(ext);}catch(e){return false;}};
  if(!local(ua,'.svg')||!local(en,'.png'))continue;
  const button=btn('EN · показати оригінал',()=>setOriginal(button.getAttribute('aria-pressed')!=='true'));
  button.className='ao-v82-toggle';button.setAttribute('aria-pressed','false');controls.prepend(button);
  const status=el('span',undefined,'ao-v82-image-status');status.setAttribute('role','status');controls.append(status);
  function setOriginal(show){button.setAttribute('aria-pressed',String(show));button.textContent=show?'UA · показати локалізацію':'EN · показати оригінал';status.textContent='';img.setAttribute('src',show?en:ua);}
  function fallback(){if(img.getAttribute('src')===ua){setOriginal(true);status.textContent='Локалізація недоступна; показано оригінал PNG.';}else{status.textContent='Не вдалося відкрити оригінал PNG.';}}
  img.addEventListener('error',fallback);if(img.complete&&!img.naturalWidth)fallback();
 }
}
// Image viewer: local images only, original pixels unchanged.
const main=document.querySelector('main');if(!safe(page)||!main||!window.HTMLDialogElement)return;
const dialog=el('dialog',undefined,'ao-l14-dialog'),toolbar=el('div',undefined,'ao-l14-actions'),figure=el('div',undefined,'ao-l14-image-scroll'),large=el('img'),caption=el('p'),counter=el('span'),notice=el('p');let zoom=false,index=0,active=null;const items=[];
const close=btn('Закрити',()=>dialog.close()),prev=btn('← Попередня',()=>show(index-1)),next=btn('Наступна →',()=>show(index+1)),magnify=btn('Збільшити',()=>{zoom=!zoom;large.classList.toggle('ao-l14-zoom',zoom);magnify.textContent=zoom?'Вмістити':'Збільшити';magnify.setAttribute('aria-pressed',String(zoom));});
close.autofocus=true;counter.setAttribute('aria-live','polite');notice.setAttribute('role','status');figure.tabIndex=0;figure.setAttribute('aria-label','Область перегляду зображення');toolbar.append(close,prev,counter,next,magnify);figure.append(large);dialog.append(toolbar,figure,caption,notice);dialog.setAttribute('aria-label','Перегляд ілюстрації');document.body.append(dialog);
function show(i){if(i<0||i>=items.length)return;index=i;const item=items[i];zoom=false;large.classList.remove('ao-l14-zoom');magnify.textContent='Збільшити';magnify.setAttribute('aria-pressed','false');notice.textContent='';large.alt=item.alt;caption.textContent=item.alt;large.src=item.img.src;figure.scrollTop=0;figure.scrollLeft=0;counter.textContent=(i+1)+' / '+items.length;prev.disabled=i===0;next.disabled=i===items.length-1;}
large.addEventListener('error',()=>{if(dialog.open)notice.textContent='Не вдалося відкрити ілюстрацію.';});large.addEventListener('load',()=>{notice.textContent='';});dialog.addEventListener('close',()=>{large.removeAttribute('src');if(active)active.focus();});dialog.addEventListener('keydown',e=>{if(e.target===figure||e.target===large||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1));}});
for(const img of main.querySelectorAll('img[src]')){let u;try{u=new URL(img.getAttribute('src'),document.baseURI);}catch(e){continue;}if(!u.href.startsWith(root.href)||!(/\/images\/[\w-]+\.png$/i.test(u.pathname)||img.hasAttribute('data-ao-localized-svg')&&/\/ua\/localized-v[\w-]+\/[\w-]+\.svg$/i.test(u.pathname))||img.closest('a,button'))continue;const i=items.length;items.push({img,alt:img.alt||''});const open=btn('Збільшити ілюстрацію',()=>{active=open;dialog.showModal();show(i);close.focus();});open.className='ao-l14-image-button';open.setAttribute('aria-label','Збільшити ілюстрацію '+(i+1)+(img.alt?': '+img.alt:''));img.after(open);}
})();
