import os
from concurrent.futures import ProcessPoolExecutor
from transforms import transform
T=['a1_forged_sync_r1_ON','a2_fake_gm_r1_ON','a3_flood_r1_ON','c3_wholesecond_r1_ON']
V=['orig','spoofmac','spoofid','duty5','thin10','worst','legalcontent']
def job(a):
    v,t=a; d=f'full/{v}'; os.makedirs(d,exist_ok=True); out=f'{d}/{t}.pcap'
    if not os.path.exists(out): transform(f'/home/claude/improve/replay/slices/{t}.pcap',out,v if v!='orig' else 'none',None)
    return out
if __name__=='__main__':
    with ProcessPoolExecutor(2) as ex: print(len(list(ex.map(job,[(v,t) for v in V for t in T]))))
