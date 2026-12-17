// Rebuild both decoder paths from the same generated edition. No article copy
// or clinical text is added to the source tree by this regression.
'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib'),crypto=require('node:crypto');
const assert=require('node:assert/strict');
const root=process.argv[2];
function read(file){return fs.readFileSync(path.join(root,file),'utf8');}
function data(file,prefix){
 const source=read(file).trim();
 assert(source.startsWith(prefix)&&source.endsWith(';'));
 return JSON.parse(source.slice(prefix.length,-1));
}
const rows=data('ua/fulltext-data.js','window.AO_FULLTEXT=');
const meta=data('navigation/search-meta.js','window.AO_SEARCH_META=');
assert.equal(rows.length,963);assert.equal(meta.length,rows.length);
const uk=read('ua/fulltext-v100.html'),en=read('en/search.html');
const configs=[uk,en].map(body=>JSON.parse(body.match(/id="sr-search-config">([^<]+)<\/script>/)[1]));
const file=configs[0].packedIndex;
assert.match(file,/^navigation\/fulltext\.[a-f0-9]{16}\.bin$/);
assert.equal(configs[1].packedIndex,file);
const bytes=fs.readFileSync(path.join(root,file));
const json=zlib.gunzipSync(bytes);
const version=crypto.createHash('sha256').update(json).digest('hex').slice(0,16);
assert.equal(file,'navigation/fulltext.'+version+'.bin');
for(const html of [uk,en]){
 assert(html.includes('?index='+version+'"'));
 assert(!html.includes('fulltext-data.js'));
}
const source=fs.readFileSync(path.join(__dirname,'search.js'),'utf8');
function between(a,b){
 const i=source.indexOf(a),j=source.indexOf(b,i+a.length);
 assert(i>=0&&j>i,a);return source.slice(i,j);
}
const compile=(en,compact)=>{
 const match=between('const fold=','const regionOf=');
 const unpack=between('let foldedText;','// The compact transport');
 const index=between('const meta=Array.isArray','fillFilters(index.map');
 const lookup=between('function contains(','function snippet(');
 const create=new Function('globalThis','window','en','config','compact','packed',
    match+unpack+
    'if(compact)window.AO_FULLTEXT=unpack(packed);const labelOf=Object.fromEntries([...config.regions,["general",config.general]]);'+
    index+lookup+'return {rows:window.AO_FULLTEXT,foldedText,norm,run:(q)=>search(plan(q),"").map(x=>x.i)};');
 const dictionary=JSON.parse(fs.readFileSync(path.join(__dirname,'editorial-terms.json'),'utf8'));
 return create({AO_SEARCH_TERMS:dictionary.search},{AO_SEARCH_META:meta,AO_FULLTEXT:rows},en,configs[en?1:0],compact,JSON.parse(json));
};
const terms=JSON.parse(fs.readFileSync(path.join(__dirname,'editorial-terms.json'),'utf8')).search.map(t=>t.queries[0]);
const queries=[...new Set([...terms,'Le Fort','Le-Fort I','de Quervain','Salter–Harris II','13-M/3.1','Salter–Harris','ESIN','рентген','X-ray','КТ','МРТ','флюороскопія','diaphysis','плечова кістка','13-M/3.16384'])];
for(const en of [false,true]){
 const compact=compile(en,true),fallback=compile(en,false);
 for(const [n,row] of rows.entries()){
  assert(compact.rows[n].every((field,i)=>field===row[i]),'field mismatch at '+n);
  for(const k of [5,6])assert(compact.foldedText[k-5][n]===compact.norm(row[k]),'fold mismatch at '+n);
 }
 for(const q of queries)assert.deepEqual(compact.run(q),fallback.run(q),q);
}
console.log('PASS: '+rows.length+' × 7 original fields, normalized bodies, '+(queries.length*2)+' complete ranked query comparisons and '+bytes.byteLength+' bytes for the versioned index.');
