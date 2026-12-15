// Pure source-level regression tests; no browser or generated site required.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const js=fs.readFileSync(path.join(__dirname,'theme.js'),'utf8');
const search=fs.readFileSync(path.join(__dirname,'search.js'),'utf8');
function between(source,a,b){
 const start=source.indexOf(a),end=source.indexOf(b,start+a.length);
 assert(start>=0&&end>start,'missing helper: '+a);return source.slice(start,end);
}
const {norm,mappedText,matchRanges,terms}=new Function(between(search,'const fold=','const regionOf=')+'return {norm,mappedText,matchRanges,terms};')();
const cases=[
 ["Зап’ясток","зап'ясток","Зап’ясток"],
 ["П’ясткова кістка","п'ясткова","П’ясткова"],
 ["Salter–Harris","salter-harris","Salter–Harris"],
 ["AO‑OTA","ao-ota","AO‑OTA"],
 ["І\u0308ЖА","їжа","І\u0308ЖА"],
 ["и\u0306од","йод","и\u0306од"],
 ["  Перелом \t плеча  ","перелом","Перелом"],
 ["13−M/3.1","13-m/3.1","13−M/3.1"],
 ["ＦＩＸＡＴＩＯＮ","fixation","ＦＩＸＡＴＩＯＮ"],
 ["ﬁxation","fixation","ﬁxation"],
 ["фізис","неіснуючий",null]
];
for(const [s,q,expected] of cases){
 const m=mappedText(s);assert.equal(m.value,norm(s));
 const r=matchRanges(s,terms(q));
 assert.equal(r.length?s.slice(...r[0]):null,expected);
}
const select=new Function(between(js,'function matchingParent(','function assetQueue(')+'return matchingParent;')();
const a={option:'a',definition:'da',diagnosis:'ra'},b={option:'b',definition:'db',diagnosis:'rb'};
for(const [rows,key,expected] of [[[a,b],'a',a],[[a,b],'b',b],[[a,b],'c',null],[null,'a',null],[[null,{option:'a'}],'a',null]])assert.equal(select(rows,key),expected);
const validPref=between(js,'function preference(','function rememberPreference(');
const storage=v=>({getItem:()=>v}),blocked={getItem:()=>{throw Error('blocked');}};
for(const [key,local,session,expected] of [['theme','light','dark','light'],['theme','broken','dark','dark'],['model','broken','girl','girl'],['model',null,'boy','boy'],['theme',null,null,null]]){
 const pref=new Function('themeKey','modelKey','localStorage','sessionStorage',validPref+'return preference;')('theme','model',storage(local),storage(session));assert.equal(pref(key),expected);
}
assert.equal(new Function('themeKey','modelKey','localStorage','sessionStorage',validPref+'return preference;')('theme','model',blocked,storage('girl'))('model'),'girl');
const queue=new Function(between(js,'function assetQueue(','const REGIONS=')+'return assetQueue;')()(3);
(async()=>{
 let active=0,peak=0,completed=0;
 const jobs=Array.from({length:7},(_,i)=>queue(async()=>{active++;peak=Math.max(active,peak);await Promise.resolve();active--;completed++;if(i===2)throw Error('controlled');return i;}));
 const result=await Promise.allSettled(jobs);
 assert.equal(peak,3);assert.equal(completed,7);assert.equal(result.filter(x=>x.status==='rejected').length,1);
 console.log('PASS: 11 Unicode search cases, 5 parent routes, 6 preference cases, bounded asset queue');
})().catch(e=>{console.error(e);process.exitCode=1;});
