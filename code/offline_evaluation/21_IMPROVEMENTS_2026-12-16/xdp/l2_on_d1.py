# L2 content-legality predicate applied to every recorded software frame (D1, 168 runs), field-level equivalent of the C code.
import pandas as pd, glob, os, collections
CAP='/home/claude/bench/data/software_detection_168runs/corrected_final/cap'
DEF={0,1,2,3,8,9,10,11,12,13}
R=collections.defaultdict(collections.Counter)
for d in sorted(glob.glob(CAP+'/*')):
    scen=os.path.basename(d).split('__')[0]
    x=pd.read_csv(glob.glob(d+'/*.dn.deep.csv')[0],usecols=['message_type','message_type_raw','gm_priority1','current_utc_offset','flag_leap61','flag_leap59'],low_memory=False)
    mt=pd.to_numeric(x.message_type_raw,errors='coerce')
    ann=x.message_type=='Announce'
    p1=pd.to_numeric(x.gm_priority1,errors='coerce'); utc=pd.to_numeric(x.current_utc_offset,errors='coerce')
    l61=x.flag_leap61.astype(str).isin(['1','True','true']); l59=x.flag_leap59.astype(str).isin(['1','True','true'])
    drop=(~mt.isin(DEF))|(ann&((p1!=128)|(utc!=37)|l61|l59))
    R[scen]['frames']+=len(x); R[scen]['dropped']+=int(drop.sum()); R[scen]['runs_with_drop']+=int(drop.any())
    for why,m in [('mtype',~mt.isin(DEF)),('prio1',ann&(p1!=128)),('utc',ann&(utc!=37)),('leap',ann&(l61|l59))]: R[scen][why]+=int(m.sum())
D=pd.DataFrame(R).T; print(D.to_string())
