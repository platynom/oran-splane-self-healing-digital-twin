#!/usr/bin/env python3
"""
healer_hw.py -- S-plane recovery loop for the 4-PC hardware lab (runs on PC3, the slave, as root).

Port of the October 2026 software-testbed loop (03_RECOVERY_LOOP_S-PLANE/code/recovery_loop.py)
to a single-host hardware topology:

  DETECT    6 s sliding window of PTP frames seen on the slave's port, evaluated every 1 s by
            decision_rule_v5.decide (= frozen decision_rule_v4 + additive D4), hash-checked.
  LOCALISE  by Ethernet SOURCE ADDRESS against the run's provisioning file (there are no
            switch-port tags on hardware; the October loop localised by bridge port).
  DECIDE    October policy table, unchanged parameters: act only if >= 2 of the last 3
            evaluations are ATTACK; never isolate a source provisioned in the master role
            (safety guard -> ESCALATE); UNKNOWN -> ESCALATE; BENIGN -> TOLERATE.
  ACT       ISOLATE = attach the generic-XDP program xdp/xdp_ptp_allowlist_<run>.o with
            `ip link set dev <if> xdpgeneric object <obj> section xdp` (iproute2; no extra packages on
            Ubuntu 22.04). It drops PTP frames whose Ethernet source is not provisioned for the run, so
            every unprovisioned PTP source (including the localised one) is cut off; everything else passes.
            Generic XDP runs before packet taps in __netif_receive_skb_core (linux v5.15 net/core/dev.c),
            while ptp4l's raw socket is an ETH_P_ALL tap (linuxptp raw.c) - so nftables/tc on the slave would
            act too late. Whether it stops ptp4l on PC3 is tested by gate G1.
  VERIFY    pmc -u -b 0 -d 24: parent port identity and grandmasterIdentity provisioned/allowed and
            portState in {SLAVE, UNCALIBRATED} within 20 s; otherwise ROLLBACK (remove the MAC) +
            ESCALATE.
  SERVICE   no Announce from any provisioned master for > 2 s -> ESCALATE (no daemon is started;
            the standby GM in Run 1 is selected by the BMCA itself).

Never: touches any clock, stops/starts ptp4l, touches PC2, blocks a provisioned MAC.

Modes:  --mode act       closed loop
        --mode observe   identical detection/decision logging, no XDP program loaded, no action
        --replay CSV     offline: feed a frozen-extractor deep CSV through the same logic (actions mocked)
"""
from __future__ import annotations
import argparse, collections, csv, datetime, hashlib, importlib.util, json, os, re, signal
import socket, struct, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- parameters: identical to the October loop's pre-registered values ----
WINDOW_S = 6.0
EVAL_PERIOD_S = 1.0
PERSIST_K, PERSIST_N = 2, 3
WARMUP_S = 12.0
SERVICE_LOSS_S = 2.0
VERIFY_DEADLINE_S = 20.0
VERIFY_POLL_S = 0.5
MAX_ACTIONS = 4
MASTER_ROLE_TYPES = {"Sync", "Follow_Up", "Delay_Resp", "Announce"}
ETH_P_ALL = 0x0003
SOL_PACKET, PACKET_ADD_MEMBERSHIP, PACKET_MR_MULTICAST = 263, 1, 0
PTP_MCAST = [bytes.fromhex("011b19000000"), bytes.fromhex("0180c200000e")]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def norm_mac(m):
    return (m or "").replace(":", "").replace("-", "").lower()


def colon_mac(m):
    m = norm_mac(m)
    return ":".join(m[i:i + 2] for i in range(0, 12, 2))


def dotted(cid):
    """2c58b9fffe943fba -> 2c58b9.fffe.943fba (pmc style)."""
    c = (cid or "").replace(".", "").lower()
    return f"{c[0:6]}.{c[6:10]}.{c[10:16]}" if len(c) == 16 else c


def load_module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def check_freeze(kitdir):
    """Refuse to run if any file listed in freeze_healer.json differs from its frozen hash."""
    fz = json.load(open(os.path.join(kitdir, "freeze_healer.json")))
    bad = []
    for rel, want in fz["sha256"].items():
        p = os.path.join(kitdir, rel)
        got = sha(p) if os.path.exists(p) else "MISSING"
        if got != want:
            bad.append(f"{rel}: {got} != {want}")
    if bad:
        raise SystemExit("REFUSING TO RUN - frozen file mismatch:\n  " + "\n  ".join(bad))
    return fz


class Logger:
    def __init__(self, path):
        self.f = open(path, "a", buffering=1) if path else None
        self.lock = threading.Lock()

    def __call__(self, kind, t_epoch=None, **kw):
        te = time.time() if t_epoch is None else t_epoch
        rec = dict(t_wall=datetime.datetime.fromtimestamp(te, datetime.timezone.utc).isoformat(),
                   t_epoch=round(te, 3), t_mono=round(time.monotonic(), 3), kind=kind, **kw)
        line = json.dumps(rec, default=str)
        with self.lock:
            if self.f:
                self.f.write(line + "\n")
            else:
                print(line)


class Healer:
    def __init__(self, args, log, clock=None, actions_mock=False):
        self.args, self.log, self.mock = args, log, actions_mock
        self.clock = clock or time.time
        self.ext = load_module("ptp_deep_extract", os.path.join(HERE, "frozen", "ptp_deep_extract.py"))
        self.v5 = load_module("decision_rule_v5", os.path.join(HERE, "decision_rule_v5.py"))
        self.prov = json.load(open(os.path.join(HERE, f"provisioning_{args.run}.json")))
        self.ctx = json.load(open(os.path.join(HERE, self.prov["v4_context_file"])))
        self.inventory = {norm_mac(e["mac"]): dict(role=e["role"], identities=set(e["clock_identities"]),
                                                   name=e["name"]) for e in self.prov["sources"]}
        self.prov_macs = sorted(self.inventory)
        self.master_ids = {i for v in self.inventory.values() if v["role"] == "master" for i in v["identities"]}
        self.gm_allow = set(self.ctx["gm_allowlist"])
        self.rows = collections.deque()
        self.lock = threading.Lock()
        self.last_announce_master = 0.0
        self.hist = collections.deque(maxlen=PERSIST_N)
        self.isolated, self.rolled_back, self.escalated = set(), set(), set()
        self.actions = []
        self.xdp_attached = False
        self.xdp_obj = os.path.join(HERE, "xdp", f"xdp_ptp_allowlist_{args.run}.o")
        self.loss_open = False
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False).name

    # ---------- capture ----------
    def ingest(self, ts_ns, pkt):
        rec = self.ext.parse_frame(ts_ns, pkt)
        if rec is None:
            return
        rec["capture_ts_ns"] = ts_ns
        src = norm_mac(rec.get("eth_src"))
        with self.lock:
            self.rows.append(rec)
            if rec.get("message_type") == "Announce" and self.inventory.get(src, {}).get("role") == "master":
                self.last_announce_master = ts_ns / 1e9

    def capture_loop(self):
        s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETH_P_ALL))
        s.bind((self.args.iface, 0))
        idx = socket.if_nametoindex(self.args.iface)
        for mac in PTP_MCAST:
            try:
                s.setsockopt(SOL_PACKET, PACKET_ADD_MEMBERSHIP,
                             struct.pack("iHH8s", idx, PACKET_MR_MULTICAST, 6, mac + b"\x00\x00"))
            except OSError as e:
                self.log("WARN", msg=f"multicast membership {mac.hex()}: {e}")
        s.settimeout(0.5)
        while not self.stop:
            try:
                pkt, addr = s.recvfrom(65535)
            except socket.timeout:
                continue
            if self.args.skip_outgoing and addr[2] == 4:      # PACKET_OUTGOING; offline loopback test only
                continue
            self.ingest(time.time_ns(), pkt)

    # ---------- evaluation ----------
    def window(self, now):
        lo = (now - WINDOW_S) * 1e9
        with self.lock:
            while self.rows and self.rows[0]["capture_ts_ns"] < lo - 1e9:
                self.rows.popleft()
            return [r for r in self.rows if lo <= r["capture_ts_ns"] < now * 1e9]

    def localise(self, win):
        per = collections.defaultdict(lambda: dict(n=0, master_msgs=0, foreign_ids=collections.Counter(), malformed=0))
        for rec in win:
            m = norm_mac(rec.get("eth_src")); d = per[m]; d["n"] += 1
            if rec.get("message_type") in MASTER_ROLE_TYPES:
                d["master_msgs"] += 1
            sid = rec.get("source_clock_identity") or ""
            if (m in self.inventory and rec.get("message_type") != "Delay_Req"
                    and sid not in self.inventory[m]["identities"]):
                d["foreign_ids"][sid] += 1
            if str(rec.get("version_ptp", "2")) not in ("2", ""):
                d["malformed"] += 1
        out = {}
        for m, d in per.items():
            why = []
            inv = self.inventory.get(m)
            if inv is None:
                why.append(f"unprovisioned source originating PTP ({d['n']} frames)")
            else:
                if inv["role"] == "client" and d["master_msgs"] > 0:
                    why.append(f"client-role source originated {d['master_msgs']} master-role messages")
                if sum(d["foreign_ids"].values()) > 0:
                    why.append(f"identities not provisioned for this source: {dict(d['foreign_ids'].most_common(3))}")
                if d["malformed"] > 0:
                    why.append(f"{d['malformed']} malformed frames")
            if why:
                out[m] = why
        return out

    def evaluate(self, now):
        win = self.window(now)
        if not win:
            return None
        with open(self.tmp, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=self.ext.COLUMNS, extrasaction="ignore")
            w.writeheader(); w.writerows(win)
        v, hint, why, ev = self.v5.decide(self.tmp, self.ctx, self.prov_macs)
        return dict(verdict=v, hint=hint, reason=" | ".join(map(str, why))[:300], n_frames=len(win),
                    v4_verdict=ev.get("v4_verdict"), violations=self.localise(win))

    # ---------- actions ----------
    def sh(self, cmd, timeout=10):
        if self.mock:
            return dict(cmd=cmd, rc=0, out="(mock)")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            return dict(cmd=cmd, rc=r.returncode, out=(r.stdout + r.stderr)[-1500:])
        except Exception as e:
            return dict(cmd=cmd, rc=-1, out=str(e))

    def xdp_cmd(self, *tail):
        return ["ip", "link", "set", "dev", self.args.iface, "xdpgeneric", *tail]

    def xdp_status(self):
        return self.sh(["ip", "-d", "link", "show", "dev", self.args.iface])["out"]

    def xdp_attach(self, t):
        r = self.sh(self.xdp_cmd("object", self.xdp_obj, "section", "xdp"))
        self.xdp_attached = r["rc"] == 0
        self.log("XDP_ATTACH", t_epoch=(t if self.mock else None), ok=self.xdp_attached, result=r)
        return self.xdp_attached

    def xdp_detach(self, why):
        r = self.sh(self.xdp_cmd("off"))
        self.log("XDP_DETACH", why=why, result=r)
        self.xdp_attached = False

    def pmc_state(self):
        if self.mock:
            return {}
        r = self.sh(["pmc", "-u", "-b", "0", "-d", "24", "GET PARENT_DATA_SET", "GET PORT_DATA_SET"])
        d = {}
        for line in r["out"].splitlines():
            p = line.split()
            if len(p) >= 2 and p[0] in ("parentPortIdentity", "grandmasterIdentity", "portState"):
                d.setdefault(p[0], p[1])
        return d

    def verify(self):
        ok_parent = {dotted(i) for i in self.master_ids}
        ok_gm = {dotted(i) for i in self.gm_allow}
        deadline = time.monotonic() + VERIFY_DEADLINE_S
        d = {}
        while time.monotonic() < deadline:
            d = self.pmc_state()
            if (d.get("parentPortIdentity", "").split("-")[0] in ok_parent
                    and d.get("grandmasterIdentity", "") in ok_gm
                    and d.get("portState") in ("SLAVE", "UNCALIBRATED")):
                return True, d
            if self.mock:
                return True, {"mock": True}
            time.sleep(VERIFY_POLL_S)
        return False, d

    def escalate(self, why, t):
        key = why[:160]
        if key in self.escalated:
            return
        self.escalated.add(key)
        self.log("ESCALATE", t_epoch=t, reason=why)

    def isolate(self, mac, reason, t):
        rec = dict(action="ISOLATE_SOURCE_MAC", target=colon_mac(mac), reason=reason[:300])
        self.actions.append(rec)
        if self.args.mode != "act":
            self.log("WOULD_ISOLATE", t_epoch=t, **rec); return
        if self.xdp_attached:
            self.isolated.add(mac)
            self.log("ACT", t_epoch=t, result=dict(note="allowlist already enforced; source already cut off"), **rec); return
        ok = self.xdp_attach(t)
        self.log("ACT", t_epoch=t, enforced=ok, obj=os.path.basename(self.xdp_obj), **rec)
        if not ok:
            self.escalate(f"XDP attach failed; {colon_mac(mac)} not isolated", t); return
        self.isolated.add(mac)
        t_v0 = time.monotonic()
        ok, detail = self.verify()
        self.log("VERIFY", t_epoch=(t if self.mock else None), ok=ok, detail=detail, target=colon_mac(mac), seconds=round(time.monotonic() - t_v0, 2))
        if not ok:
            self.xdp_detach("verification failed")
            self.rolled_back |= self.isolated; self.isolated = set()
            self.log("ROLLBACK", target=colon_mac(mac))
            self.escalate(f"verification failed after isolating {colon_mac(mac)}", time.time())

    # ---------- decision ----------
    def decide(self, now, res):
        # channel 2: timing-service continuity (escalate only)
        if self.last_announce_master > 0 and now - self.last_announce_master > SERVICE_LOSS_S:
            if not self.loss_open:
                self.loss_open = True
                self.log("SERVICE_LOSS", t_epoch=now, seconds=round(now - self.last_announce_master, 2))
                self.escalate(f"no Announce from any provisioned master for > {SERVICE_LOSS_S}s", now)
        elif self.loss_open:
            self.loss_open = False
            self.log("SERVICE_RESTORED", t_epoch=now)
            self.escalated = {e for e in self.escalated if not e.startswith("no Announce")}
        if res is None or len(self.actions) >= MAX_ACTIONS:
            return
        votes = [h for h in self.hist if h and h["verdict"] == "ATTACK"]
        if res["verdict"] == "UNKNOWN":
            self.escalate(f"UNKNOWN: {res['reason'][:120]}", now)
        if len(votes) < PERSIST_K or res["verdict"] != "ATTACK":
            return
        viol = res["violations"]
        if viol and set(viol) <= (self.isolated | self.rolled_back):
            return
        targets = {m: w for m, w in viol.items() if m not in self.isolated and m not in self.rolled_back}
        guarded = {m: w for m, w in targets.items() if m in self.inventory}   # never isolate any provisioned source
        for m in guarded:
            del targets[m]
        if not targets:
            self.escalate(f"ATTACK ({res['hint']}) with no isolatable source"
                          + (f"; guard held provisioned {sorted(colon_mac(m) for m in guarded)}" if guarded else ""), now)
            return
        for m, why in targets.items():
            self.isolate(m, f"rule={res['hint']}; {why}", now)

    def step(self, now):
        res = self.evaluate(now)
        if res is None:
            self.log("EVAL", t_epoch=now, verdict="NO_EVIDENCE"); self.hist.append(None)
        else:
            self.log("EVAL", t_epoch=now, **{k: (v if k != "violations" else {colon_mac(a): b for a, b in v.items()})
                                           for k, v in res.items()})
            self.hist.append(res)
        self.decide(now, res)

    # ---------- run modes ----------
    def run_live(self):
        self.stop = False
        signal.signal(signal.SIGTERM, lambda *a: setattr(self, "stop", True))
        signal.signal(signal.SIGINT, lambda *a: setattr(self, "stop", True))
        self.log("START", mode=self.args.mode, run=self.args.run, label=self.args.label, iface=self.args.iface,
                 provisioned=[colon_mac(m) for m in self.prov_macs], gm_allowlist=sorted(self.gm_allow),
                 params=dict(WINDOW_S=WINDOW_S, EVAL_PERIOD_S=EVAL_PERIOD_S, PERSIST=f"{PERSIST_K}/{PERSIST_N}",
                             WARMUP_S=WARMUP_S, SERVICE_LOSS_S=SERVICE_LOSS_S, VERIFY_DEADLINE_S=VERIFY_DEADLINE_S,
                             MAX_ACTIONS=MAX_ACTIONS))
        if self.args.mode == "act":
            self.log("XDP_PRECLEAN", result=self.sh(self.xdp_cmd("off")))   # remove any stale generic-XDP program
        th = threading.Thread(target=self.capture_loop, daemon=True); th.start()
        t0 = time.time(); end = t0 + self.args.duration if self.args.duration else float("inf")
        nxt = t0 + EVAL_PERIOD_S; last_status = 0.0
        try:
            while not self.stop and time.time() < end:
                time.sleep(max(0.0, nxt - time.time())); nxt += EVAL_PERIOD_S
                now = time.time()
                if now - t0 < WARMUP_S:
                    continue
                self.step(now)
                if self.xdp_attached and now - last_status >= 5.0:
                    self.log("XDP_STATUS", status=self.xdp_status()); last_status = now
        finally:
            self.stop = True
            if self.xdp_attached:
                self.log("XDP_STATUS", status=self.xdp_status()); self.xdp_detach("trial end")
            self.log("STOP", actions=self.actions, isolated=[colon_mac(m) for m in self.isolated],
                     rolled_back=[colon_mac(m) for m in self.rolled_back], escalations=sorted(self.escalated))
            try: os.unlink(self.tmp)
            except OSError: pass

    def run_replay(self, deep_csv):
        rows = list(csv.DictReader(open(deep_csv)))
        rows.sort(key=lambda r: int(r["capture_ts_ns"]))
        for r in rows:
            r["capture_ts_ns"] = int(r["capture_ts_ns"])
        self.log("START", mode=f"{self.args.mode}+replay", run=self.args.run, label=self.args.label, replay=deep_csv)
        t0 = rows[0]["capture_ts_ns"] / 1e9; tend = rows[-1]["capture_ts_ns"] / 1e9
        i = 0; now = t0 + EVAL_PERIOD_S
        while now <= tend:
            while i < len(rows) and rows[i]["capture_ts_ns"] < now * 1e9:
                r = rows[i]
                with self.lock:
                    self.rows.append(r)
                    if r.get("message_type") == "Announce" and self.inventory.get(norm_mac(r.get("eth_src")), {}).get("role") == "master":
                        self.last_announce_master = r["capture_ts_ns"] / 1e9
                i += 1
            if now - t0 >= WARMUP_S:
                self.step(now)
            now += EVAL_PERIOD_S
        self.log("STOP", actions=self.actions, isolated=[colon_mac(m) for m in self.isolated], escalations=sorted(self.escalated))
        try: os.unlink(self.tmp)
        except OSError: pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["act", "observe"], required=True)
    ap.add_argument("--run", choices=["run1", "run2"], required=True)
    ap.add_argument("--iface", default="enp108s0")
    ap.add_argument("--label", default="manual")
    ap.add_argument("--logdir", default=".")
    ap.add_argument("--duration", type=float, default=0, help="seconds; 0 = until SIGTERM")
    ap.add_argument("--replay", help="offline: frozen-extractor deep CSV")
    ap.add_argument("--log", help="explicit JSONL path")
    ap.add_argument("--skip-outgoing", action="store_true", help="OFFLINE LOOPBACK TEST ONLY (lo shows each frame twice); never in the lab")
    a = ap.parse_args()
    check_freeze(HERE)
    if not a.replay and os.geteuid() != 0:
        raise SystemExit("run as root (sudo): needs a raw socket, ip link (XDP) and pmc")
    path = a.log or os.path.join(a.logdir, f"healer_{a.label}.jsonl")
    log = Logger(path)
    h = Healer(a, log, actions_mock=bool(a.replay))
    if a.replay:
        h.run_replay(a.replay)
    else:
        h.run_live()


if __name__ == "__main__":
    main()
