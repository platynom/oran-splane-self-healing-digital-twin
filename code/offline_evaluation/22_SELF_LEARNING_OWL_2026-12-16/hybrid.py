# Post-hoc combination (designed after the OWL results): rule acts; OWL acts only on attack classes it has LEARNED (memory hit);
# OWL zero-day alarms (stage A) are escalated, never acted on, the first time.
import json, pandas as pd, numpy as np
def comb(rule,pred,src):
    if rule=='ATTACK': return 'ATTACK'
    if pred=='ATTACK' and str(src).startswith(('memory:','mem:')) and not str(src).endswith('BENIGN'): return 'ATTACK'
    if pred in('ATTACK','UNKNOWN') and not str(src).startswith(('memory:','mem:')): return 'UNKNOWN'
    return 'BENIGN'
# hardware
O=json.load(open('owl_stream_outputs.json')); S=pd.read_pickle('stream.pkl'); S['k']=S.day+'|'+S.unit; S=S.drop_duplicates('k').set_index('k')
D=pd.DataFrame(O['OWL-O1-asym (post-hoc: benign memory cannot veto ATTACK)'])
D['v4']=(D.day+'|'+D.unit).map(S.v4); D['hyb']=[comb(r,p,s) for r,p,s in zip(D.v4,D.pred,D.src)]
def tab(D,col):
    return D.groupby(['day','grp'])[col].apply(lambda s:f"{(s=='ATTACK').sum()}/{len(s)}"+(f" U{(s=='UNKNOWN').sum()}" if (s=='UNKNOWN').any() else ''))
print(pd.DataFrame({'RULE v4':tab(D,'v4'),'RULE v4 + learned OWL':tab(D,'hyb')}).to_string())
# software
R=pd.read_csv('owl_sw_runs.csv'); v=json.load(open('/home/claude/improve/rule_v6/v6_d1_runs.json'))
for rule in ['v3','v6']:
    m={r['run']:r[rule] for r in v}; x=R[R.method=='OWL-O1-asym'].copy(); x['h']=[comb(m[r],p,s) for r,p,s in zip(x.run,x.pred,x.src)]
    a=x[x.truth=='ATTACK']; b=x[x.truth=='BENIGN']
    print(f'software RULE {rule} + learned OWL: attack act {(a.h=="ATTACK").mean():.3f} esc {(a.h=="UNKNOWN").mean():.3f} silent {(a.h=="BENIGN").mean():.3f} | benign falseACT {(b.h=="ATTACK").mean():.3f} esc {(b.h=="UNKNOWN").mean():.3f}')
    print(x.groupby('scen').h.apply(lambda s:f"{(s=='ATTACK').mean():.2f}/{(s=='UNKNOWN').mean():.2f}").to_string())
