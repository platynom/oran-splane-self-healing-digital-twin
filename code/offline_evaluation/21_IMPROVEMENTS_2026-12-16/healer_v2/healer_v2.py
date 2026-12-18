"""healer_v2 (development, 16 Dec 2026) - subclass of the frozen healer_hw.py; the frozen file is not modified.
Changes, each motivated by a measured gap in Runs 1-2:
 1 SHIELD   attach xdp_ptp_guard (content legality, L2) at start: drops undefined messageTypes, Announce with
            priority1 != 128, and Announce with currentUtcOffset != provisioned / leap flags outside a provisioned
            leap window - from ANY source, including provisioned MACs (the c2/c3 gap). No detection needed.
 2 ISOLATE  swap to the L1+L2 object (source allowlist + content), as before for unprovisioned sources.
 3 FAST     1-of-1 persistence when the violation is definitive: an UNPROVISIONED source originating
            master-role messages (Sync/Follow_Up/Delay_Resp/Announce). Everything else keeps 2-of-3.
 4 VERIFY   success = provisioned parent+GM AND portState SLAVE AND |offset| <= 1 ms, deadline 30 s;
            UNCALIBRATED after the deadline -> escalate (no rollback: blocking an unprovisioned source is harmless).
 5 RELEASE  after isolation, read the XDP drop counter (bpftool); if no frame was dropped for RELEASE_QUIET_S,
            swap back to SHIELD (L2 only) and log RELEASE. Without bpftool: no auto-release (logged).
"""
import os, sys, json, time, importlib.util, subprocess, collections
FROZEN_DIR = os.environ.get("HEALER_DIR", "/home/claude/kit/S3/healer")
_s = importlib.util.spec_from_file_location("healer_hw", os.path.join(FROZEN_DIR, "healer_hw.py"))
H = importlib.util.module_from_spec(_s); _s.loader.exec_module(H)
HERE = os.path.dirname(os.path.abspath(__file__))
RELEASE_QUIET_S = 30.0
VERIFY_DEADLINE_S = 30.0
VERIFY_MAX_OFFSET_NS = 1_000_000
DEFINED_MT = {0, 1, 2, 3, 8, 9, 10, 11, 12, 13}
PROV_UTC_OFFSET = 37

def l2_drop(rec, leap_window=False):
    """Field-level twin of xdp_ptp_guard.c layer L2 (used in replay; the C code is tested separately)."""
    try: mt = int(rec.get("message_type_raw"))
    except (TypeError, ValueError): return None
    if mt not in DEFINED_MT: return "mtype"
    if rec.get("message_type") == "Announce":
        try:
            if int(rec.get("gm_priority1")) != 128: return "prio1"
        except (TypeError, ValueError): pass
        if not leap_window:
            try: utc = int(float(rec.get("current_utc_offset")))
            except (TypeError, ValueError): utc = PROV_UTC_OFFSET
            if utc != PROV_UTC_OFFSET or str(rec.get("flag_leap61")) in ("1", "True") or str(rec.get("flag_leap59")) in ("1", "True"):
                return "timeprop"
    return None

class HealerV2(H.Healer):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.obj_shield = os.path.join(HERE, "xdp_ptp_guard_src0.o")
        self.obj_isolate = os.path.join(HERE, "xdp_ptp_guard_src1.o")
        self.shield_drops = collections.Counter()
        self.src_drops = 0; self.last_src_drop_t = None; self.isolated_at = None
        self.replay_now = None

    # ---- XDP object management ----
    def load_obj(self, obj, t, kind):
        r = self.sh(["ip", "-force", "link", "set", "dev", self.args.iface, "xdpgeneric", "object", obj, "section", "xdp"])
        ok = r["rc"] == 0
        self.log(kind, t_epoch=(t if self.mock else None), ok=ok, obj=os.path.basename(obj), result=r)
        return ok

    def start_shield(self, t):
        if self.args.mode == "act":
            self.shield_on = self.load_obj(self.obj_shield, t, "SHIELD_ON")
        else:
            self.shield_on = False

    def read_src_drops(self):
        if self.mock:
            return self.src_drops
        r = self.sh(["bpftool", "map", "dump", "name", "guard_cnt", "-j"])
        if r["rc"] != 0:
            return None
        try:
            d = json.loads(r["out"]); return sum(v["value"] for e in d if e["key"] == 0 for v in e.get("values", []))
        except Exception:
            return None

    # ---- decision: fast path for definitive violations ----
    def definitive(self, res):
        for m, why in (res or {}).get("violations", {}).items():
            if m not in self.inventory and any("unprovisioned source originating" in w for w in why):
                win = self.window(self.replay_now or time.time())
                if any(H.norm_mac(r.get("eth_src")) == m and r.get("message_type") in H.MASTER_ROLE_TYPES for r in win):
                    return True
        return False

    def decide(self, now, res):
        if res is not None and res["verdict"] == "ATTACK" and self.definitive(res):
            votes = [h for h in self.hist if h and h["verdict"] == "ATTACK"]
            if len(votes) < H.PERSIST_K:                         # would have waited: act now (1-of-1)
                self.hist.append(res)                              # counted twice only for the persistence test
                self.log("FAST_PATH", t_epoch=now, reason="unprovisioned source originating master-role messages")
        super().decide(now, res)
        self.maybe_release(now)
        self.report_shield(now)

    def read_shield_counts(self):
        if self.mock: return dict(self.shield_drops)
        r = self.sh(["bpftool", "map", "dump", "name", "guard_cnt", "-j"])
        if r["rc"] != 0: return None
        try:
            d = json.loads(r["out"]); names = {1: "mtype", 2: "prio1", 3: "timeprop"}
            return {names[e["key"]]: sum(v["value"] for v in e.get("values", [])) for e in d if e["key"] in names}
        except Exception: return None

    def report_shield(self, now):
        c = self.read_shield_counts()
        if c is None: return
        prev = getattr(self, "_shield_prev", {})
        new = {k: v - prev.get(k, 0) for k, v in c.items() if v > prev.get(k, 0)}
        self._shield_prev = dict(c)
        if new:
            self.log("SHIELD_BLOCKED", t_epoch=now, new_drops=new)
            self.escalate("content shield is blocking protocol-illegal PTP (" + ", ".join(sorted(new)) + "); attack in progress, possibly from a provisioned address", now)

    # ---- isolation via object swap + strict verify ----
    def xdp_attach(self, t):
        ok = self.load_obj(self.obj_isolate, t, "XDP_ATTACH"); self.xdp_attached = ok
        if ok: self.isolated_at = t; self.last_src_drop_t = t; self._last_cnt = self.read_src_drops()
        return ok

    def verify(self):
        ok_parent = {H.dotted(i) for i in self.master_ids}; ok_gm = {H.dotted(i) for i in self.gm_allow}
        if self.mock: return True, {"mock": True}
        deadline = time.monotonic() + VERIFY_DEADLINE_S; d = {}
        while time.monotonic() < deadline:
            d = self.pmc_state()
            r = self.sh(["pmc", "-u", "-b", "0", "-d", "24", "GET CURRENT_DATA_SET"])
            off = None
            for line in r["out"].splitlines():
                p = line.split()
                if len(p) >= 2 and p[0] == "offsetFromMaster":
                    try: off = abs(float(p[1]))
                    except ValueError: pass
            d["offsetFromMaster_abs_ns"] = off
            on_prov = d.get("parentPortIdentity", "").split("-")[0] in ok_parent and d.get("grandmasterIdentity", "") in ok_gm
            if on_prov and d.get("portState") == "SLAVE" and off is not None and off <= VERIFY_MAX_OFFSET_NS:
                return True, d
            time.sleep(H.VERIFY_POLL_S)
        if d.get("parentPortIdentity", "").split("-")[0] in ok_parent and d.get("grandmasterIdentity", "") in ok_gm:
            self.escalate(f"isolation kept, but client not locked within {VERIFY_DEADLINE_S}s: {d}", time.time())
            return True, dict(d, note="on provisioned GM, not locked; escalated, no rollback")
        return False, d

    # ---- auto-release ----
    def maybe_release(self, now):
        if not (self.xdp_attached and self.isolated): return
        c = self.read_src_drops()
        if c is None:
            if not getattr(self, "_warned", False):
                self._warned = True; self.log("RELEASE_UNAVAILABLE", t_epoch=now, reason="drop counter unreadable (bpftool missing?)")
            return
        if c != getattr(self, "_last_cnt", None):
            self._last_cnt = c; self.last_src_drop_t = now; return
        if now - self.last_src_drop_t >= RELEASE_QUIET_S:
            self.log("RELEASE", t_epoch=now, released=[H.colon_mac(m) for m in self.isolated], quiet_s=round(now - self.last_src_drop_t, 1))
            self.load_obj(self.obj_shield, now, "SHIELD_ON"); self.xdp_attached = False
            self.isolated = set(); self.actions = []          # allow re-isolation if the source returns

    # ---- replay with emulated XDP: shield and isolation drop frames before the healer sees them ----
    def run_replay(self, deep_csv):
        import csv as _csv
        rows = list(_csv.DictReader(open(deep_csv))); rows.sort(key=lambda r: int(r["capture_ts_ns"]))
        for r in rows: r["capture_ts_ns"] = int(r["capture_ts_ns"])
        self.log("START", mode=f"{self.args.mode}+replay(v2)", run=self.args.run, label=self.args.label, replay=deep_csv)
        t0 = rows[0]["capture_ts_ns"] / 1e9; tend = rows[-1]["capture_ts_ns"] / 1e9
        self.start_shield(t0)
        i = 0; now = t0 + H.EVAL_PERIOD_S
        while now <= tend:
            self.replay_now = now
            while i < len(rows) and rows[i]["capture_ts_ns"] < now * 1e9:
                r = rows[i]; i += 1
                if self.args.mode == "act":
                    why = l2_drop(r)
                    if why: self.shield_drops[why] += 1; continue
                    if self.xdp_attached and H.norm_mac(r.get("eth_src")) not in self.inventory:
                        self.src_drops += 1; continue
                with self.lock:
                    self.rows.append(r)
                    if r.get("message_type") == "Announce" and self.inventory.get(H.norm_mac(r.get("eth_src")), {}).get("role") == "master":
                        self.last_announce_master = r["capture_ts_ns"] / 1e9
            if now - t0 >= H.WARMUP_S:
                self.step(now)
            now += H.EVAL_PERIOD_S
        self.log("STOP", actions=self.actions, isolated=[H.colon_mac(m) for m in self.isolated], escalations=sorted(self.escalated),
                 shield_drops=dict(self.shield_drops), src_drops=self.src_drops)
