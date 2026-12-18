"""TIMESAFE-style per-packet transformer (re-implementation from the paper text: 6 per-packet features, S=32 windows,
2-layer encoder, 2 heads, FC-256, dropout 0.2, sigmoid). Deviation: MAC codes are learned embeddings-free integer codes scaled to [0,1];
stride 8 at inference (decision per 6 s window = share of packet-windows >= 0.5 is >= 50 %)."""
import numpy as np, pandas as pd, torch, torch.nn as nn, json, os, glob, sys, time
from common import *
torch.set_num_threads(2); torch.manual_seed(0); np.random.seed(0)
MT={'Sync':0,'Delay_Req':1,'Pdelay_Req':2,'Pdelay_Resp':3,'Follow_Up':8,'Delay_Resp':9,'Pdelay_Resp_Follow_Up':10,'Announce':11,'Signaling':12,'Management':13}
ATT='8cdcd4541d1f'
def load_deep(path):
    d=pd.read_csv(path,usecols=['capture_ts_ns','eth_src','eth_dst','message_type','message_type_raw','message_length','sequence_id','current_utc_offset','flag_leap61'],low_memory=False)
    d=d.sort_values('capture_ts_ns').reset_index(drop=True)
    d['src']=d.eth_src.astype(str).str.replace(':','').str.lower(); d['dst']=d.eth_dst.astype(str).str.replace(':','').str.lower(); return d
class Vocab:
    def __init__(s): s.m={}
    def fit(s,vals):
        for v in vals:
            if v not in s.m: s.m[v]=len(s.m)+1
        return s
    def enc(s,vals): n=max(len(s.m),1); return np.array([s.m.get(v,0) for v in vals],float)/n
def feats(d,vs,vd):
    ia=np.diff(d.capture_ts_ns.to_numpy(np.int64),prepend=d.capture_ts_ns.iloc[0])/1e3
    mt=pd.to_numeric(d.message_type_raw,errors='coerce').fillna(-1).to_numpy(float)
    return np.stack([vs.enc(d.src),vd.enc(d.dst),pd.to_numeric(d.message_length,errors='coerce').fillna(0).to_numpy(float)/100.,
                     pd.to_numeric(d.sequence_id,errors='coerce').fillna(0).to_numpy(float)/65535.,mt/15.,np.log1p(np.clip(ia,0,None))/10.],1).astype(np.float32)
def windows(F,lab,win_of_pkt,stride):
    n=len(F); S=32
    if n<S: return np.zeros((0,S,6),np.float32),np.zeros(0),np.zeros(0,int)
    st=np.arange(0,n-S+1,stride); idx=st[:,None]+np.arange(S)[None,:]
    return F[idx], lab[idx].max(1), win_of_pkt[st+S-1]
class TF(nn.Module):
    def __init__(s):
        super().__init__(); l=nn.TransformerEncoderLayer(d_model=6,nhead=2,dim_feedforward=64,dropout=0.2,batch_first=True)
        s.enc=nn.TransformerEncoder(l,num_layers=2); s.head=nn.Sequential(nn.Flatten(),nn.Linear(32*6,256),nn.ReLU(),nn.Dropout(0.2),nn.Linear(256,1))
    def forward(s,x): return s.head(s.enc(x)).squeeze(-1)
def train(X,y,epochs=3,maxn=60000):
    if len(X)>maxn:
        pos=np.where(y==1)[0]; neg=np.where(y==0)[0]; k=maxn//2
        sel=np.concatenate([np.random.choice(pos,min(k,len(pos)),replace=False),np.random.choice(neg,min(maxn-min(k,len(pos)),len(neg)),replace=False)]); X,y=X[sel],y[sel]
    m=TF(); opt=torch.optim.Adam(m.parameters(),1e-3); pw=torch.tensor((y==0).sum()/max((y==1).sum(),1),dtype=torch.float32)
    lf=nn.BCEWithLogitsLoss(pos_weight=pw); Xt=torch.tensor(X); yt=torch.tensor(y,dtype=torch.float32)
    m.train()
    for e in range(epochs):
        p=torch.randperm(len(Xt))
        for i in range(0,len(p),512):
            b=p[i:i+512]; opt.zero_grad(); l=lf(m(Xt[b]),yt[b]); l.backward(); opt.step()
    m.eval(); return m
@torch.no_grad()
def predict(m,X):
    out=[]
    for i in range(0,len(X),8192): out.append(torch.sigmoid(m(torch.tensor(X[i:i+8192]))).numpy())
    return np.concatenate(out) if out else np.zeros(0)
