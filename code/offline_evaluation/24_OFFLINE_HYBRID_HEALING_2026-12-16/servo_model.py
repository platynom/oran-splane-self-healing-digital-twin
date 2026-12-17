"""MODELLED client clock: linuxptp 4.0 PI servo (pi.c, software-timestamping scales), parent-identity acceptance,
simplified G.8275.x BMCA with foreign-master qualification, UTC correction (clock.c clock_utc_correct) optional.
Input: frames seen at PC1 (mirror). The PC1-vs-GM clock relation + path delay is a linear baseline fitted on the
genuine GM Sync/Follow_Up pairs of the first 250 s (pre-injection)."""
import csv, json, math, numpy as np
SYNC_I=0.0625; KP=min(0.1*SYNC_I**-0.3,0.7/SYNC_I); KI=min(0.001*SYNC_I**0.4,0.3/SYNC_I)
STEP=1e8; FIRST_STEP=2e4; MAXF=9e8; ANN_I=0.125; FM_THR=2; FM_WIN=4*ANN_I; ANN_TO=3*ANN_I
GMID='2c58b9fffe943fba'
class PI:
    def __init__(s): s.reset(); s.drift=0.0; s.first=True
    def reset(s): s.count=0; s.off=[0,0]; s.loc=[0,0]
    def sample(s,o,t):
        st='UNLOCKED'; ppb=getattr(s,'last',0.0)
        if s.count==0: s.off[0]=o; s.loc[0]=t; s.count=1
        elif s.count==1:
            s.off[1]=o; s.loc[1]=t
            if s.loc[0]>=s.loc[1]: s.count=0
            else:
                ld=(s.loc[1]-s.loc[0]); ld+=ld*0.001
                if ld>=min(0.016/KI,1000.0):
                    s.drift+= (1e9-s.drift)*(s.off[1]-s.off[0])/((s.loc[1]-s.loc[0])*1e9)
                    s.drift=max(-MAXF,min(MAXF,s.drift))
                    st='JUMP' if ((s.first and abs(o)>FIRST_STEP) or abs(o)>STEP) else 'LOCKED'
                    s.first=False; ppb=s.drift; s.count=2
        else:
            if abs(o)>STEP: s.count=0; st='UNLOCKED'
            else:
                ki=KI*o; ppb=KP*o+s.drift+ki
                if ppb<-MAXF: ppb=-MAXF
                elif ppb>MAXF: ppb=MAXF
                else: s.drift+=ki
                st='LOCKED'
        s.last=ppb; return ppb,st
def better(a,b):   # G.8275.x dataset comparison (priority1 not used), lower is better
    ka=(a['cc'],a['acc'],a['var'],a['p2'],a['id']); kb=(b['cc'],b['acc'],b['var'],b['p2'],b['id']); return ka<kb
def fnum(x,d=None):
    try: return float(x)
    except: return d
def run(rows,t_inj,utc_timescale=False,pmc_dt=1.11,drop=None):
    """rows: dicts sorted by capture time (deep CSV). drop(row)->True removes a frame before the client (healer filter)."""
    # baseline from genuine GM pairs in the first 250 s
    t0=int(rows[0]['capture_ts_ns'])/1e9; ps={}; X=[]; Y=[]
    for r in rows:
        c=int(r['capture_ts_ns'])/1e9
        if c>t0+250: break
        if r['eth_src'].lower()!='2c58b9943fba': continue
        if r['message_type']=='Sync': ps[r['sequence_id']]=c
        elif r['message_type']=='Follow_Up' and r['sequence_id'] in ps:
            X.append(ps[r['sequence_id']]-t0); Y.append(ps[r['sequence_id']]*1e9-float(r['origin_ts_ns'])-fnum(r['correction_ns'],0))
    X=np.array(X); Y=np.array(Y); A=np.polyfit(X,Y,1); resid=Y-np.polyval(A,X)
    B=lambda c: np.polyval(A,c-t0)
    pi=PI(); x=0.0; lastt=None; ppb=0.0; state='SLAVE'; parent=None; fm={}; ds={}; tds={'ts':0,'utc':37,'valid':0,'trace':0}
    lastsync={}; out=[]; nextpmc=t0; last_o=0.0
    for r in rows:
        c=int(r['capture_ts_ns'])/1e9
        if lastt is not None: x+= -ppb*(c-lastt)          # ns/s * s
        lastt=c
        if drop is not None and drop(r): continue
        mt=r['message_type']; sid=r['source_clock_identity']
        while c>=nextpmc:
            out.append((nextpmc-t_inj,last_o,x,state,parent)); nextpmc+=pmc_dt
        if mt=='Announce':
            fm.setdefault(sid,[]).append(c); fm[sid]=[u for u in fm[sid] if c-u<=FM_WIN]
            ds[sid]=dict(cc=fnum(r['gm_clock_class'],255),acc=fnum(r['gm_clock_accuracy'],255),var=fnum(r['gm_offset_scaled_log_variance'],65535),p2=fnum(r['gm_priority2'],255),id=r['gm_clock_identity'] or sid,last=c,
                         ts=int(r['flag_ptpTimescale'] in ('1','True')),utc=fnum(r['current_utc_offset'],37),valid=int(r['flag_currentUtcOffsetValid'] in ('1','True')),trace=int(r['flag_timeTraceable'] in ('1','True')))
            if parent is not None and parent in ds and c-ds[parent]['last']>ANN_TO: parent=None
            qual=[k for k,v in fm.items() if len(v)>=FM_THR and c-ds[k]['last']<=ANN_TO]
            best=None
            for k in qual:
                if best is None or better(ds[k],ds[best]): best=k
            if best is not None and best!=parent:
                parent=best; pi.reset(); state='UNCALIBRATED'
            if sid==parent: tds={k:ds[sid][k] for k in ('ts','utc','valid','trace')}
        elif mt=='Sync' and sid==parent:
            lastsync={'seq':r['sequence_id'],'c':c}
        elif mt=='Follow_Up' and sid==parent and lastsync.get('seq')==r['sequence_id']:
            cs=lastsync['c']; t1=float(r['origin_ts_ns'])+fnum(r['correction_ns'],0)
            corr=0.0
            if utc_timescale and tds['ts']:
                u=tds['utc'] if ((tds['valid'] and tds['trace']) or tds['utc']>37) else 37
                corr=u*1e9
            o=x+(cs*1e9-(t1-corr)-B(cs))
            ppb,st=pi.sample(o,cs)
            if st=='JUMP': x-=o; o_rep=o; state='UNCALIBRATED'
            else: o_rep=o; state='SLAVE' if st=='LOCKED' else 'UNCALIBRATED'
            last_o=o_rep
    return np.array([(a,b,c_) for a,b,c_,_,_ in out]), [s for *_,s,_ in out], [p for *_,p in out], float(np.std(resid))
def summarize(res,win=(0,130)):
    arr,st,par=res[0],res[1],res[2]; m=(arr[:,0]>=win[0])&(arr[:,0]<win[1])
    stm=[s for s,k in zip(st,m) if k]
    return dict(peak_off_ns=float(np.max(np.abs(arr[m,1]))) if m.any() else None,peak_true_ns=float(np.max(np.abs(arr[m,2]))) if m.any() else None,
                frac_uncal=sum(s!='SLAVE' for s in stm)/max(1,len(stm)),parents=sorted(set(p for p,k in zip(par,m) if k and p)),base_resid_ns=res[3])
