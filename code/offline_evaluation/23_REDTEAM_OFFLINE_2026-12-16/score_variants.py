import sys, os, json, csv, bisect, tempfile, importlib.util, ast, glob, ctypes, numpy as np, pandas as pd, joblib, torch, __main__, dpkt
sys.path.insert(0,'/home/claude/ai2/run2'); sys.path.insert(0,'/home/claude/ai2/gate/RUN12/work')
from ptp_features_v2 import extract_window_features_v2, CausalRunTracker, CORE_FEATURES_V2, CONTEXT_FEATURES_V2
import ai_helpers as scoring; import step4b_train_eval as training
__main__.IDVocabEncoder=scoring.IDVocabEncoder; torch.set_num_threads(2)
FEAT=CORE_FEATURES_V2+CONTEXT_FEATURES_V2; MD='/home/claude/ai2/gate/RUN12/models/'
ctxw=json.load(open('/home/claude/ai2/run2/context_b.json')); ctxw['emulated_gm_identities']=[]
ctx4=json.load(open('/home/claude/ai2/run2/context_b.json'))
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
v4=load('decision_rule_v4','/home/claude/ai2/run2/decision_rule_v4.py'); ext=load('ptp_deep_extract','/home/claude/ai2/run2/ptp_deep_extract.py')
src=open('/home/claude/ai2/gate/MTF_eval/evaluate_mtf.py').read(); node=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='rebuild_tf')
g={'torch':torch,'np':np}; exec(compile(ast.Module(body=[node],type_ignores=[]),'x','exec'),g); rebuild_tf=g['rebuild_tf']
PROV={'2c58b9943fba','1c697acbdcd4'}
def d4(rows):
    dr=[r for r in rows if r['message_type']=='Delay_Req']; un=[r for r in dr if r['eth_src'].replace(':','').lower() not in PROV]
    return len(dr)>0 and len(un)/len(dr)>0.01 and len(un)>=10
def windows_of(deep):
    rows=list(csv.DictReader(open(deep))); rows.sort(key=lambda r:int(r['capture_ts_ns'])); ts=[int(r['capture_ts_ns']) for r in rows]
    t0,te=ts[0],ts[-1]; tr=CausalRunTracker(ctxw['gm_allowlist']); W=[]; S=[]
    for w in range(int((te-t0)/6e9)):
        a=t0+int(w*6e9); b=t0+int((w+1)*6e9); sub=rows[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
        f,seq,idm=extract_window_features_v2(sub,a,b,te,ctxw,tracker=tr); f['win_idx']=w; f['seg']=w//7; W.append(f); S.append(seq)
    W=pd.DataFrame(W); n=W.groupby('seg').win_idx.transform('count'); keep=(n>=5).values
    R=[]
    for sg in sorted(W[keep].seg.unique()):
        a=t0+int(sg*42e9); b=a+int(42e9); sub=rows[bisect.bisect_left(ts,a):bisect.bisect_left(ts,b)]
        tmp=tempfile.NamedTemporaryFile('w',suffix='.csv',delete=False,newline=''); wr=csv.DictWriter(tmp,fieldnames=ext.COLUMNS,extrasaction='ignore'); wr.writeheader(); wr.writerows(sub); tmp.close()
        v,h,why,_=v4.decide_v2(tmp.name,ctx4); os.unlink(tmp.name)
        nd=sum(d4(rows[bisect.bisect_left(ts,a+int(k*6e9)):bisect.bisect_left(ts,a+int((k+1)*6e9))]) for k in range(7))
        R.append(dict(seg=sg,v4=v,v5='ATTACK' if (v=='ATTACK' or nd>=2) else v,hint=h))
    return W[keep].reset_index(drop=True),np.stack(S)[keep],pd.DataFrame(R)
# ---- commissioning (unchanged Run-2 lead-in) ----
LW=pd.read_parquet('/home/claude/ai2/run2/windows_v2.parquet'); LS=np.load('/home/claude/ai2/run2/seq_v2.npz')['seq']
lm=(LW.cls=='leadin').values; Xl=LW.loc[lm,CORE_FEATURES_V2+CONTEXT_FEATURES_V2].to_numpy(np.float64); Cl=LW.loc[lm,CONTEXT_FEATURES_V2].to_numpy(np.float32); gl=LW.loc[lm,'run_id'].to_numpy()
TF=[];
for s in range(5):
    m=rebuild_tf(MD+f'M-TF_ctx_rot0_seed{s}.pt',s,True,training); pl=m.predict_proba(LS[lm],Cl)
    TF.append((m,scoring.make_comm_calibrator(joblib.load(MD+f'M-TF_ctx_rot0_seed{s}_cal.joblib'),Xl,pl,gl)))
G=joblib.load(MD+'M-GBT_ctx_rot0_seed0.joblib'); Xg=LW.loc[lm,G['cols']].to_numpy(float)
Gc=scoring.make_comm_calibrator(joblib.load(MD+'M-GBT_ctx_rot0_seed0_cal.joblib'),Xg,G['model'].predict_proba(Xg)[:,1],gl)
def segv(p): p=np.asarray(p); return 'ATTACK' if (p=='ATTACK').sum()>=2 else ('UNKNOWN' if (p=='UNKNOWN').any() else 'BENIGN')
def ml_verdicts(W,S):
    X=W[CORE_FEATURES_V2+CONTEXT_FEATURES_V2].to_numpy(np.float64); C=W[CONTEXT_FEATURES_V2].to_numpy(np.float32); out={}
    tfseg=[]
    for m,c in TF:
        pr=scoring.apply_conformal(X,m.predict_proba(S,C),c)['pred_a05']; tfseg.append(pd.Series(pr).groupby(W.seg.values).agg(segv))
    T=pd.concat(tfseg,axis=1)
    out['M-TF']=T.apply(lambda r:'ATTACK' if (r=='ATTACK').sum()>=3 else ('UNKNOWN' if (r=='UNKNOWN').sum()>=3 else 'BENIGN'),axis=1)
    Xg=W[G['cols']].to_numpy(float); pr=scoring.apply_conformal(Xg,G['model'].predict_proba(Xg)[:,1],Gc)['pred_a05']
    out['M-GBT']=pd.Series(pr).groupby(W.seg.values).agg(segv); return out
# ---- OWL memory as learned on 8 Dec (analyst labels, asym) ----
OM=json.load(open('owl_memory_s2.json')); MZ=np.array(OM['Z']); ML=OM['L']; TAU=OM['tau']; MED=np.array(OM['med']); IQR=np.array(OM['iqr'])
def owl(W,mtf):
    E=W.groupby('seg')[FEAT].mean(); Z=np.clip(np.nan_to_num((E.values-MED)/IQR),-1e3,1e3); out={}
    for i,sg in enumerate(E.index):
        d=np.sqrt(((MZ-Z[i])**2).sum(1)); j=int(d.argmin()); a=mtf[sg]
        out[sg]=(('BENIGN' if ML[j]=='BENIGN' else 'ATTACK'),'mem:'+ML[j]) if (d[j]<=TAU and not (ML[j]=='BENIGN' and a=='ATTACK')) else (a,'A')
    return out
# ---- shield (L2, userspace build of the same C) ----
class XDP(ctypes.Structure): _fields_=[('data',ctypes.c_void_p),('data_end',ctypes.c_void_p)]
L2=ctypes.CDLL('/home/claude/improve/xdp/guard_l2.so'); L2.xdp_ptp_guard.argtypes=[ctypes.POINTER(XDP)]
def l2_drops(pcap):
    n=0
    for ts,buf in dpkt.pcap.Reader(open(pcap,'rb')):
        if len(buf)<14 or buf[12:14]!=b'\x88\xf7': continue
        b=ctypes.create_string_buffer(bytes(buf),len(buf)); x=XDP(ctypes.addressof(b),ctypes.addressof(b)+len(buf)); n+=L2.xdp_ptp_guard(ctypes.byref(x))==1
    return n
def nframes(pcap): return sum(1 for _ in dpkt.pcap.Reader(open(pcap,'rb')))
if __name__=='__main__':
    from transforms import is_att
    var=sys.argv[1:] or sorted(os.listdir('var'))
    legit={}
    for p in sorted(glob.glob('var/orig/*.pcap')):
        legit[os.path.basename(p)]=sum(1 for ts,b in dpkt.pcap.Reader(open(p,'rb')) if not is_att(b))
    rows=[]
    for v in var:
        for p in sorted(glob.glob(f'var/{v}/*.pcap')):
            sl=os.path.basename(p)[:-5]; cls=sl.rsplit('_r',1)[0]
            W,S,R=windows_of(p[:-5]+'.csv'); ml=ml_verdicts(W,S); ow=owl(W,ml['M-TF'])
            natt=nframes(p)-legit[os.path.basename(p)]; nd=l2_drops(p)
            for _,r in R.iterrows():
                rows.append(dict(variant=v,slice=sl,cls=cls,seg=r.seg,v4=r.v4,v5=r.v5,mtf=ml['M-TF'][r.seg],mgbt=ml['M-GBT'][r.seg],owl=ow[r.seg][0],owl_src=ow[r.seg][1],att_frames=natt,shield_dropped=nd))
            print(v,sl,flush=True)
    pd.DataFrame(rows).to_csv(f'scores_{"_".join(var) if len(var)<4 else "all"}.csv',index=False)
