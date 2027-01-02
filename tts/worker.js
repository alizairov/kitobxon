/* Shu qurilmada o'qiydigan sun'iy ovoz: Supertonic 3 (ONNX, WASM), alohida oqimda. build.py buni tts/worker.js ga ko'chiradi.
   Matnni tayyorlash va hisoblash tartibi Supertone'ning supertonic==1.3.1 (Python) va web namunasi (MIT) bilan bir xil. */
import * as ort from './ort/ort.wasm.min.mjs';

const CACHE='kitobxon-tts',RUNTIME='ort/ort-wasm-simd-threaded.wasm';
let cfg,man,nets,index,conf,styles={},slow=false,queue=[],busy=false,drop=0;
const send=(m,t)=>postMessage(m,t),yield_=()=>new Promise(k=>setTimeout(k));
const url=p=>new URL(p,cfg.base).href;
const fail=(kind,e)=>Object.assign(e instanceof Error?e:Error(String(e)),{kind});

/* ---------- Fayllar: bo'lak-bo'lak yuklanadi va qurilmada saqlanadi; uzilsa, qolganidan davom etadi ---------- */
async function manifest(){
  const u=url(cfg.dir+'/manifest.json'),c=await caches.open(CACHE);
  try{const r=await fetch(u,{cache:'no-cache',signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error('manifest '+r.status);await c.put(u,r.clone());return r.json()}
  catch(e){const r=await c.match(u);if(r)return r.json();throw fail('net',e)}
}
async function list(){ // kerakli hamma bo'lak: [kalit, manzil, bayt, xesh]
  man||=await manifest();
  const L=[[url(RUNTIME)+'?v='+cfg.ort,url(RUNTIME),cfg.wasm]];
  for(const parts of Object.values(man.files))for(const [f,size,hash] of parts)L.push([url(cfg.dir+'/'+f)+'?h='+hash,url(cfg.dir+'/'+f),size,hash]);
  return L;
}
async function check(){
  const L=await list(),c=await caches.open(CACHE);let need=0;
  for(const [key,,size] of L)if(!await c.match(key))need+=size;
  return need;
}
async function part([key,src,size,hash],tick){
  for(let n=0;;n++){
    let got=0;
    try{
      const r=await fetch(src,{cache:n?'reload':'default'});if(!r.ok)throw Error(src.split('/').pop()+' '+r.status);
      const buf=new Uint8Array(size),rd=r.body.getReader();
      for(;;){const {done,value}=await rd.read();if(done)break;if(got+value.length>size)throw Error('hajm mos emas');buf.set(value,got);got+=value.length;tick(value.length)}
      if(got!==size)throw Error('chala yuklandi');
      if(hash){const d=new Uint8Array(await crypto.subtle.digest('SHA-256',buf));if([...d.subarray(0,8)].map(x=>x.toString(16).padStart(2,'0')).join('')!==hash)throw Error('fayl buzilgan')}
      return buf;
    }catch(e){tick(-got);if(n>=2)throw fail('net',e);await new Promise(k=>setTimeout(k,1500*(n+1)))}
  }
}
async function download(){
  const L=await list(),c=await caches.open(CACHE),keys=new Set(L.map(x=>x[0]));
  for(const q of await c.keys())if(!keys.has(q.url)&&!q.url.endsWith('manifest.json'))await c.delete(q); // eski tahrir fayllari
  const total=L.reduce((a,x)=>a+x[2],0);let done=0,last=0;
  const tick=n=>{done+=n;if(done-last>total/200||done===total||n<0){last=done;send({t:'progress',done,total})}};
  for(const x of L){
    if(await c.match(x[0])){tick(x[2]);continue}
    const buf=await part(x,tick);
    try{await c.put(x[0],new Response(buf,{headers:{'content-type':'application/octet-stream'}}))}
    catch(e){throw fail(e.name==='QuotaExceededError'?'quota':'store',e)}
  }
}
async function read(name){ // keshdagi bo'laklardan bitta faylni yig'adi
  const c=await caches.open(CACHE),parts=man.files[name],out=new Uint8Array(parts.reduce((a,p)=>a+p[1],0));let at=0;
  for(const [f,size,hash] of parts){const r=await c.match(url(cfg.dir+'/'+f)+'?h='+hash);if(!r)throw fail('store','keshda yo‘q: '+f);out.set(new Uint8Array(await r.arrayBuffer()),at);at+=size}
  return out;
}
const json=async name=>JSON.parse(new TextDecoder().decode(await read(name)));
async function init(){
  if(nets)return;
  send({t:'init'});
  // iPhone 4 GB manzil joyini band qila olmaydi: umumiy xotira chegarasi kamaytiriladi
  for(const max of cfg.ios?[24576,16384]:[65536,32768,24576,16384])try{new WebAssembly.Memory({initial:256,maximum:max,shared:true});globalThis.ortMaxPages=max;break}catch{}
  const c=await caches.open(CACHE),w=await c.match(url(RUNTIME)+'?v='+cfg.ort);
  ort.env.wasm.numThreads=self.crossOriginIsolated?Math.min(4,navigator.hardwareConcurrency||1):1; // Pages'da bitta oqim
  ort.env.wasm.wasmPaths=url('ort/');
  if(w)ort.env.wasm.wasmBinary=await w.arrayBuffer();
  const out={};
  for(const n of ['vector_estimator','vocoder','text_encoder','duration_predictor']){
    out[n]=await ort.InferenceSession.create(await read(n+'.onnx'),{executionProviders:['wasm'],graphOptimizationLevel:'all',enableCpuMemArena:false,enableMemPattern:false});
    send({t:'tick'});
  }
  conf=await json('tts.json');index=await json('unicode_indexer.json');
  nets=out;
}
async function voiceOf(name){ // har tilning o'z ovozi bo'lishi mumkin (index.html: LANGS.*.web.voice); ro'yxatda yo'q bo'lsa, asosiy ovoz
  if(!man.files[name+'.json'])name=man.files[cfg.voice+'.json']?cfg.voice:'M1';
  if(!styles[name]){const s=await json(name+'.json'),tensor=x=>new ort.Tensor('float32',Float32Array.from(x.data.flat(Infinity)),x.dims);styles[name]={ttl:tensor(s.style_ttl),dp:tensor(s.style_dp)}}
  return styles[name];
}

/* ---------- Matn ---------- */
const SYM={'–':'-','‑':'-','—':'-','¯':' ','_':' ','“':'"','”':'"','‘':"'",'’':"'",'´':"'",'`':"'",'[':' ',']':' ','|':' ','/':' ','#':' ','→':' ','←':' '};
function prepare(text,lang){
  let t=text.replace(/؛/g,'،').normalize('NFKD') // model nuqtali vergulni bilmaydi (pauzasi yo'qolmasin)
   .replace(/[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F700}-\u{1FAFF}\u{2600}-\u{27BF}\u{1F1E6}-\u{1F1FF}]+/gu,'')
    .replace(/[–‑—¯_“”‘’´`[\]|/#→←]/g,c=>SYM[c]).replace(/[♥☆♡©\\]/g,'').replaceAll('@',' at ').replaceAll('e.g.,','for example, ').replaceAll('i.e.,','that is, ')
    .replace(/ ([,.!?;:'])/g,'$1').replace(/(["'`])\1+/g,'$1').replace(/\s+/g,' ').trim();
  t=Array.from(t).filter(c=>c.codePointAt(0)<index.length&&index[c.codePointAt(0)]>=0).join(''); // model tanimaydigan belgi tashlab yuboriladi
  if(!/[.!?;:,'")\]}…。」』】〉》›»]$/.test(t))t+='.';
  return `<${lang}>${t}</${lang}>`;
}
const seeded=s=>{let a=2166136261;for(let i=0;i<s.length;i++)a=Math.imul(a^s.charCodeAt(i),16777619); // bir xil matn har safar bir xil eshitiladi
  return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
async function synth(job){
  const style=await voiceOf(job.voice||cfg.voice),want=job.steps||cfg.steps,steps=slow&&job.fast?Math.min(want,job.fast):want,t0=Date.now(),s=prepare(job.text,job.lang||cfg.lang),n=s.length,T=(type,data,dims)=>new ort.Tensor(type,data,dims),alive=()=>{if(job.id<=drop)throw fail('drop','bekor')};
  const ids=T('int64',BigInt64Array.from({length:n},(_,i)=>BigInt(index[s.charCodeAt(i)])),[1,n]),mask=T('float32',new Float32Array(n).fill(1),[1,1,n]);
  const dur=(await nets.duration_predictor.run({text_ids:ids,style_dp:style.dp,text_mask:mask})).duration.data[0]/job.speed;
  const emb=(await nets.text_encoder.run({text_ids:ids,style_ttl:style.ttl,text_mask:mask})).text_emb;
  const sr=conf.ae.sample_rate,chunk=conf.ae.base_chunk_size*conf.ttl.chunk_compress_factor,dim=conf.ttl.latent_dim*conf.ttl.chunk_compress_factor;
  const len=Math.floor((dur*sr+chunk-1)/chunk),used=Math.floor((Math.floor(dur*sr)+chunk-1)/chunk);
  const lm=T('float32',Float32Array.from({length:len},(_,i)=>i<used?1:0),[1,1,len]),rnd=seeded(s);
  let x=new Float32Array(dim*len);
  for(let i=0;i<x.length;i++)x[i]=i%len<used?Math.sqrt(-2*Math.log(Math.max(1e-4,rnd())))*Math.cos(2*Math.PI*rnd()):0;
  const total=T('float32',Float32Array.of(steps),[1]);
  for(let k=0;k<steps;k++){
    await yield_();alive();send({t:'tick'});
    x=(await nets.vector_estimator.run({noisy_latent:T('float32',x,[1,dim,len]),text_emb:emb,style_ttl:style.ttl,latent_mask:lm,text_mask:mask,current_step:T('float32',Float32Array.of(k),[1]),total_step:total})).denoised_latent.data;
  }
  if(job.fast&&steps>job.fast&&Date.now()-t0>700*dur)slow=true; // qurilma ulgurmayapti: o'qish to'xtab qolmasligi uchun keyingi bo'laklar kamroq qadamda
  const wav=(await nets.vocoder.run({latent:T('float32',x,[1,dim,len])})).wav_tts.data;
  return{sr,wav:level(trim(wav,sr),sr)};
}

/* ---------- Ovozni tartibga solish: tayyor ovozlar (voice/make_ar.py) bilan bir xil ---------- */
function frames(a,sr){const f=sr*.02|0,n=a.length/f|0,e=new Float32Array(n);for(let i=0;i<n;i++){let s=0;for(let k=i*f;k<(i+1)*f;k++)s+=a[k]*a[k];e[i]=Math.sqrt(s/f)}return{f,n,e,max:e.reduce((m,x)=>Math.max(m,x),0)}}
function trim(a,sr){ // boshi va oxiridagi jimlik olinadi, 0,7 soniyadan uzuni qisqaradi
  const {f,e,max}=frames(a,sr),thr=Math.max(max*.03,1e-4),on=[];e.forEach((x,i)=>{if(x>thr)on.push(i)});
  if(!on.length)return new Float32Array(0);
  const cut=[],keep=[[Math.max(0,on[0]*f-(sr*.03|0)),on[0]*f]];let last=null;
  for(const i of on){if(last!==null){const gap=i-last-1;if(gap>35)cut.push([last+1,last+14],[i-13,i]);else cut.push([last+1,i])}cut.push([i,i+1]);last=i}
  for(const [x,y] of cut)keep.push([x*f,y*f]);
  keep.push([(last+1)*f,Math.min(a.length,(last+1)*f+(sr*.08|0))]);
  const out=new Float32Array(keep.reduce((s,[x,y])=>s+Math.max(0,y-x),0));let at=0;
  for(const [x,y] of keep)if(y>x){out.set(a.subarray(x,y),at);at+=y-x}
  return out;
}
function level(a,sr){ // hamma bo'lak bir xil balandlikda, boshi va oxiri silliq
  if(!a.length)return a;
  const {e,max}=frames(a,sr),v=e.filter(x=>x>max*.1),rms=Math.sqrt(v.reduce((s,x)=>s+x*x,0)/(v.length||1)),peak=a.reduce((m,x)=>Math.max(m,Math.abs(x)),0);
  const g=Math.min(.095/Math.max(rms,1e-5),.97/Math.max(peak,1e-5)),k=Math.min(sr*.012|0,a.length>>1),out=a.map(x=>x*g);
  for(let i=0;i<k;i++){out[i]*=i/k;out[out.length-1-i]*=i/k}
  return out;
}
/* So'z vaqtlari: model faqat umumiy uzunlikni beradi, shuning uchun harflar soniga qarab bo'linadi,
   tinish belgisidagi chegara esa ovozdagi eng yaqin jimlikka moslanadi. words: [[harf soni, tinish bormi]] */
function times(a,sr,words){
  const {f,n,e,max}=frames(a,sr),sec=f/sr,gaps=[];
  for(let i=1;i<n-1;){if(e[i]>max*.05){i++;continue}let j=i;while(j<n&&e[j]<=max*.05)j++;if(j<n&&(j-i)*sec>=.1)gaps.push([i*sec,j*sec]);i=j}
  const dur=a.length/sr,W=words.map(([l,p],i)=>l+1+(p&&i<words.length-1?5:0)),sum=W.reduce((s,x)=>s+x,0);
  const anchors=[[0,0]];let c=0;
  for(let i=0;i<words.length-1;i++){c+=W[i];if(!words[i][1]||!gaps.length)continue;const est=c/sum*dur,[x,y]=gaps.reduce((b,g)=>Math.abs(g[0]-est)<Math.abs(b[0]-est)?g:b);
    if(Math.abs(x-est)<1.2&&x>anchors.at(-1)[1])anchors.push([i+1,y])}
  anchors.push([words.length,dur]);
  const out=[];
  for(let k=1;k<anchors.length;k++){const [i0,t0]=anchors[k-1],[i1,t1]=anchors[k],s=W.slice(i0,i1).reduce((a,b)=>a+b,0);let at=0;for(let i=i0;i<i1;i++){out.push(t0+at/s*(t1-t0));at+=W[i]}}
  return out;
}

async function work(){
  if(busy)return;busy=true;
  while(queue.length){
    const job=queue.shift();
    try{
      if(job.id<=drop)throw fail('drop','bekor');
      await init();const {wav,sr}=await synth(job),t=times(wav,sr,job.words);
      send({t:'pcm',id:job.id,pcm:wav,sr,times:t},[wav.buffer]);
    }catch(e){send({t:'no',id:job.id,kind:e.kind||'run',msg:String(e.message||e).slice(0,200)})}
    await yield_();
  }
  busy=false;
}
onmessage=async({data:m})=>{
  if(m.t==='say'){queue.push(m);return work()}
  if(m.t==='drop'){drop=m.upto;return}
  cfg=m.cfg;
  try{
    if(m.t==='check')send({t:'need',bytes:await check()});
    else{await download();await init();send({t:'ready'})}
  }catch(e){send({t:'error',kind:e.kind||'run',msg:String(e.message||e).slice(0,200)})}
};
