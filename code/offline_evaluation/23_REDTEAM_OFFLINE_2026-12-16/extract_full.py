import importlib.util, glob, os
def work(p):
    s=importlib.util.spec_from_file_location('ptp_deep_extract','ptp_deep_extract.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
    out=p[:-5]+'.csv'
    if not os.path.exists(out): m.extract(p,out)
for p in sorted(glob.glob('full/*/*.pcap')): work(p); print(p,flush=True)
