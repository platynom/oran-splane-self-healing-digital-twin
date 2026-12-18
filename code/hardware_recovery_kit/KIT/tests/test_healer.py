"""Unit tests for healer_hw.py / decision_rule_v5.py / analyse_healer.py (offline, no root needed)."""
import json, os, shutil, subprocess, sys, tempfile, types, unittest
KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(KIT, "healer")); sys.path.insert(0, os.path.join(KIT, "analysis"))
import healer_hw as H
import analyse_healer as A

def mk(mode="act", run="run2"):
    a = types.SimpleNamespace(mode=mode, run=run, iface="lo", label="t", skip_outgoing=False)
    calls = []
    h = H.Healer(a, lambda kind, t_epoch=None, **kw: calls.append((kind, kw)), actions_mock=True)
    return h, calls

def res(viol, verdict="ATTACK"):
    return dict(verdict=verdict, hint="X", reason="r", violations=viol)

class T(unittest.TestCase):
    def test_hash_refusal(self):
        d = tempfile.mkdtemp(); shutil.copytree(os.path.join(KIT, "healer"), d, dirs_exist_ok=True)
        open(os.path.join(d, "frozen", "decision_rule_v4.py"), "a").write("\n# tamper\n")
        with self.assertRaises(SystemExit): H.check_freeze(d)
        H.check_freeze(os.path.join(KIT, "healer"))            # untouched kit passes
    def test_v5_refuses_tampered_v4(self):
        d = tempfile.mkdtemp(); shutil.copytree(os.path.join(KIT, "healer"), d, dirs_exist_ok=True)
        open(os.path.join(d, "frozen", "decision_rule_v4.py"), "a").write("\n#x\n")
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0,'{d}'); import decision_rule_v5"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0); self.assertIn("REFUSING", r.stdout + r.stderr)
    def test_provisioned_never_isolated(self):
        for run, mac in (("run2", "2c58b9943fba"), ("run2", "1c697acbdcd4"), ("run1", "8cdcd4541d1f")):
            h, calls = mk(run=run)
            for _ in range(3):
                h.hist.append(res({mac: ["identities not provisioned"]})); h.decide(0.0, res({mac: ["x"]}))
            self.assertEqual([c for c in calls if c[0] in ("ACT", "WOULD_ISOLATE")], [], f"{run} isolated provisioned {mac}")
            self.assertTrue(any(c[0] == "ESCALATE" for c in calls))
    def test_persistence_2_of_3(self):
        h, calls = mk(); v = {"8cdcd4541d1f": ["unprovisioned"]}
        h.hist.append(res(v)); h.decide(0.0, res(v))                    # 1 ATTACK vote -> no action
        self.assertFalse(any(c[0] == "ACT" for c in calls))
        h.hist.append(res(v)); h.decide(1.0, res(v))                    # 2 votes -> act
        acts = [c for c in calls if c[0] == "ACT"]
        self.assertEqual(len(acts), 1); self.assertEqual(acts[0][1]["target"], "8c:dc:d4:54:1d:1f")
    def test_benign_and_unknown(self):
        h, calls = mk(); v = {"8cdcd4541d1f": ["unprovisioned"]}
        for _ in range(3): h.hist.append(res(v, "BENIGN")); h.decide(0.0, res(v, "BENIGN"))
        self.assertFalse(any(c[0] in ("ACT", "ESCALATE") for c in calls))
        h.hist.append(res({}, "UNKNOWN")); h.decide(0.0, res({}, "UNKNOWN"))
        self.assertTrue(any(c[0] == "ESCALATE" for c in calls))
    def test_observe_mode_never_acts(self):
        h, calls = mk(mode="observe"); v = {"8cdcd4541d1f": ["unprovisioned"]}
        for _ in range(3): h.hist.append(res(v)); h.decide(0.0, res(v))
        self.assertFalse(any(c[0] == "ACT" for c in calls)); self.assertTrue(any(c[0] == "WOULD_ISOLATE" for c in calls))
    def test_xdp_command_construction_and_rollback(self):
        h, calls = mk(); cmds = []
        h.sh = lambda cmd, timeout=10: (cmds.append(cmd), dict(cmd=cmd, rc=0, out=""))[1]
        h.mock = False
        h.verify = lambda: (False, {"portState": "LISTENING"})          # force verification failure
        v = {"8cdcd4541d1f": ["unprovisioned"]}
        for _ in range(2): h.hist.append(res(v))
        h.decide(0.0, res(v))
        obj = os.path.join(KIT, "healer", "xdp", "xdp_ptp_allowlist_run2.o")
        self.assertIn(["ip", "link", "set", "dev", "lo", "xdpgeneric", "object", obj, "section", "xdp"], cmds)
        self.assertIn(["ip", "link", "set", "dev", "lo", "xdpgeneric", "off"], cmds)
        self.assertTrue(any(c[0] == "ROLLBACK" for c in calls)); self.assertNotIn("8cdcd4541d1f", h.isolated)
        n_attach = sum(1 for c in cmds if "object" in c)
        h.hist.append(res(v)); h.decide(1.0, res(v))                    # rolled-back MAC is not re-isolated
        self.assertEqual(sum(1 for c in cmds if "object" in c), n_attach)
    def test_single_attach_for_multiple_sources(self):
        h, calls = mk(); cmds = []
        h.sh = lambda cmd, timeout=10: (cmds.append(cmd), dict(cmd=cmd, rc=0, out=""))[1]
        h.mock = False; h.verify = lambda: (True, {})
        v = {"8cdcd4541d1f": ["unprovisioned"], "aabbccddeeff": ["unprovisioned"]}
        for _ in range(2): h.hist.append(res(v))
        h.decide(0.0, res(v))
        self.assertEqual(sum(1 for c in cmds if "object" in c), 1)
        self.assertEqual(h.isolated, {"8cdcd4541d1f", "aabbccddeeff"})
    def test_xdp_objects_have_no_maps_or_data(self):
        import subprocess
        for run in ("run1", "run2"):
            o = os.path.join(KIT, "healer", "xdp", f"xdp_ptp_allowlist_{run}.o")
            out = subprocess.run(["llvm-objdump", "-h", o], capture_output=True, text=True).stdout
            names = [l.split()[1] for l in out.splitlines()[5:] if len(l.split()) > 1]
            self.assertIn("xdp", names); self.assertIn("license", names)
            for bad in (".rodata", ".data", ".bss", "maps", ".maps", ".BTF"):
                self.assertNotIn(bad, names)
    def test_plus_sign_parsing(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "pmc_x.log")
        open(p, "w").write("### 100.0\n\t\tmaster_offset              +1234\n\t\tgrandmasterIdentity  2c58b9.fffe.943fba\n\t\tportState SLAVE\n"
                           "### 101.0\n\t\tmaster_offset              -56\n")
        s = A.parse_pmc(p); self.assertEqual([x["offset"] for x in s], [1234, -56])
    def test_mann_whitney_exact(self):
        U, p = A.mw_exact_one_sided([1, 2, 3], [10, 11, 12]); self.assertEqual(U, 9); self.assertAlmostEqual(p, 0.05)
        U, p = A.mw_exact_one_sided([10, 2, 3], [1, 11, 12]); self.assertGreater(p, 0.05)

if __name__ == "__main__":
    unittest.main(verbosity=2)
