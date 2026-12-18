import os, glob, json, sys
from concurrent.futures import ProcessPoolExecutor
from transforms import transform, VARIANTS
SL=sorted(glob.glob('/home/claude/ai2/run2/slices/*__inj.pcap'))
SL=[s for s in SL if not os.path.basename(s).startswith(('null','b2'))]
def job(a):
    v,s=a; d=f'var/{v}'; os.makedirs(d,exist_ok=True); out=f'{d}/{os.path.basename(s)}'
    if not os.path.exists(out): transform(s,out,v if v!='orig' else 'none',None)
    return out
if __name__=='__main__':
    jobs=[(v,s) for v in VARIANTS for s in SL]
    with ProcessPoolExecutor(2) as ex: R=list(ex.map(job,jobs))
    print(len(SL),'slices x',len(VARIANTS),'variants =',len(R))
