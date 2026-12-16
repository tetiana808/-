import sys,glob,re,numpy as np,difflib
from faster_whisper import WhisperModel
script,cache=sys.argv[1:3]
s=[]
for l in open(script):
    l=l.strip()
    if not l or l.startswith('@') or l=='[ПАУЗА]': continue
    s+=[x for x in re.split(r"(?<=[.!?…])\s+",l) if x]
m=WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=2)
norm=lambda t:re.sub(r'[^а-яё ]','',t.lower().replace('ё','е')).split()
bad=[]
for f in sorted(glob.glob(cache+'/*.npy')):
    i=int(f[-8:-4]); a=np.load(f).astype(np.float32)
    import scipy.signal as ss
    a16=ss.resample_poly(a,2,3)
    segs,_=m.transcribe(a16,language='ru',beam_size=1,vad_filter=False)
    hyp=' '.join(x.text for x in segs)
    r=difflib.SequenceMatcher(None,norm(s[i]),norm(hyp)).ratio()
    if r<0.8: bad.append(i); print(i,round(r,2),'|',s[i],'|',hyp,flush=True)
print('BAD',bad)
