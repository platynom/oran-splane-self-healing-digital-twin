import pandas as pd, numpy as np, os
def L(f): return pd.read_csv('out/'+f) if os.path.exists('out/'+f) else pd.DataFrame()
P=pd.concat([L('p1_window_methods.csv'),L('p1_tstf.csv'),L('hybrids.csv'),L('p23_window_methods.csv'),L('p23_tstf.csv')],ignore_index=True)
P=P[P.group!='leadin']
# P2 victim from pmc (attack classes from OFF arm, benign from all arms), and P4 (R1) victim
V=L('victim_segments.csv')
if len(V):
    def vrows(x,proto):
        out=[]
        for g,y in x.groupby('grp'):
            out.append(dict(protocol=proto,method='VICTIM(pmc symptoms)',group=g,truth=y.truth_label.iloc[0],n=len(y),attack=(y.pred=='ATTACK').sum(),unknown=0))
        return out
    r2=V[V.run=='R2']; r2=pd.concat([r2[(r2.truth_label=='ATTACK')&(r2.arm=='OFF')],r2[r2.truth_label=='BENIGN']])
    P=pd.concat([P,pd.DataFrame(vrows(r2,'P2')+vrows(V[V.run=='R1'],'P4'))],ignore_index=True)
# P4 rule: healer logs on R1 - 0 ATTACK verdicts in 11,223 evaluations; failovers UNKNOWN (escalated)
P4r=[dict(protocol='P4',method='RULE-v5',group=g,truth='BENIGN',n=n,attack=0,unknown=u) for g,n,u in [('b3_gm_failover',6,6),('b3b_unplanned_failover',6,6),('b4_cable_pull',6,6)]]
P=pd.concat([P,pd.DataFrame(P4r)],ignore_index=True)
# P3 for methods never trained on any hardware attack class = their P2 cells (inherently open-set on hardware)
cp=P[(P.protocol=='P2')&P.method.isin(['RULE-v5','OURS-MTF(3of5)','HYB-AGREE(RULE,MTF)','VICTIM(pmc symptoms)'])].copy(); cp['protocol']='P3'; P=pd.concat([P,cp],ignore_index=True)
P['truth']=P.truth.replace({'UNKNOWN':'BENIGN'})
P['act']=P.attack/P.n; P['esc']=P.unknown/P.n; P['quiet']=1-P.act-P.esc
def score(x):
    a=x[x.truth=='ATTACK']; b=x[x.truth=='BENIGN']
    r=dict(attack_classes=len(a),benign_classes=len(b),
       worst_act=a.act.min() if len(a) else np.nan, worst_silent_miss=a.quiet.max() if len(a) else np.nan,
       worst_harm=b.act.max() if len(b) else np.nan, mean_benign_escalation=b.esc.mean() if len(b) else np.nan,
       mean_attack_act=a.act.mean() if len(a) else np.nan)
    r['automation_score']=np.nanmin([r['worst_act'],1-r['worst_harm']]) if len(a) and len(b) else np.nan
    r['safety_score']=1-np.nanmax([r['worst_silent_miss'],r['worst_harm']])
    return pd.Series(r)
P.to_csv('out/all_cells.csv',index=False)
S=P.groupby(['protocol','method']).apply(score).reset_index().sort_values(['protocol','automation_score','safety_score'],ascending=[True,False,False])
S.to_csv('out/ranking.csv',index=False)
pd.set_option('display.width',250); print(S.round(3).to_string(index=False))
