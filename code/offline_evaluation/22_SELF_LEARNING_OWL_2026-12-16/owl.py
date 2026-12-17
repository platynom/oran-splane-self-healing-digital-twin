import sys, re, csv, json, numpy as np, pandas as pd
sys.path.insert(0,'/home/claude/bench'); from common import *
import re as _re
def parse(path):
    R=[]
    for b in open(path).read().split('### ')[1:]:
        t=float(b.split('\n',1)[0]); ps=_re.search(r'portState\s+(\S+)',b); gm=_re.search(r'grandmasterIdentity\s+(\S+)',b); off=_re.search(r'offsetFromMaster\s+(\S+)',b)
        R.append((t,ps.group(1) if ps else None,gm.group(1) if gm else None,float(off.group(1)) if off else np.nan))
    return pd.DataFrame(R,columns=['t','state','gm','off']).sort_values('t')
# ---------- segment table with times ----------
def s2_slice_starts():
    B='/home/claude/bench/data/session2_attacks_2026-12-08/attack_logs/capture_attack_logs/logs'
    cap={}; lead={}
    for r in csv.reader(open(f'{B}/events.csv')):
        m=re.match(r'(.+_r\d|b2_cpu_stress)_(start|inj_start|inj_end|end)$',r[2])
        if m: cap.setdefault(m.group(1),{})[m.group(2)]=float(r[0])
        if r[2] in('leadin_start','leadin_end'): lead[r[2]]=float(r[0])
    S={'leadin__full':lead['leadin_start']}
    for n,m in cap.items():
        S[f'{n}__full']=m['start']; S[f'{n}__pre']=m['start']; S[f'{n}__inj']=m['start']+306.25
    t=1796743537+120; k=0
    while t+600<=1796785400: S[f'overnight_{k:02d}__full']=t; t+=600; k+=1
    return S
def seg_table(W,starts,day):
    E=W.groupby('unit')[FEAT].mean(); g=W.groupby('unit').agg(slice=('slice','first'),seg=('seg','first'),grp=('grp','first'),cls=('cls','first'),truth=('truth_label','first'),part=('part','first'))
    g=g.join(E); g['t']=g.slice.map(starts)+42*g.seg; g['day']=day; return g.reset_index()
s2=load_s2(); r2=load_r2()
T2=seg_table(s2,s2_slice_starts(),'S2'); TR=seg_table(r2,{n:a for n,a,b in json.load(open('/home/claude/ai2/run2/slices.json'))['slices']},'R2')
# stage A verdicts
def mtf3(df,cal,mode='pred_a05'):
    x=df[(df.model=='M-TF_ctx')&(df.cal==cal)]
    if 'mode' in x: x=x[x['mode']==mode]
    return x.groupby('run_id').pred.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN'))
A2=mtf3(pd.read_csv('/home/claude/ai2/gate/MTF_eval/mtf_segment_verdicts.csv'),'S-HW-COMM (lead-in recalibrated)')
AR=mtf3(pd.read_csv('/home/claude/ai2/run2/ai_segment_verdicts_run2.csv'),'lead-in')
T2['A']=T2.unit.map(A2); TR['A']=TR.unit.map(AR)
# rules
RH=pd.read_csv('/home/claude/bench/out/rule_hw_segments.csv')
for T,s in [(T2,'S2'),(TR,'R2')]:
    x=RH[RH.session==s].set_index('unit'); T['v4']=T.unit.map(x.v4); T['v5']=T.unit.map(x.v5)
# victim health oracle
P2=pd.read_csv('/home/claude/s2an/out/slave_pmc.csv'); P2['bad']=(P2.state!='SLAVE')|(P2.gm_id!='2c58b9.fffe.943fba')|(P2.offset.abs()>110000)
PR=parse('/tmp/r2/logs/pmc_glab-System-Product-Name.log'); PR['bad']=(PR.state!='SLAVE')|(PR.gm!='2c58b9.fffe.943fba')|(PR.off.abs()>110000)
def unhealthy(T,P):
    ts=P.t.to_numpy(); bad=P.bad.to_numpy(); out=[]
    for t in T.t:
        i,j=np.searchsorted(ts,[t,t+42]); out.append(bool(bad[i:j].any()) if j>i else False)
    return out
T2['unhealthy']=unhealthy(T2,P2); TR['unhealthy']=unhealthy(TR,PR)
S=pd.concat([T2,TR],ignore_index=True).sort_values('t').reset_index(drop=True); assert S[S.day=='S2'].t.max()<S[S.day=='R2'].t.min()
S.to_pickle('stream.pkl'); print(S.groupby(['day','grp']).agg(n=('unit','size'),A_att=('A',lambda s:(s=='ATTACK').sum()),unhealthy=('unhealthy','sum'),missingA=('A',lambda s:s.isna().sum())).to_string())
