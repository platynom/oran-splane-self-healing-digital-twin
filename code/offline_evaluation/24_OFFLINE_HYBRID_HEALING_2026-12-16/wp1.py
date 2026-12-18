"""WP1 leave-one-attack-out. For class X: rule masks X's provenance clauses; M-TF/M-GBT retrained without X's
scenario; OWL memory without X labels. HYBRID = rule_blind OR mtf_blind ATTACK OR owl_blind ATTACK.
Compares against CONTROL (full retrain, nothing removed) to separate 'blinding' from 'retrain procedure'."""
import os,glob,json,pickle,numpy as np,pandas as pd,sys; sys.path.insert(0,'.'); import ml
# class -> (removed scenario, clause-mask set, variant tag list, owl label)
CFG={
 'a1_forged_sync':('A2_sync_spoof',{'C10_unknown_src'},'a1_forged_sync','a1_forged_sync'),
 'a2_fake_gm':('A1_rogue_master',{'C4_selfann','C9_offallow','C5_illegal_cc','C6_prio1'},'a2_fake_gm','a2_fake_gm'),
 'a3_flood':('A5_dos_flood',{'D4_flood'},'a3_flood','a3_flood'),
 'c3_wholesecond':('C3_wholesecond',{'D3_wholesecond'},'c3_wholesecond','c3_wholesecond'),
 'c2_malformed':('C2_malformed',{'D2_malformed'},None,'c2_malformed'),
}
VARIANTS=['orig','thin50','thin25','thin10','thin5','thin2','thin1','duty3','duty5','duty10','spoofmac','spoofid','legalcontent','worst']
def rule_v(fired,base,mask): return 'ATTACK' if (set(fired)-set(mask)) else base
def caches_for(cls,variant=None):
    if variant is None: return sorted(glob.glob(f'cache/R2__{cls}_r*__inj.pkl'))
    return sorted(glob.glob(f'cache/VAR_{variant}__{cls}_r*__inj.pkl'))
def benign_caches(): return sorted(glob.glob('cache/R2__b2_cpu_stress_*__full.pkl'))+sorted(glob.glob('cache/R2__null_switch_*__full.pkl'))
def seg_from_cache(f,MS,mem,mask):
    d=pickle.load(open(f,'rb')); W,S,R=d['W'],d['S'],d['R']
    if len(R)==0: return pd.DataFrame()
    tf,gb=ml.window_preds(W,S,MS); sv=ml.seg_verdicts(W,tf,gb)
    ow=ml.owl_seg(W,sv['mtf'].to_dict(),mem)
    out=[]
    for _,r in R.iterrows():
        sg=r.seg
        out.append(dict(file=os.path.basename(f),seg=sg,
            rule_blind=rule_v(r.fired,r.base,mask),rule_full=r.v5,
            mtf=sv['mtf'][sg],mgbt=sv['mgbt'][sg],owl=ow[sg][0]))
    return pd.DataFrame(out)
def main():
    rows=[]
    for cls,(scen,mask,vtag,owlab) in CFG.items():
        for tag,MS_name in [('blind',scen),('control','CONTROL')]:
            MS=ml.load_set(MS_name)
            mem=ml.owl_mem(drop_labels=(owlab,) if tag=='blind' else ())
            umask=mask if tag=='blind' else set()
            targets=[('orig',caches_for(cls))]
            if vtag:
                for v in VARIANTS: targets.append((v,caches_for(cls,v)))
            for vname,files in targets:
                for f in files:
                    df=seg_from_cache(f,MS,mem,umask)
                    for _,r in df.iterrows():
                        rows.append(dict(cls=cls,arm=tag,variant=vname,**r.to_dict()))
            # benign under the same blinded models
            for f in benign_caches():
                df=seg_from_cache(f,MS,mem,umask)
                for _,r in df.iterrows(): rows.append(dict(cls=cls,arm=tag,variant='BENIGN',**r.to_dict()))
            print(cls,tag,'done',flush=True); pd.DataFrame(rows).to_csv('wp1_segments.csv',index=False)
    print('WP1 complete')
if __name__=='__main__': main()
