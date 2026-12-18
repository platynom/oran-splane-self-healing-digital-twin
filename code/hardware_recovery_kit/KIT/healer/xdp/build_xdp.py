"""Compiles xdp_ptp_allowlist_<run>.o from provisioning_<run>.json (clang -O2 -target bpf).
Also builds a userspace copy of the same C for the logic test (tests/test_xdp_logic.py)."""
import json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(H)
for run in ("run1", "run2"):
    prov = json.load(open(os.path.join(P, f"provisioning_{run}.json")))
    macs = [s["mac"] for s in prov["sources"]]
    rows = ",\n".join("  {" + ", ".join("0x" + b for b in m.split(":")) + "}" for m in macs)
    hdr = os.path.join(H, f"allowlist_{run}.h")
    open(hdr, "w").write(f"/* generated from provisioning_{run}.json - do not edit */\n#define N_ALLOWED {len(macs)}\n"
                         f"static const __u8 ALLOWED[N_ALLOWED][6] = {{\n{rows}\n}};\n")
    inc = os.path.join(H, "allowlist.h")
    open(inc, "w").write(open(hdr).read())
    subprocess.run(["clang", "-O2", "-target", "bpf", "-I/usr/include/x86_64-linux-gnu", "-c",
                    os.path.join(H, "xdp_ptp_allowlist.c"), "-o", os.path.join(H, f"xdp_ptp_allowlist_{run}.o")], check=True)
    subprocess.run(["gcc", "-O2", "-DUSERSPACE_TEST", "-shared", "-fPIC", "-o", os.path.join("/tmp", f"xdp_logic_{run}.so"),
                    os.path.join(H, "xdp_ptp_allowlist.c")], check=True)
    os.unlink(inc)
    print(run, macs)
