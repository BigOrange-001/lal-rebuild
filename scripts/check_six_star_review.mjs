import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const folder=path.join(root,'build','six-star-review-qa');
const source=path.resolve(process.argv[2]||path.join(root,'..','release','六星英雄技能与标定_20261111.html'));
await fs.mkdir(folder,{recursive:true});
const profile=path.join(folder,'edge-profile-'+Date.now());await fs.mkdir(profile);
const edge=spawn('C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',[
 '--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking',
 '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
const pause=ms=>new Promise(r=>setTimeout(r,ms));let client;
try{
 let portInfo;for(let i=0;i<200;i++){try{portInfo=(await fs.readFile(path.join(profile,'DevToolsActivePort'),'utf8')).trim().split('\n');break}catch{}await pause(100)}
 assert(portInfo,'Headless Edge did not start');
 const socket=new WebSocket('ws://127.0.0.1:'+portInfo[0]+portInfo[1]);
 await new Promise((resolve,reject)=>{socket.addEventListener('open',resolve,{once:true});socket.addEventListener('error',reject,{once:true})});
 let seq=0;const pending=new Map(),errors=[],requests=[];
 socket.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result)}}else if(m.method==='Runtime.exceptionThrown'){errors.push(m.params.exceptionDetails)}else if(m.method==='Network.requestWillBeSent'){requests.push(m.params.request.url)}else if(m.method==='Page.javascriptDialogOpening'){send('Page.handleJavaScriptDialog',{accept:true},m.sessionId).catch(()=>{})}});
 function send(method,params={},sessionId){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});socket.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})}));setTimeout(()=>{if(pending.has(id)){pending.delete(id);reject(Error('Timeout: '+method))}},15000).unref()})}
 client={send,socket};
 async function fresh(file){const {browserContextId}=await send('Target.createBrowserContext');const {targetId}=await send('Target.createTarget',{url:'about:blank',browserContextId});const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true});const tab=(m,p={})=>send(m,p,sessionId);await tab('Page.enable');await tab('Runtime.enable');await tab('Network.enable');await tab('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});await tab('Page.navigate',{url:pathToFileURL(file).href});
  const evaluate=async expression=>{const r=await tab('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value};
  for(let i=0;i<100;i++){if(await evaluate('window.reviewDesk?.data?.heroes.length>0'))break;if(i===99)throw Error('Page did not initialize');await pause(100)}
  return {tab,evaluate,browserContextId};
 }
 const first=await fresh(source);let evaluate=first.evaluate;
 const counts=await evaluate('reviewDesk.data.counts');
 assert.deepEqual(counts,await evaluate(`({
  heroes:reviewDesk.data.heroes.length,
  skills:reviewDesk.data.heroes.reduce((sum,hero)=>sum+hero.skills.length,0),
  skins:reviewDesk.data.heroes.filter(hero=>hero.category==='皮肤').length
 })`));
 assert.equal(await evaluate('document.querySelectorAll(".hero-button").length'),counts.heroes);
 assert.equal(await evaluate('document.querySelector("#category").options.length'),3);
 assert.equal(await evaluate('Object.keys(reviewDesk.getReviews()).length'),0);
 const note='改为180%攻击；连续命中引爆。\n保留特殊字符：<修改> </script> & "意见"';
 await evaluate(`document.querySelector('[data-select="A_1140_6"]').click();`);
 const set=(selector,value,event='input')=>evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing edit control');e.value=${JSON.stringify(value)};e.dispatchEvent(new Event(${JSON.stringify(event)},{bubbles:true}));})()`);
 await set('textarea[data-slot="normal"]',note);
 await set('textarea[data-field="overall"]','普通队员也可独立触发共振');
 await set('input[data-param="skills/0/4"]','180%攻击');
 await set('select[data-field="status"]','已定稿','change');
 await set('select[data-field="priority"]','最高','change');
 assert.equal(await evaluate('reviewDesk.getReviews().A_1140_6.skills.normal.opinion'),note);
 await evaluate(`document.querySelector('[data-view="table"]').click()`);
 assert.equal(await evaluate('document.querySelectorAll(".review-table tbody tr").length'),counts.heroes);
 assert.equal(await evaluate('document.querySelector(\'.review-table textarea[data-hero="A_1140_6"][data-slot="normal"]\').value'),note);
 const portable=await evaluate('reviewDesk.portableHTML()');
 assert(!portable.includes('> </script> & "意见"'),'Unescaped user text in script');
 const copied=path.join(folder,'copied-with-opinions.html');await fs.writeFile(copied,portable,'utf8');
 const second=await fresh(copied);const copiedReviews=await second.evaluate('reviewDesk.getReviews()');
 assert.equal(copiedReviews.A_1140_6.skills.normal.opinion,note);
 assert.equal(copiedReviews.A_1140_6.skills.normal.params['skills/0/4'],'180%攻击');
 assert.equal(copiedReviews.A_1140_6.status,'已定稿');
 assert.equal(copiedReviews.A_1140_6.priority,'最高');
 const download=path.join(folder,'downloads');await fs.mkdir(download,{recursive:true});
 await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:download,browserContextId:first.browserContextId});
 await evaluate('document.querySelector("#exportJson").click()');
 let jsonFile;for(let i=0;i<100;i++){const files=await fs.readdir(download);jsonFile=files.find(f=>f.endsWith('.json'));if(jsonFile)break;await pause(100)}
 assert(jsonFile,'JSON export did not download');const exported=JSON.parse(await fs.readFile(path.join(download,jsonFile),'utf8'));
 assert.equal(exported.reviews.A_1140_6.skills.normal.opinion,note);assert.equal(exported.baseline[0].id,'A_1140_6');
 const third=await fresh(source);assert.equal(await third.evaluate('Object.keys(reviewDesk.getReviews()).length'),0);
 const {root:dom}=await third.tab('DOM.getDocument');const {nodeId}=await third.tab('DOM.querySelector',{nodeId:dom.nodeId,selector:'#importFile'});
 await third.tab('DOM.setFileInputFiles',{nodeId,files:[path.join(download,jsonFile)]});
 for(let i=0;i<50;i++){if(await third.evaluate('reviewDesk.getReviews().A_1140_6?.status==="已定稿"'))break;await pause(100)}
 assert.equal(await third.evaluate('reviewDesk.getReviews().A_1140_6.skills.normal.opinion'),note);
 assert.equal(await third.evaluate(`(()=>{try{reviewDesk.importBundle({schema:'lal-six-star-review-v1',snapshotId:'wrong',reviews:{}},false);return false}catch{return true}})()`),true);
 await third.evaluate(`document.querySelector('[data-select="A_1221_6"]').click();document.querySelector('.numbers').open=true`);
 const shot=await third.tab('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(folder,'desktop.png'),Buffer.from(shot.data,'base64'));
 await third.tab('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 assert.equal(await third.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),true,'Mobile page overflows horizontally');
 const mobile=await third.tab('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await fs.writeFile(path.join(folder,'mobile.png'),Buffer.from(mobile.data,'base64'));
 await third.evaluate(`window.dispatchEvent(new Event('beforeprint'))`);
 assert.equal(await third.evaluate('document.querySelectorAll("#printRoot article").length'),counts.heroes);
 assert.equal(errors.length,0,JSON.stringify(errors));assert.equal(requests.filter(u=>/^https?:/.test(u)).length,0,'External request detected');
 const result={heroes:counts.heroes,skills:counts.skills,isolated_contexts:3,portable_html_roundtrip:true,json_download_and_file_import:true,wrong_snapshot_rejected:true,markup_in_notes_preserved:true,parameter_notes_preserved:true,mobile_no_horizontal_overflow:true,print_heroes:counts.heroes,external_requests:0,javascript_errors:0};
 await fs.writeFile(path.join(folder,'verification.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{if(client){try{await client.send('Browser.close')}catch{}client.socket.close()}if(!edge.killed)edge.kill()}
