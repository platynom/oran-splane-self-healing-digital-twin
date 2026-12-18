# Retrain M-TF_ctx / M-GBT_ctx on the rot0 split with one analogue scenario removed (and a no-removal CONTROL).
import sys, time, json, numpy as np, pandas as pd, torch, joblib
sys.path.insert(0,'/home/claude/ai2/gate/RUN12/work'); sys.path.insert(0,'/home/claude/ai2/run2')
import step4b_train_eval as T, splits_v2 as SP
torch.set_num_threads(1)
D='/home/claude/bench/data/ai_layer_v2/12_AI_LAYER_V2_2026-11-22/data/'
d1=pd.read_parquet(D+'windows_d1.parquet'); s1=np.load(D+'seq_d1.npz')['seq']
f=[x for x in SP.get_sheld_folds_v2(d1) if x['fold_name']=='rot0'][0]
held=sys.argv[1]; models=sys.argv[2].split(','); seeds=[int(x) for x in sys.argv[3].split(',')]
keep=(d1.scenario!=held).to_numpy() if held!='CONTROL' else np.ones(len(d1),bool)
tr=f['train_mask'].to_numpy()&keep; ca=f['cal_mask'].to_numpy()&keep
print(held,'train',tr.sum(),'cal',ca.sum(),flush=True)
for m in models:
    for s in seeds:
        t0=time.time(); sp=f'/home/claude/hyb/models/{m}_{held}_seed{s}'
        T.train_predict_fold(m,s,d1.loc[tr],s1[tr],d1.loc[ca],s1[ca],{},save_prefix=sp)
        print(m,held,s,round(time.time()-t0,1),'s',flush=True)
