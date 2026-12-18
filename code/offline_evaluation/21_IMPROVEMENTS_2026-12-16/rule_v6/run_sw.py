import importlib.util, json, glob, os, collections
s=importlib.util.spec_from_file_location('v6','sw/decision_rule_v3.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
CAP='/home/claude/bench/data/software_detection_168runs/corrected_final/cap'
out=[]; C=collections.defaultdict(collections.Counter); changed=[]
for d in sorted(glob.glob(CAP+'/*')):
    ctx=json.load(open(d+'/context.json')); deep=glob.glob(d+'/*.dn.deep.csv')[0]
    v,h,why,ev=m.decide_v2(deep,ctx); old=json.load(open(d+'/decision_v3.json'))['verdict']
    C[ctx['scenario']][v]+=1; out.append(dict(run=os.path.basename(d),scenario=ctx['scenario'],v3=old,v6=v,hint=h))
    if v!=old: changed.append((os.path.basename(d),old,v,why[0][:90]))
json.dump(out,open('v6_d1_runs.json','w'),indent=1)
for k in sorted(C): print(f'{k:22s}',dict(C[k]))
print('changed vs v3:',len(changed)); [print(c) for c in changed[:15]]
