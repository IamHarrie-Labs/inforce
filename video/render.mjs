// node render.mjs sheet 1.5 4 ...   stills at those seconds | node render.mjs all   every frame, four browsers at once
import puppeteer from 'puppeteer-core'
import fs from 'node:fs'
const FPS=30,[mode,...a]=process.argv.slice(2),url='http://127.0.0.1:8742/video/index.html'
const http=(await import('node:http')).default,ty={html:'text/html; charset=utf-8',js:'text/javascript; charset=utf-8',css:'text/css',png:'image/png',woff2:'font/woff2'}
const srv=http.createServer((q,r)=>{const f='..'+decodeURIComponent(q.url.split('?')[0]);if(f.includes('../..')||!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'Content-Type':ty[f.split('.').pop()]||'application/octet-stream','Cache-Control':'no-store'});fs.createReadStream(f).pipe(r)}).listen(8742,'127.0.0.1',511)
const open=async port=>{const b=await puppeteer.connect({browserURL:`http://127.0.0.1:${port}`,defaultViewport:null}),p=await b.newPage();await p.setViewport({width:1920,height:1080});p.on('pageerror',e=>console.log('PAGE',e.message));await p.goto(url,{waitUntil:'networkidle0'});await p.waitForFunction(()=>window.ready);const{cues,total}=await p.evaluate(()=>window.ready);return{b,p,cues,total}}
const shot=async(p,t,path,o={})=>{await p.evaluate(ms=>{window.seek(ms);return new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))},t);await p.screenshot({path,...o})}
if(mode==='sheet'){const{b,p,cues}=await open(9331);fs.mkdirSync('stills',{recursive:true});fs.writeFileSync('cues.json',JSON.stringify(cues));for(const t of a)await shot(p,t*1000,`stills/${String(Math.round(t*100)).padStart(5,'0')}.jpg`,{type:'jpeg',quality:85});await p.close();await b.disconnect()}
else{fs.rmSync('frames',{recursive:true,force:true});fs.mkdirSync('frames');const first=await open(9331),N=Math.round(FPS*first.total);fs.writeFileSync('cues.json',JSON.stringify(first.cues));await first.p.close();await first.b.disconnect();let next=0;const t0=Date.now()
 await Promise.all([9331,9332,9333,9334].map(async port=>{const{b,p}=await open(port);while(next<N){const i=next++;await shot(p,i*1000/FPS,`frames/${String(i).padStart(5,'0')}.jpg`,{type:'jpeg',quality:96});if(i%300===0)console.log(i,Math.round((Date.now()-t0)/1000)+'s')}await p.close();await b.disconnect()}))
 console.log('done',N,Math.round((Date.now()-t0)/1000)+'s')}
srv.close();srv.closeAllConnections()
