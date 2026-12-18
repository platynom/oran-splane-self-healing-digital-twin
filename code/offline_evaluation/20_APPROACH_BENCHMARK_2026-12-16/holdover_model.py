# MODEL (not measured): phase error the client would accumulate if, on detection, it froze its servo at the mean frequency of the
# preceding 10 s and free-ran (holdover) instead of following the attacker or isolating it. Input: measured servo frequency (ppb) from
# PC3 ptp4l summary lines during benign periods of Run 2. Error(tau) = sum over 1 s steps of (f(t) - f_frozen) * 1 s.
import re, numpy as np
T=[];F=[];RMS=[]
for l in open('/tmp/r2/logs/ptp4l_slave.log'):
    m=re.match(r'ptp4l\[(\d+\.\d+)\]: rms\s+(\d+) max\s+(\d+) freq\s+([+-]\d+)',l)
    if m: T.append(float(m.group(1))); F.append(float(m.group(4))); RMS.append(float(m.group(2)))
T=np.array(T); F=np.array(F); RMS=np.array(RMS); ok=RMS<110000; dt=np.median(np.diff(T)); print('samples',len(F),'interval s',dt)
# use only stretches without servo resets: freq continuous, |rms|<110 us
R=[]
rng=np.random.default_rng(0)
for tau in [10,30,60,120,300]:
    errs=[]
    cand=[st for st in range(10,len(F)-tau-1) if ok[st-10:st+tau].all()]
    for st in rng.choice(cand,min(3000,len(cand)),replace=False):
        f0=F[st-10:st].mean(); seg=F[st:st+int(tau/dt)]
        errs.append(abs(((seg-f0)*1e-9*dt).sum()))
    e=np.array(errs)*1e6; R.append((tau,np.median(e),np.percentile(e,95),e.max()))
for tau,med,p95,mx in R: print(f'tau={tau:4d}s holdover phase error median {med:8.2f} us  p95 {p95:8.2f} us  max {mx:8.2f} us')
