"""A quiet bed made from scratch (no samples, nothing to license): soft chords, and a small sound on each cue."""
import json, wave, numpy as np
V=np.load("voice.npy"); SR=48000; D=len(V)/SR; K=D/75; n=len(V); t=np.arange(n)/SR; L=np.zeros(n); R=np.zeros(n); rng=np.random.default_rng(4)
hz=lambda m:440*2**((m-69)/12)
chords=[(0,11.6,(38,50,57,62,65)),(11.6,23.2,(34,46,53,62,65)),(23.2,35,(41,53,57,60,69)),(35,43.2,(38,50,57,65,69)),(43.2,53.4,(34,46,53,58,65)),(53.4,67.6,(36,48,55,64,67)),(67.6,75,(41,53,60,65,69))]
for a,b,ns in chords:
    a,b=a*K,b*K
    e=np.clip((t-a+.6)/2.2,0,1)*np.clip((b+1.6-t)/2.2,0,1); e=e*e*(3-2*e)
    for i,m in enumerate(ns):
        f=hz(m); w=sum(np.sin(2*np.pi*f*h*(1+d)*t+rng.random()*6.28)*g for h,g in((1,1),(2,.22),(3,.07)) for d in(-.0011,.0013))
        w*=e*(.030 if i else .045)*(1+.25*np.sin(2*np.pi*(.07+.02*i)*t+i)); p=.5+.28*np.sin(i*2.1); L+=w*(1-p); R+=w*p
def add(at,s,pan=.5):
    i=int(at*SR); j=min(n,i+len(s)); L[i:j]+=s[:j-i]*(1-pan); R[i:j]+=s[:j-i]*pan
def env(d,k): x=np.arange(int(SR*d))/SR; return x,np.exp(-x*k)*np.clip(x/.004,0,1)
def noise(d,w): x=rng.standard_normal(int(SR*d)); return np.convolve(x,np.ones(w)/w,'same')
for kind,at in json.load(open('cues.json')):
    if kind=='scene' and at>0: x,_=env(.5,1); add(at-.12,noise(.5,24)*np.sin(np.pi*x/.5)**2*.10)
    if kind=='swap': x,e=env(.5,13); add(at,(np.sin(2*np.pi*hz(81)*x)+.4*np.sin(2*np.pi*hz(93)*x))*e*.10,.6)
    if kind=='tick': x,e=env(.18,38); add(at,np.sin(2*np.pi*hz(74)*x)*e*.10,.4)
    if kind=='click': x,e=env(.06,120); add(at,(noise(.06,3)*.5+np.sin(2*np.pi*1900*x))*e*.16)
    if kind=='logo': 
        for k,m in enumerate((65,69,72,77)): x,e=env(2.4,2.1); add(at+k*.07,np.sin(2*np.pi*hz(m)*x)*e*.075,.3+.13*k)
    if kind in('cut','low'): x,e=env(1.6,3.2); add(at,np.sin(2*np.pi*(52*x+9*(1-np.exp(-x*9))))*e*.36)
    if kind=='pour': x,_=env(2.1,1); add(at,noise(2.1,10)*np.sin(np.pi*np.clip(x/2.1,0,1))**2*.075)
S=np.stack([L,R],1); S*=np.clip(t/.5,0,1)[:,None]*np.clip((D-t)/1.6,0,1)[:,None]; S=np.tanh(S/np.abs(S).max()*1.1)*.62
# the voice leads; the bed steps back while she speaks
w=SR//4; c=np.cumsum(np.abs(np.pad(V,(w//2,w-w//2)))); lv=(c[w:]-c[:-w])/w; duck=1-.55*np.clip(lv/(lv.max()*.25),0,1); V=V/np.abs(V).max()*.80
S=S*duck[:,None]*.50+V[:,None]; S=np.clip(S,-.97,.97)
w=wave.open('bed.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((S*32767).astype('<i2').tobytes()); w.close(); print('peak',abs(S).max(),'rms',S.std())
