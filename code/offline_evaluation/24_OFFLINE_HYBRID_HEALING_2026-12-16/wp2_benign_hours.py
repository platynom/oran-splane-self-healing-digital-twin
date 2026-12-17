"""Distinct benign time behind the healer-v3 false-action rate (paper v2.1 Sec. IV-K): 13.8 h, 5 false holdovers."""
import json,pandas as pd,pickle
T=json.load(open('/home/claude/improve/replay/trials.json')); R=json.load(open('hv3_results.json'))
orig=[l.split('|')[1] for l in R if l.startswith('ORIG|')]
ben=[t for t in orig if t.split('_r')[0] in ('null_switch','b2_cpu_stress')]; att=[t for t in orig if t not in ben]
pre=sum(T[t]['inj']-T[t]['start'] for t in att)/3600; full=sum(T[t]['end']-T[t]['start'] for t in ben)/3600
prev3=sum(1 for l,r in R.items() for g,a in r['v3'].items() for x in a if x[1]<T[l.split('|')[1]]['inj']-1)
S=pickle.load(open('/home/claude/owl/stream.pkl','rb')); ov=S[S.grp=='overnight']
o=json.load(open('/home/claude/owl/owl_stream_outputs.json')); od=pd.DataFrame(o['OWL-O1-asym (post-hoc: benign memory cannot veto ATTACK)'])
fa=od[(od.grp=='overnight')&(od.pred=='ATTACK')].merge(ov[['unit','A']],on='unit',how='left')
ovh=len(ov)*42/3600; tot=pre+full+ovh
print(f'replays {len(R)}; distinct benign replay: {len(att)} attack-trial pre-rolls {pre:.2f} h + {len(ben)} benign trials {full:.2f} h = {pre+full:.2f} h; v3 actions before injection (all gates) = {prev3}')
print(f'overnight benign stream: {len(ov)} segments = {ovh:.2f} h; M-TF ATTACK = {(ov.A=="ATTACK").sum()}; OWL-asym false ATTACK = {len(fa)}, of which M-TF also ATTACK = {(fa.A=="ATTACK").sum()} (both v3 gates fire)')
print(f'total benign {tot:.1f} h; 5 false holdovers -> {5/tot*24:.1f} per 24 h; rule healer v2 false actions 0 (rule v4 ATTACK overnight = {(ov.v4=="ATTACK").sum()})')
