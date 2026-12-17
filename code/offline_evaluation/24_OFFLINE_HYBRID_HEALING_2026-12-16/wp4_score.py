import json,glob,os,numpy as np,pandas as pd,sys,csv; sys.path.insert(0,'.'); import feat,ml,servo_model as SM
T=json.load(open('/home/claude/improve/replay/trials.json'))
MS=ml.load_set('orig'); MEM=ml.owl_mem()
rows=[]
for f in sorted(glob.glob('wp4/*/*.csv')):
    v=f.split('/')[-2]; tr=os.path.basename(f)[:-4]; inj=T[tr]['inj']
    allrows=list(csv.DictReader(open(f))); allrows.sort(key=lambda r:int(r['capture_ts_ns']))
    # restrict to injection window segments for detection
    W,S,R=feat.windows_and_rule(None,rows=[r for r in allrows],seg_rule=True)
    # only segments overlapping inj..inj+120
    W['tc']=W.t_end-inj
    tf,gb=ml.window_preds(W,S,MS); sv=ml.seg_verdicts(W,tf,gb); ow=ml.owl_seg(W,sv['mtf'].to_dict(),MEM)
    segt=W.groupby('seg').t_end.max()-inj
    inj_segs=[s for s in R.seg if 0<=segt.get(s,-1)<130]
    # servo (UNVALIDATED regime note) + measured: no measurement for these transforms -> servo only, flagged
    res=SM.run(allrows,inj,utc_timescale=False); sm=SM.summarize(res)
    for s in inj_segs:
        r=R[R.seg==s].iloc[0]
        rows.append(dict(variant=v,trial=tr,seg=int(s),rule=r.v5,mtf=sv['mtf'][s],owl=ow[s][0],
            port_binding='PASS(no spoofed MAC)',servo_peak_ns_UNVALIDATED=round(sm['peak_off_ns'])))
    print(v,tr,'segs',len(inj_segs),flush=True)
D=pd.DataFrame(rows); D.to_csv('wp4_insider.csv',index=False)
pd.set_option('display.width',200)
print(D.groupby('variant').apply(lambda g:pd.Series(dict(n=len(g),rule_ATT=(g.rule=='ATTACK').mean(),mtf_ATT=(g.mtf=='ATTACK').mean(),owl_ATT=(g.owl=='ATTACK').mean(),servo_peak=g.servo_peak_ns_UNVALIDATED.max())),include_groups=False).round(2).to_string())
