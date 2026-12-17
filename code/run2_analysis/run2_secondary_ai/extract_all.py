import importlib.util, glob, os
from concurrent.futures import ProcessPoolExecutor
def work(p):
    s=importlib.util.spec_from_file_location('ptp_deep_extract','ptp_deep_extract.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
    out=f'deep/{os.path.basename(p)[:-5]}.csv'
    if not os.path.exists(out): m.extract(p,out)
    return out
if __name__=='__main__':
    with ProcessPoolExecutor(2) as ex: R=list(ex.map(work,sorted(glob.glob('slices/*.pcap'))))
    print(len(R))
