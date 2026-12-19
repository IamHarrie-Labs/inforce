// Every movement is a paused animation with an absolute start time, so seek(ms) always draws the same frame.
const IC={
 crack:'<svg viewBox="0 0 44 24"><path d="M2 5h40M2 19h40"/><path stroke="#ff9d92" stroke-width="2" d="M22 5l-4 4 6 3-5 3 3 4M24 12l6 2M18 9l-5-1"/><circle cx="7" cy="12" r=".8"/><circle cx="37" cy="12" r=".8"/></svg>',
 plane:'<svg viewBox="0 0 26 24"><path fill="currentColor" stroke="none" d="M13 1.5c1 0 1.7 1.4 1.7 3.3v4.4l9.3 5.7v2.1l-9.3-2.8v4.6l2.9 2.1v1.6L13 21.3l-4.6 1.2v-1.6l2.9-2.1v-4.6L2 17v-2.1l9.3-5.7V4.8c0-1.9.7-3.3 1.7-3.3z"/></svg>',
 cal:'<svg viewBox="0 0 26 24"><rect x="3" y="4.5" width="20" height="17" rx="3"/><path d="M3 10h20M8.5 2.5v4M17.5 2.5v4"/><path stroke="#a8c8ff" stroke-width="2.2" d="M9 15.5l3 3 5.5-5.5"/></svg>',
 sc:'<svg viewBox="0 0 30 24"><circle cx="6" cy="6" r="3.2"/><circle cx="6" cy="18" r="3.2"/><path d="M8.8 7.7L27 18.5M8.8 16.3L27 5.5"/></svg>',
 x:'<svg viewBox="0 0 26 24"><circle cx="13" cy="12" r="10"/><path stroke="#ff9d92" stroke-width="2.3" d="M9 8l8 8M17 8l-8 8"/></svg>'}
const OUT='cubic-bezier(.16,1,.3,1)',IN='cubic-bezier(.7,0,.84,0)',IO='cubic-bezier(.76,0,.24,1)'
const $=s=>document.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)],NS='http://www.w3.org/2000/svg'
const anims=[],funcs=[];window.CUES=[]
const A=(el,kf,at,dur,ease=OUT,fill='both')=>{const a=el.animate(kf,{delay:at*1000,duration:dur*1000,easing:ease,fill});a.pause();anims.push(a);return a}
const svg=(p,t,o)=>{const e=document.createElementNS(NS,t);for(const k in o)e.setAttribute(k,o[k]);p.append(e);return e}

function words(el){const walk=n=>{for(const c of [...n.childNodes]){
  if(c.nodeType===3){const f=document.createDocumentFragment();c.textContent.split(/(\s+)/).forEach(w=>{if(!w)return;if(/^\s+$/.test(w))return f.append(' ');const s=document.createElement('span');s.className='w';const i=document.createElement('i');i.textContent=w;s.append(i);f.append(s)});c.replaceWith(f)}
  else if(c.classList&&(c.classList.contains('sw')||c.classList.contains('n'))){const s=document.createElement('span');s.className='w';s.style.overflow=c.classList.contains('sw')?'visible':'hidden';const i=document.createElement('i');c.replaceWith(s);s.append(i);i.append(c);if(c.classList.contains('sw')){s.style.overflow='hidden'}}
  else if(c.childNodes&&c.tagName!=='BR')walk(c)}};walk(el);return $$('.w>i',el)}

async function build(){
 await document.fonts.ready;await Promise.all([...['400 100px "Instrument Serif"','italic 400 100px "Instrument Serif"','400 30px Inter','500 30px Inter'].map(f=>document.fonts.load(f)),...$$('img').map(i=>i.decode())])
 for(const s of $$('.s')){const S=+s.dataset.s,E=+s.dataset.e;funcs.push(t=>s.style.visibility=t>=S&&t<E?'visible':'hidden');CUES.push(['scene',S])
  for(const el of $$('[data-in]',s)){const a=S+ +el.dataset.in,ws=words(el),big=/H1|H2/.test(el.tagName),g=big?.055:.028
   ws.forEach((w,i)=>{A(w,[{transform:'translateY(118%) rotate(4deg)'},{transform:'none'}],a+i*g,big?1:.8,OUT,'both')
    if(el.dataset.out)A(w,[{transform:'none'},{transform:'translateY(-118%)'}],S+ +el.dataset.out+i*.012,.38,IN,'forwards')})}
  for(const el of $$('.sw',s)){const at=S+ +el.dataset.at,sp=document.createElement('span');sp.textContent=el.textContent;el.textContent='';el.append(sp);el.insertAdjacentHTML('beforeend',IC[el.dataset.ic]);const ic=el.lastChild
   const w0=sp.offsetWidth,w1=ic.getBoundingClientRect().width+6;el.style.width=w0+'px'
   A(sp,[{transform:'none'},{transform:'translateY(-125%)'}],at,.6,IO);A(ic,[{transform:'translateY(130%) rotate(14deg)'},{transform:'none'}],at+.1,.85)
   A(el,[{width:w0+'px'},{width:w1+'px'}],at+.05,.7,IO);CUES.push(['swap',at+.2])}
  for(const n of $$('.n',s)){const at=S+ +n.dataset.at,d=+n.dataset.d,to=+n.dataset.to;n.style.fontVariantNumeric='tabular-nums';funcs.push(t=>{const k=Math.min(1,Math.max(0,(t-at)/d)),e=1-Math.pow(1-k,4);n.textContent=Math.round(to*e).toLocaleString('en-US')})}}
 // 46 aircraft
 const P=$('#planes');for(let i=0;i<46;i++){const d=document.createElement('div');d.innerHTML=IC.plane;Object.assign(d.style,{position:'absolute',left:(i%7)*98+'px',top:Math.floor(i/7)*102+'px',width:'74px',color:'#f7f3ee'});P.append(d)
  A(d,[{opacity:0,transform:'translateY(46px)'},{opacity:.92,transform:'none'}],5.4+1.4+i*.028,.7);A(d,[{opacity:.92,transform:'none'},{opacity:0,transform:'translateY(-40px)'}],5.4+5.7+i*.004,.35,IN,'forwards')}
 // bento
 const cs=$$('#bento .b');cs.forEach((c,i)=>{A(c,[{opacity:0,transform:'translateY(90px) scale(.96)'},{opacity:1,transform:'none'}],16.45+i*.16,1.05);A(c,[{opacity:1,transform:'none'},{opacity:0,transform:`translate(${[500,-500,400,-600][i]}px,${[260,260,-200,-200][i]}px) scale(.35)`}],22.5+i*.04,.65,IN,'forwards');CUES.push(['tick',16.5+i*.16])})
 const C=$('#chain'),nodes=[[90,'1999'],[455,'2004'],[820,'2013']];nodes.forEach(([x,y],i)=>{const g=svg(C,'g',{});svg(g,'rect',{x:x-75,y:62,width:190,height:104,rx:20,fill:'#15171f',stroke:'rgba(255,255,255,.35)','stroke-width':1.8});const t=svg(g,'text',{x:x+20,y:130,'text-anchor':'middle',fill:'#f7f3ee',stroke:'none','font-size':52,'font-family':'Instrument Serif'});t.textContent=y;A(g,[{opacity:0},{opacity:1}],19.0+i*.5,.5)
  if(i){const L=svg(C,'path',{d:`M${x-77} 114H${x-173}`,stroke:'#ff9d92','stroke-width':3,pathLength:1,'stroke-dasharray':1});A(L,[{strokeDashoffset:1},{strokeDashoffset:0}],19.3+i*.5,.45,IO);const pg=svg(C,'path',{d:`M${nodes[i-1][0]-60} 150L${nodes[i-1][0]+100} 78`,stroke:'#ff9d92','stroke-width':4,pathLength:1,'stroke-dasharray':1});A(pg,[{strokeDashoffset:1},{strokeDashoffset:0}],19.6+i*.5,.4,IO);CUES.push(['tick',19.6+i*.5])}})
 // the real 289 directives of the replay, in order and to scale: scattered sheets pour into one strip
 const T=DATA.T,tot=T[T.length-1][1]+T[T.length-1][2],X=o=>160+o/tot*1600,lit=new Set(DATA.lit)
 let r=7;const R=()=>(r=(r*16807)%2147483647)/2147483647
 T.forEach((t,i)=>{const w=Math.max(1.6,t[2]/tot*1600-1.1),e=svg($('#pour'),'rect',{x:X(t[1]).toFixed(2),y:120,width:w.toFixed(2),height:170,fill:'#f7f3ee'});e.style.transformBox='fill-box';e.style.transformOrigin='center'
  const dx=(R()-.5)*900,dy=(R()-.5)*330,ro=(R()-.5)*150
  A(e,[{opacity:0,transform:`translate(${dx}px,${dy+150}px) rotate(${ro}deg) scale(1,.34)`},{opacity:.55,transform:`translate(${dx}px,${dy}px) rotate(${ro*.8}deg) scale(1,.34)`}],23.3+i*.0012,.9)
  A(e,[{opacity:.55,transform:`translate(${dx}px,${dy}px) rotate(${ro*.8}deg) scale(1,.34)`},{opacity:.95,transform:'none'}],26.2+i*.0028,1.25,IO,'forwards')
  A(e,[{opacity:.95,transform:'none'},{opacity:0,transform:`translateX(${(960-X(t[1])).toFixed(1)}px) scale(1,.2)`}],30.35,.6,IN,'forwards')})
 CUES.push(['pour',26.2])
 // what a 128K search leaves
 const G=$('#strip');T.forEach((t,i)=>{const w=Math.max(1.6,t[2]/tot*1600-1.1),k=i===DATA.hit,e=svg(G,'rect',{x:X(t[1]).toFixed(2),y:60,width:(k?Math.max(w,9):w).toFixed(2),height:170,fill:lit.has(i)?'#cdb0ff':k?'#ff9d92':'#f7f3ee'});e.style.transformBox='fill-box';e.style.transformOrigin='center bottom'
  A(e,[{transform:'scaleY(0)',opacity:.95},{transform:'none',opacity:.95}],43.3+i*.0022,.8)
  if(!lit.has(i))A(e,[{opacity:.95,transform:'none'},{opacity:k?1:.1,transform:k?'none':'scaleY(.8)'}],45.5+R()*.6,.6,IO,'forwards')
  A(e,[{transform:lit.has(i)||k?'none':'scaleY(.8)'},{transform:'scaleY(0)'}],52.85,.4,IN,'forwards')})
 const hx=X(T[DATA.hit][1])+5,mk=svg(G,'g',{});svg(mk,'path',{d:`M${hx} 240v34`,stroke:'#ff9d92','stroke-width':3});const mt=svg(mk,'text',{x:hx,y:314,'text-anchor':'middle',fill:'#ff9d92','font-size':34,'font-family':'Inter','font-weight':500});mt.textContent='AD 2004-18-06';A(mk,[{opacity:0,transform:'translateY(26px)'},{opacity:1,transform:'none'}],49.2,.7);A(mk,[{opacity:1},{opacity:0}],52.85,.3,IN,'forwards');CUES.push(['cut',45.5],['low',49.2])
 // logos arrive where the sentence was
 const L1=$('#logo1');L1.style.marginLeft=-L1.getBoundingClientRect().width/2+'px';A(L1,[{clipPath:'inset(0 100% 0 0)',transform:'translateX(60px)'},{clipPath:'inset(0 0% 0 0)',transform:'none'}],32.6,1.1,IO);A(L1,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-50px)'}],34.55,.4,IN,'forwards');CUES.push(['logo',32.7])
 const L2=$('#logo2');L2.style.marginLeft=-L2.getBoundingClientRect().width/2+'px';A(L2,[{clipPath:'inset(0 100% 0 0)',transform:'translateX(60px)'},{clipPath:'inset(0 0% 0 0)',transform:'none'}],70.75,1.2,IO);CUES.push(['logo',70.9])
 // real screens: the frame stays put, the page inside moves closer
 const z=(k,x,y)=>`scale(${k}) translate(${-x}px,${-y}px)`
 const fin=(f,s,e)=>{A(f,[{opacity:0,transform:'translateY(130px) scale(.97)'},{opacity:1,transform:'none'}],s+.2,1.2);A(f,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-90px)'}],e,.4,IN,'forwards')}
 fin($('#f1'),35,42.75);A($('#f1 img'),[{transform:DATA.z1[0]},{transform:DATA.z1[1]}],36.4,1.9,IO)
 fin($('#f2'),59.6,67.15);for(const i of $$('#f2 img'))A(i,[{transform:DATA.z2[0]},{transform:DATA.z2[1]}],61.2,1.9,IO)
 A($('#m1'),[{opacity:0},{opacity:1}],64.6,.12,'linear');const c=$('#cur');A(c,[{transform:'translate(760px,820px)'},{transform:`translate(${DATA.cur[0]}px,${DATA.cur[1]}px)`}],63.3,1.15,IO);A(c,[{width:'62px'},{width:'52px',offset:.4},{width:'62px'}],64.48,.3,'linear','forwards');CUES.push(['click',64.58])
 $$('#tags .tag').forEach((g,i)=>{A(g,[{opacity:0,transform:'translateY(50px)'},{opacity:1,transform:'none'}],55.1+i*.45,.8);A(g,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-40px)'}],59.15+i*.02,.35,IN,'forwards');CUES.push(['tick',55.15+i*.45])})
 document.body.style.opacity=1}
// Finished-video seconds to film seconds. The film plays at normal speed and waits on still moments (h) until the voice catches up.
const film=t=>{const s=SYNC.seg.find(s=>t<s[1])||SYNC.seg.at(-1),[a0,a1,f0,f1,h,q]=s,u=Math.min(t,a1)-a0,D=a1-a0,F=f1-f0;return D<=F?(u<D-q?f0+u:f1-(D-u)):u<h-f0?f0+u:u<D-(f1-h)?h:f1-(D-u)}
const unfilm=f=>{const s=SYNC.seg.find(s=>f<s[3])||SYNC.seg.at(-1),[a0,a1,f0,f1,h,q]=s,D=a1-a0,F=f1-f0;return D<=F?(f>=f1-q?a1-(f1-f):a0+Math.min(f-f0,D-q)):f<=h?a0+f-f0:a1-(f1-f)}
let shown=-1;const sub=t=>{let k=-1;SYNC.subs.forEach((l,i)=>{if(t>=l[0][1]-.1)k=i});const l=SYNC.subs[k],box=$('#sub');if(!l||t>l.at(-1)[2]+.45){box.textContent='';shown=-1;return}
 if(k!==shown){box.innerHTML='';l.forEach(w=>{const s=document.createElement('span');s.textContent=w[0];box.append(s)});shown=k}
 let n=-1;l.forEach((w,i)=>{if(t>=w[1]-.03)n=i});[...box.children].forEach((s,i)=>s.className=i<n?'past':i===n?'now':'')}
window.seek=ms=>{const f=film(ms/1000);funcs.forEach(g=>g(f));anims.forEach(a=>a.currentTime=f*1000);sub(ms/1000)}
window.ready=build().then(()=>{seek(0);if(location.hash==='#play'){const s=performance.now();(function f(){seek(performance.now()-s);requestAnimationFrame(f)})()}return{total:SYNC.total,cues:CUES.map(([k,f])=>[k,unfilm(f)])}})
