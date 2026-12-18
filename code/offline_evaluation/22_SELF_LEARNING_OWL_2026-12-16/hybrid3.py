# Variant: learned BENIGN memory may also downgrade a RULE action to an escalation (never to silence).
import json, pandas as pd
def comb2(rule,pred,src):
    s=str(src); mem=s.startswith(('memory:','mem:'))
    if rule=='ATTACK': return 'UNKNOWN' if (mem and s.endswith('BENIGN')) else 'ATTACK'
    if pred=='ATTACK' and mem and not s.endswith('BENIGN'): return 'ATTACK'
    if pred in('ATTACK','UNKNOWN') and not mem: return 'UNKNOWN'
    return 'BENIGN'
R=pd.read_csv('owl_sw_runs.csv'); v=json.load(open('/home/claude/improve/rule_v6/v6_d1_runs.json'))
m={r['run']:r['v3'] for r in v}
for meth in ['OWL-O1','OWL-O1-asym']:
    x=R[R.method==meth].copy(); x['h']=[comb2(m[r],p,s) for r,p,s in zip(x.run,x.pred,x.src)]
    a=x[x.truth=='ATTACK']; b=x[x.truth=='BENIGN']
    print(f'SW rule v3 + {meth} memory that can also downgrade rule actions: attack act {(a.h=="ATTACK").mean():.3f} esc {(a.h=="UNKNOWN").mean():.3f} silent {(a.h=="BENIGN").mean():.3f} | benign falseACT {(b.h=="ATTACK").mean():.3f} esc {(b.h=="UNKNOWN").mean():.3f}')
    print(x.groupby('scen').h.apply(lambda s:f"{(s=='ATTACK').mean():.2f}/{(s=='UNKNOWN').mean():.2f}").to_string())
