"""Builds FREEZE.json (all kit files), per-PC per-run zips and MANIFEST_<run>_<pc>.csv."""
import hashlib, json, os, zipfile, csv, datetime
K = os.path.dirname(os.path.abspath(__file__)); os.chdir(K)
PURPOSE = {
 "README.md": "plain-language overview", "RUN1_SHEET.md": "Run 1 command sheet", "RUN2_SHEET.md": "Run 2 command sheet",
 "pc4_standby.cfg": "PC4 standby GM config (Run 1)", "pc4_pmclog.sh": "PC4 local pmc logger (Run 1)",
 "ORDER_FROZEN.csv": "frozen trial order", "prereg/PREREG_HEALER.md": "pre-registration", "prereg/PREREG_HEALER_ADDENDUM_v3.md": "AI addendum v3 (verbatim)",
}
def purpose(p):
    if p in PURPOSE: return PURPOSE[p]
    if p.startswith("perpc_"): return "runner for this PC and run"
    if p.startswith("healer/frozen/"): return "frozen file (hash-checked)"
    if p.startswith("healer/"): return "healer (hash-checked by freeze_healer.json)"
    if p.startswith("gates/"): return "gate check"
    if p.startswith("analysis/"): return "pre-registered analysis"
    return "kit file"
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
common_pc3 = [os.path.join(r, f) for d in ("healer", "gates", "analysis", "prereg") for r, _, fs in os.walk(d) for f in fs if "__pycache__" not in r]
docs = ["README.md"]
SETS = {
 ("run1", "PC1"): ["perpc_run1/PC1_capture_NUC_run1.sh", "RUN1_SHEET.md"],
 ("run1", "PC2"): ["perpc_run1/PC2_grandmaster_HPZ1_run1.sh", "RUN1_SHEET.md"],
 ("run1", "PC3"): ["perpc_run1/PC3_slave_5Gbox_run1.sh", "RUN1_SHEET.md", "ORDER_FROZEN.csv"] + common_pc3,
 ("run1", "PC4"): ["perpc_run1/PC4_standbyGM_run1.sh", "pc4_standby.cfg", "pc4_pmclog.sh", "RUN1_SHEET.md"],
 ("run2", "PC1"): ["perpc_run2/PC1_capture_NUC_run2.sh", "RUN2_SHEET.md"],
 ("run2", "PC2"): ["perpc_run2/PC2_grandmaster_HPZ1_run2.sh", "RUN2_SHEET.md"],
 ("run2", "PC3"): ["perpc_run2/PC3_slave_5Gbox_run2.sh", "RUN2_SHEET.md", "ORDER_FROZEN.csv"] + common_pc3,
 ("run2", "PC4"): ["perpc_run2/PC4_attacker_run2.sh", "RUN2_SHEET.md"],
}
os.makedirs("zips", exist_ok=True)
for (run, pc), files in SETS.items():
    files = docs + sorted(set(files))
    zp = f"zips/{pc}_{run}_kit.zip"; rows = []
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            arc = os.path.basename(f) if f.startswith("perpc_") else f   # runner goes to ~/oran_lab top level
            z.write(f, os.path.join("oran_lab", arc))
            rows.append(dict(file=os.path.join("~/oran_lab", arc), purpose=purpose(f), size_bytes=os.path.getsize(f), sha256=sha(f)))
    with open(f"zips/MANIFEST_{run}_{pc}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
allf = sorted(os.path.join(r, f) for r, _, fs in os.walk(".") for f in fs
              if "__pycache__" not in r and not r.startswith("./zips") and f not in ("FREEZE.json",))
json.dump({"created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "note": "every kit file; zips/ and their manifests listed separately in VERIFICATION.md",
           "lab_sh_expected": {"PC2_PC3_PC4": "c024364b3c66b6e46867a9ebeea43ac47e090d18ca7514d4056e04cc81ed2c39", "PC1_capture_copy": "c4c6d1e9b196e1c91293679fc5b53ec9a05fbee06b68a5cf638bc51df70c0f88", "must_not_be_lab_v2": "46041abdf656bb982e8d4bc0516aeeefe1c8c64c43e1016aac8ee708ef869803"},
           "sha256": {f[2:]: sha(f) for f in allf}}, open("FREEZE.json", "w"), indent=1)
for z in sorted(os.listdir("zips")): print(z, os.path.getsize(os.path.join("zips", z)))
