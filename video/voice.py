"""Voiceover, word timings and the map from finished-video time to film time.
Each scene line: what is shown in the subtitle; {shown|spoken} where the two differ; @12.3 pins the next word to that film second."""
import asyncio, json, re, subprocess, sys, wave, numpy as np, edge_tts
VOICE=sys.argv[1] if len(sys.argv)>1 else 'en-US-AvaMultilingualNeural'
SC=[(0,"In {2004,|two thousand four,} the FAA told airlines to check older Boeing {737s|seven thirty sevens} for @2.3 cracks."),
(5.4,"One airline kept flying without the checks. @6.9 {46|Forty six} planes. @7.9 Nearly {60,000|sixty thousand} flights."),
(11.6,"So which orders still count, for this @13.3 plane, on this @14.2 day?"),
(16.4,"There are {778|seven hundred seventy eight} orders for the {737|seven thirty seven} alone. That's {1.3|one point three} million tokens of small print. @19.0 And they keep cancelling each other."),
(23.2,"So we stopped cutting it up. @26.6 Every order, oldest first, goes into one request."),
(31,"One request. Every order. @32.7 That's InForce, built on {SubQ|Sub Q} Savant."),
(35,"We asked it about day one of the missed checks. @37.1 The {2004|two thousand four} order was there. @38.8 All three runs listed it, @40.0 and our code matched the FAA's own words."),
(43.2,"Now @44.3 split it. @45.6 A {128K|one twenty eight K} search sees {62|sixty two} of those {289.|two hundred eighty nine.} @49.0 The {2004|two thousand four} order isn't one of them. @50.7 {118|One hundred eighteen} of {155|one hundred fifty five} answers lose their evidence."),
(53.4,"And it tells you when it isn't sure. @55.1 Certain, trust, check, or doubt."),
(59.6,"Give it an aircraft's status sheet. It flags what's missing, replaced, or never applied. @63.4 Then a person decides. @64.6 Right, or @65.25 wrong."),
(67.6,"Every directive. One request. @71.1 Try it yourself, at {tryinforce.vercel.app|try in force dot vercel dot app.}")]
HOLDS=[4.7,6.75,7.85,10.9,13.2,14.15,15.7,18.6,22.3,25.9,30.2,32.4,34.4,36.4,38.7,39.9,42.5,44.2,45.35,48.8,50.6,52.6,55.0,58.9,63.15,64.5,65.2,66.9,70.3,74.4]
END,SR=75,48000
async def say(text):
    mp3,b=b'',[]
    async for c in edge_tts.Communicate(text,VOICE,rate='-3%',boundary='WordBoundary').stream():
        if c['type']=='audio': mp3+=c['data']
        elif c['type']=='WordBoundary': b.append((c['offset']/1e7,c['duration']/1e7,c['text']))
    pcm=subprocess.run(['ffmpeg','-loglevel','error','-i','-','-f','s16le','-ac','1','-ar',str(SR),'-'],input=mp3,capture_output=True).stdout
    return np.frombuffer(pcm,'<i2')/32768,b
async def main():
    plan=[]
    for film,line in SC:
        toks=[]; pin=None
        for m in re.finditer(r'@([\d.]+)|\{([^|]+)\|([^}]+)\}|(\S+)',line):
            if m[1]: pin=float(m[1]); continue
            toks.append([m[2] or m[4],m[3] or m[4],pin]); pin=None
        plan.append((film,toks))
    clips=await asyncio.gather(*(say(' '.join(x[1] for x in t)) for _,t in plan))
    t=.35; subs,anchors,parts=[],[],[]
    for (film,toks),(pcm,b) in zip(plan,clips):
        if film==43.2: t+=.5                     # a beat before the cut
        spoken=' '.join(x[1] for x in toks); pos=0; at=[]
        for o,d,w in b:
            i=spoken.lower().find(w.lower(),pos)
            if i<0: print('unmatched',w); continue
            at.append((i,o,o+d)); pos=i+len(w)
        anchors.append((film,t-(.7 if film==43.2 else .2) if film else 0)); c=0; line=[]
        for shown,sp,pin in toks:
            mine=[x for x in at if c<=x[0]<c+len(sp)]; c+=len(sp)+1
            if not mine: print('no timing for',shown); continue
            s,e=t+mine[0][1],t+mine[-1][2]
            if pin: anchors.append((pin,max(0,s-.12)))
            line.append([shown,round(s,3),round(e,3)])
            if shown[-1] in '.?' or (shown[-1]==',' and len(line)>4) or len(line)>=13: subs.append(line); line=[]
        if line: subs.append(line)
        last=at[-1][2]; parts.append((t,pcm)); t+=last+1.0
    total=round(t+2.2,2); anchors.append((END,total)); anchors.sort()
    seg=[]; starts=[f for f,_ in SC]+[END]
    for (f0,a0),(f1,a1) in zip(anchors,anchors[1:]):
        h=next((x for x in HOLDS if f0<x<=f1),f1); h=max([x for x in HOLDS if f0<x<=f1] or [f1]); tail=.7 if f1 in starts else .3; seg.append([a0,a1,f0,f1,h,tail])
        if a1-a0<f1-f0: print(f'{f0}-{f1}: skips film {f0+a1-a0-tail:.2f} to {f1-tail:.2f}')
    v=np.zeros(int(total*SR))
    for a,p in parts: i=int(a*SR); v[i:i+len(p)]+=p[:len(v)-i]
    np.save('voice.npy',v); open('sync.js','w',encoding='utf8').write('const SYNC='+json.dumps({'total':total,'seg':seg,'subs':subs},ensure_ascii=False))
    print('total',total,'lines',len(subs))
asyncio.run(main())
