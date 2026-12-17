import numpy as np, pandas as pd, json, glob, os
from common import *
rows=[]
def combine(r,m,policy):
    if policy=='OR': return np.where((r=='ATTACK')|(m=='ATTACK'),'ATTACK',np.where((r=='UNKNOWN')|(m=='UNKNOWN'),'UNKNOWN','BENIGN'))
    if policy=='AGREE':   # act only when both say ATTACK; any disagreement involving ATTACK -> escalate
        both=(r=='ATTACK')&(m=='ATTACK'); one=((r=='ATTACK')|(m=='ATTACK'))&~both
        return np.where(both,'ATTACK',np.where(one|(r=='UNKNOWN'),'UNKNOWN','BENIGN'))
    if policy=='RULE_VETO':  # rule decides; learned model can only downgrade ATTACK to UNKNOWN when it says BENIGN
        return np.where((r=='ATTACK')&(m=='BENIGN'),'UNKNOWN',r)
# P1
d1=load_d1(); truth=d1.groupby('run_id').truth_label.first()
R={os.path.basename(os.path.dirname(f)):json.load(open(f))['verdict'] for f in glob.glob('data/software_detection_168runs/corrected_final/cap/*/decision_v3.json')}
P=pd.read_csv(A+'results/predictions_s_loso_M_TF_ctx_run.csv')
mtf=P.groupby('run_id').run_pred.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN'))
G=pd.read_csv(A+'results/predictions_s_loso_M_GBT_ctx_run.csv'); mg=G[G.seed==0].set_index('run_id').run_pred
U=pd.DataFrame({'unit':list(mtf.index)}); U['grp']=U.unit.str.split('__').str[0]; U['truth_label']=U.unit.map(truth); U['r']=U.unit.map(R); U['mtf']=U.unit.map(mtf); U['mg']=U.unit.map(mg)
for pol in ['OR','AGREE','RULE_VETO']:
    for mn in ['mtf','mg']:
        x=U.copy(); x['pred']=combine(x.r.values,x[mn].values,pol); rows+=summarize(x,f'HYB-{pol}(RULE,{ "MTF" if mn=="mtf" else "MGBT"})','P1')
# P2 (R2): v5 + M-TF 3of5 / M-GBT from the pre-registered secondary run
F=pd.read_csv('/home/claude/ai2/run2/fusion_segments_run2.csv'); RH=pd.read_csv('out/rule_hw_segments.csv'); RH=RH[RH.session=='R2'].set_index('unit')
F['r']=F.run_id.map(RH.v5); F['mtf']=np.where(F.tf_attack,'ATTACK','BENIGN')
L=pd.read_csv('/home/claude/ai2/run2/ai_segment_verdicts_run2.csv'); L=L[(L.cal=='lead-in')&(L.model=='M-TF_ctx')]
F['mtf']=F.run_id.map(L.groupby('run_id').pred.apply(lambda s:'ATTACK' if (s=='ATTACK').sum()>=3 else ('UNKNOWN' if (s=='UNKNOWN').sum()>=3 else 'BENIGN')))
F['mg']=F.gbt; F['unit']=F.run_id
F['grp']=np.where(F.truth_label=='ATTACK',F.cls,np.where(F.part=='pre','pre-event',F.cls))
for name,col in [('RULE-v5','r'),('OURS-MTF(3of5)','mtf'),('OURS-MGBT','mg')]:
    x=F.copy(); x['pred']=x[col]; rows+=summarize(x,name,'P2')
x=F.copy(); x['pred']=F.v4; rows+=summarize(x,'RULE-v4','P2')
for pol in ['OR','AGREE','RULE_VETO']:
    for mn in ['mtf','mg']:
        x=F.copy(); x['pred']=combine(x.r.values,x[mn].values,pol); rows+=summarize(x,f'HYB-{pol}(RULE,{ "MTF" if mn=="mtf" else "MGBT"})','P2')
pd.DataFrame(rows).to_csv('out/hybrids.csv',index=False)
d=pd.DataFrame(rows); d['cell']=d.attack.astype(str)+'/'+d.n.astype(str)+np.where(d.unknown>0,' U'+d.unknown.astype(str),'')
for p in ['P1','P2']: print(d[d.protocol==p].pivot_table(index=['truth','group'],columns='method',values='cell',aggfunc='first').to_string())
