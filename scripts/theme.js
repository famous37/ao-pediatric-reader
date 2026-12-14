(()=>{'use strict';
const script=document.currentScript,root=new URL('../',script.src),key='ao-pediatric-l14:'+root.href,allowed=['light','dark','system'];
const read=()=>{try{return JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{return {}}};
function apply(mode){if(!allowed.includes(mode))mode='system';document.documentElement.dataset.aoTheme=mode;const dark=mode==='dark'||(mode==='system'&&matchMedia('(prefers-color-scheme:dark)').matches);document.documentElement.style.colorScheme=dark?'dark':'light';document.documentElement.style.backgroundColor=dark?'#101d26':'#f3f6f7';document.querySelectorAll('.sr-theme button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.theme===mode)));}
function set(mode){if(!allowed.includes(mode))return;const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy&&legacy.value!==mode){legacy.value=mode;legacy.dispatchEvent(new Event('change',{bubbles:true}));}else{try{localStorage.setItem(key,JSON.stringify({...read(),theme:mode}));}catch{}}apply(mode);}
function enhance(){
const lang=document.documentElement.lang==='en'?'en':'uk';
const svg=(d)=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+d+'</svg>';
const icons={light:svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>'),dark:svg('<path d="M20 15.2A8.8 8.8 0 0 1 8.8 4 8.9 8.9 0 1 0 20 15.2Z"/>'),system:svg('<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>')};
document.querySelectorAll('.sr-theme button').forEach(b=>{if(icons[b.dataset.theme])b.innerHTML=icons[b.dataset.theme];});
const switcher=document.querySelector('.sr-language');
if(switcher){const target=new URL(switcher.href,location.href);document.querySelectorAll('header a,main a,.ao-l14-actions a').forEach(a=>{if(a===switcher)return;const u=new URL(a.href,location.href);const label=a.textContent.trim();if(u.origin===target.origin&&u.pathname===target.pathname||/^(EN\s*[·:—-]?\s*(оригінал|original)?|English|UA|Українська)$/i.test(label))a.dataset.srRedundant='true';});}
const bar=document.querySelector('.ao-l14-bar');
if(bar&&!bar.querySelector('.sr-toolbar-details')){
const details=document.createElement('details');details.className='sr-toolbar-details';const summary=document.createElement('summary');summary.textContent=lang==='uk'?'Налаштування читання':'Reading tools';details.append(summary);[...bar.children].forEach(n=>details.append(n));bar.append(details);
bar.querySelectorAll('.ao-l14-actions a').forEach(a=>{if(/^(Зміст|Пошук|Contents|Search|EN\s*·)/i.test(a.textContent.trim()))a.dataset.srRedundant='true';});
}
const tabs=document.querySelector('.sr-module-tabs');
if(tabs){
const links=[...tabs.querySelectorAll('a[href^="#"]')],panels=links.map(a=>document.getElementById(a.hash.slice(1))).filter(Boolean);
function show(id){if(!panels.some(p=>p.id===id))id=panels[0]?.id;panels.forEach(p=>p.hidden=p.id!==id);links.forEach(a=>{if(a.hash==='#'+id)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');});}
show(location.hash.slice(1));links.forEach(a=>a.addEventListener('click',e=>{e.preventDefault();history.replaceState(null,'',a.hash);show(a.hash.slice(1));}));addEventListener('hashchange',()=>show(location.hash.slice(1)));
}
document.documentElement.classList.add('sr-ui-ready');
}
function init(){
const quick=document.querySelector('.sr-quick-panel');let current=null;
const motion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth';
function reset(){document.querySelectorAll('.sr-zone').forEach(n=>n.removeAttribute('aria-current'));document.querySelectorAll('.sr-zone-group').forEach(n=>n.removeAttribute('data-selected'));document.querySelectorAll('[data-leader]').forEach(n=>n.removeAttribute('data-active'));if(quick)quick.hidden=true;}
document.querySelectorAll('.sr-zone').forEach(a=>a.addEventListener('click',e=>{
const target=document.getElementById('zone-'+a.dataset.zone);if(!target)return;
if(quick&&a.classList.contains('sr-owner-zone')){e.preventDefault();const again=current===a&&!quick.hidden;reset();if(again){current=null;return;}current=a;
a.setAttribute('aria-current','location');target.setAttribute('data-selected','true');document.querySelector('[data-leader="'+a.dataset.zone+'"]')?.setAttribute('data-active','true');
const heading=quick.querySelector('h2'),links=quick.querySelector('.sr-quick-links');heading.textContent=target.querySelector('h2').textContent;links.replaceChildren(...[...target.querySelectorAll('.sr-region')].map(n=>{const link=n.cloneNode(true);link.className='sr-quick-link';return link;}));
quick.hidden=false;heading.focus({preventScroll:true});const rect=quick.getBoundingClientRect();if(rect.bottom>innerHeight||rect.top<0)quick.scrollIntoView({behavior:motion(),block:'nearest'});
}else{reset();a.setAttribute('aria-current','location');target.setAttribute('data-selected','true');target.tabIndex=-1;target.focus({preventScroll:true});}
}));
quick?.querySelector('.sr-quick-close')?.addEventListener('click',()=>{reset();current?.focus({preventScroll:true});current=null;});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&quick&&!quick.hidden){reset();current?.focus({preventScroll:true});current=null;}});
enhance();apply(read().theme||'system');document.querySelectorAll('.sr-theme button').forEach(b=>b.addEventListener('click',()=>set(b.dataset.theme)));const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy){legacy.addEventListener('change',()=>apply(legacy.value));legacy.closest('label').hidden=true;}addEventListener('storage',e=>{if(e.key===key)apply(read().theme||'system');});}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();