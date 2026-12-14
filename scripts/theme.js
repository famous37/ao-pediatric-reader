(()=>{'use strict';
const script=document.currentScript,root=new URL('../',script.src),key='ao-pediatric-l14:'+root.href,allowed=['light','dark','system'];
const read=()=>{try{return JSON.parse(localStorage.getItem(key)||'{}')||{}}catch{return {}}};
function apply(mode){if(!allowed.includes(mode))mode='system';document.documentElement.dataset.aoTheme=mode;document.querySelectorAll('.sr-theme button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.theme===mode)));}
function set(mode){if(!allowed.includes(mode))return;const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy&&legacy.value!==mode){legacy.value=mode;legacy.dispatchEvent(new Event('change',{bubbles:true}));}else{try{localStorage.setItem(key,JSON.stringify({...read(),theme:mode}));}catch{}}apply(mode);}
function init(){apply(read().theme||'system');document.querySelectorAll('.sr-theme button').forEach(b=>b.addEventListener('click',()=>set(b.dataset.theme)));const legacy=document.querySelector('.ao-l15-theme-label select');if(legacy){legacy.addEventListener('change',()=>apply(legacy.value));legacy.closest('label').hidden=true;}addEventListener('storage',e=>{if(e.key===key)apply(read().theme||'system');});}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();