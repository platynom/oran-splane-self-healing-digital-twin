import os, sys, importlib.util
sys.path.insert(0,'/home/claude/redteam'); from transforms import transform
T=['a1_forged_sync_r1_OFF','a1_forged_sync_r2_OFF','a1_forged_sync_r3_OFF','a2_fake_gm_r1_OFF','a2_fake_gm_r2_OFF','a2_fake_gm_r3_OFF','a3_flood_r2_OFF','c3_wholesecond_r2_OFF']
V=['orig','spoofmac','spoofid','worst']
s=importlib.util.spec_from_file_location('ptp_deep_extract','/home/claude/redteam/ptp_deep_extract.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
for v in V:
    for t in T:
        d=f'/home/claude/redteam/full/{v}'; os.makedirs(d,exist_ok=True); p=f'{d}/{t}.pcap'
        if v=='orig': continue          # originals are improve/replay/deep
        if not os.path.exists(p): transform(f'/home/claude/improve/replay/slices/{t}.pcap',p,v,None)
        if not os.path.exists(p[:-5]+'.csv'): m.extract(p,p[:-5]+'.csv')
        print(p,flush=True)
