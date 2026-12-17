import sys,csv,json,re,numpy as np,pandas as pd; sys.path.insert(0,'.'); import servo_model as SM
from concurrent.futures import ProcessPoolExecutor
T=json.load(open('/home/claude/improve/replay/trials.json'))
exec(open('/home/claude/bench/bench_victim.py').read().split('def run')[0].split('from common import *')[1])
P=parse('/tmp/r2/logs/pmc_glab-System-Product-Name.log')
M={r[2]:float(r[0]) for r in csv.reader(open('/tmp/r2/logs/events.csv'))}
def one(tr):
    rows=list(csv.DictReader(open(f'/home/claude/improve/replay/deep/{tr}.csv'))); rows.sort(key=lambda r:int(r['capture_ts_ns']))
    out={}
    for u in (False,True): out[u]=SM.summarize(SM.run(rows,T[tr]['inj'],utc_timescale=u))
    a=M[tr+'_inj_start']; inj=P[(P.t>=a)&(P.t<a+130)]
    meas=dict(peak_off_ns=float(np.nanmax(inj.off.abs())),frac_uncal=float((inj.state!='SLAVE').mean()),gms=sorted(inj.gm.dropna().unique()))
    return tr,out,meas
if __name__=='__main__':
    R=[]
    with ProcessPoolExecutor(1) as ex:
        for tr,out,meas in ex.map(one,sorted(T)):
            for u,s in out.items():
                lr=np.log10(max(s['peak_off_ns'],1)/max(meas['peak_off_ns'],1))
                g1=(abs(lr)<=1) if meas['peak_off_ns']>1e6 else (s['peak_off_ns']<1e6)          # protocol metric
                g2=((s['peak_off_ns']>1e6)==(meas['peak_off_ns']>1e6)) and abs(s['frac_uncal']-meas['frac_uncal'])<=0.3   # deviation metric
                R.append(dict(trial=tr,utc_timescale=u,meas_peak=meas['peak_off_ns'],model_peak=s['peak_off_ns'],model_true_peak=s['peak_true_ns'],meas_uncal=meas['frac_uncal'],model_uncal=s['frac_uncal'],
                              meas_gms=meas['gms'],model_parents=s['parents'],log10_ratio=lr,gate_protocol=g1,gate_category_uncal=g2,base_resid_ns=s['base_resid_ns']))
            print(tr,flush=True)
    D=pd.DataFrame(R); D.to_csv('wp6_calibration.csv',index=False)
    print(D.groupby('utc_timescale')[['gate_protocol','gate_category_uncal']].mean())
    pd.set_option('display.width',250); print(D[D.utc_timescale==False][['trial','meas_peak','model_peak','meas_uncal','model_uncal','gate_protocol','gate_category_uncal']].to_string())
