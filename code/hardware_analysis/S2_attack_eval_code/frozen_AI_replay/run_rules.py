import importlib.util, json, glob, os, csv, sys
from concurrent.futures import ProcessPoolExecutor
def load(n):
    s=importlib.util.spec_from_file_location(n,n+'.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def work(p):
    ext=load('ptp_deep_extract'); base=load('decision_rule'); v3=load('decision_rule_v3'); v4=load('decision_rule_v4')
    name=os.path.basename(p)[:-5]; deep=f'deep/{name}.csv'
    if not os.path.exists(deep): ext.extract(p,deep)
    cb=json.load(open('context_b.json')); ce=json.load(open('context_b_emul.json'))
    out={'slice':name}
    for tag,fn,ctx in [('base',base.decide,cb),('v3',v3.decide_v2,cb),('v4',v4.decide_v2,ce)]:
        v,h,why,ev=fn(deep,ctx); out[tag]=v; out[tag+'_hint']=h; out[tag+'_why']=' | '.join(map(str,why))[:400]
    return out
if __name__=='__main__':
    os.makedirs('deep',exist_ok=True)
    with ProcessPoolExecutor(8) as ex: R=list(ex.map(work,sorted(glob.glob('slices/*.pcap'))))
    w=csv.DictWriter(open('rule_verdicts.csv','w',newline=''),fieldnames=R[0].keys()); w.writeheader(); w.writerows(R)
    print('done',len(R))
