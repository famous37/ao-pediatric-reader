(function(root){
 'use strict';
 function normalize(value){return String(value||'').normalize('NFKC').toLowerCase().replace(/[’ʼ`‘]/g,"'").replace(/[‐‑‒–—−]/g,'-').replace(/\s+/g,' ').trim();}
 function matches(query,haystack){const q=normalize(query),h=normalize(haystack);return !q||q.split(' ').every(t=>h.includes(t));}
 function mount(doc){const q=doc.querySelector('#q'),status=doc.querySelector('#ua-search-status'),reset=doc.querySelector('#ua-search-reset');if(!q||!status||!reset)return;
  const sections=Array.from(doc.querySelectorAll('main section[data-ua-search-group]')).map(s=>({element:s,rows:Array.from(s.querySelectorAll('.ua-entry')).map(r=>({element:r,text:(s.querySelector('h2')?.textContent||'')+' '+r.textContent+' '+(r.querySelector('a[href$=".uk.html"]')?.getAttribute('href')||'')}))}));
  const total=sections.reduce((n,s)=>n+s.rows.length,0);
  function render(){let count=0;for(const s of sections){let visible=0;for(const r of s.rows){const yes=matches(q.value,r.text);r.element.hidden=!yes;if(yes)visible++;}s.element.hidden=visible===0;count+=visible;}status.textContent=`Знайдено ${count} із ${total} сторінок.`;reset.disabled=!q.value;}
  q.addEventListener('input',render);reset.addEventListener('click',()=>{q.value='';render();q.focus();});render();
 }
 if(typeof module==='object'&&module.exports)module.exports={normalize,matches,mount};else mount(root.document);
})(typeof globalThis!=='undefined'?globalThis:this);
