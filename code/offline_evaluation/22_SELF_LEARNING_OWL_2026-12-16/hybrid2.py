import json, pandas as pd
exec(open('hybrid.py').read().split('# hardware')[0])
O=json.load(open('owl_stream_outputs.json')); S=pd.read_pickle('stream.pkl'); S['k']=S.day+'|'+S.unit; S=S.drop_duplicates('k').set_index('k')
D=pd.DataFrame(O['OWL-O1 (analyst labels)']); D['v4']=(D.day+'|'+D.unit).map(S.v4); D['h']=[comb(r,p,s) for r,p,s in zip(D.v4,D.pred,D.src)]
t=D.groupby(['day','grp']).h.apply(lambda s:f"{(s=='ATTACK').sum()}/{len(s)}"+(f" U{(s=='UNKNOWN').sum()}" if (s=='UNKNOWN').any() else '')); print('HW rule v4 + learned OWL (benign memory may veto):'); print(t.to_string())
print('labels',int(D.label_req.sum()))
R=pd.read_csv('owl_sw_runs.csv'); v=json.load(open('/home/claude/improve/rule_v6/v6_d1_runs.json'))
for rule in ['v3','v6']:
    m={r['run']:r[rule] for r in v}; x=R[R.method=='OWL-O1'].copy(); x['h']=[comb(m[r],p,s) for r,p,s in zip(x.run,x.pred,x.src)]
    a=x[x.truth=='ATTACK']; b=x[x.truth=='BENIGN']
    print(f'SW rule {rule} + learned OWL (veto): attack act {(a.h=="ATTACK").mean():.3f} esc {(a.h=="UNKNOWN").mean():.3f} silent {(a.h=="BENIGN").mean():.3f} | benign falseACT {(b.h=="ATTACK").mean():.3f} esc {(b.h=="UNKNOWN").mean():.3f} | labels/order {x.req.sum()/50:.1f}')
    print(x.groupby('scen').h.apply(lambda s:f"{(s=='ATTACK').mean():.2f}/{(s=='UNKNOWN').mean():.2f}").to_string())
