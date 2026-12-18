import hashlib, json, os, sys
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "healer"))
files = ['healer_hw.py','decision_rule_v5.py','frozen/decision_rule.py','frozen/decision_rule_v4.py','frozen/ptp_deep_extract.py',
         'provisioning_run1.json','provisioning_run2.json','context_run1_backupgm_v3.json','context_run2_attack_v3.json',
         'xdp/xdp_ptp_allowlist.c','xdp/build_xdp.py','xdp/allowlist_run1.h','xdp/allowlist_run2.h','xdp/xdp_ptp_allowlist_run1.o','xdp/xdp_ptp_allowlist_run2.o']
json.dump({"note": "healer_hw.py refuses to run if any of these differ",
           "sha256": {f: hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in files}}, open('freeze_healer.json', 'w'), indent=1)
print(open('freeze_healer.json').read())
