#!/usr/bin/env python3
import json
import os
import docx

OUT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin\08_HARDWARE_LAB_2026-11-16"
doc_path = os.path.join(OUT, "raw", "ORAN", "Session2_Runbook.docx")
doc = docx.Document(doc_path)

tables_extracted = []
for idx, t in enumerate(doc.tables):
    rows = [[c.text.strip().replace("\n", " ") for c in r.cells] for r in t.rows]
    tables_extracted.append(rows)
    print(f"Table {idx}: {len(rows)} rows")
    for row in rows:
        print("  ", " | ".join(row))

coverage = {
    "evidence_label": "MEASURED-HW (Session 1 baseline only); NOT MEASURED (Session 2 planned blocks)",
    "runbook_file": "raw/ORAN/Session2_Runbook.docx",
    "runbook_date": "2026-11-20",
    "session2_planned_blocks_count": 10,
    "session2_benign_blocks": ["B1 network load", "B2 CPU stress", "B3 GM stop/failover", "B4 cable pull"],
    "session2_attack_blocks": [
        "A1 forged sync",
        "A2 fake grandmaster",
        "A3 flood",
        "A4 replay",
        "A5 selective drop",
        "A6 inline delay",
    ],
    "session2_clean_stretches": ["Clean lead-in (15 min)", "Clean trailing stretch (20 min)"],
    "software_classes_total": 14,
    "software_classes_justified_today": 1,
    "session2_close_matches": 4,
    "session2_partial_matches": 5,
    "rows": [
        {
            "sw_class": "baseline",
            "lab_block": "Session 1 (4.19 h)",
            "match": "exact",
            "hw_evidence_today": "MEASURED-HW",
        },
        {
            "sw_class": "A1 rogue grandmaster",
            "lab_block": 'lab "A2 fake GM" (priority1=1, clockClass 6, priority2=1, full mode, offset 5.0 s, 120 s)',
            "match": "close (different BMCA lever: priority1 is fixed at 128 in G.8275.1)",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "A2 forged Sync",
            "lab_block": 'lab "A1 forged Sync" (spoofs real GM identity, with Follow_Up, attacker interface MAC, offset 0.05 s, 16/s, 120 s)',
            "match": "partial (software A2 used an unknown identity, Sync only)",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "A3 replay",
            "lab_block": 'lab "A4 replay" (tcpreplay of 60-120 s baseline slice, --mbps=10 --loop=3)',
            "match": "close",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "A5 flood",
            "lab_block": 'lab "A3 flood" (Delay_Req 2000 pps for 120 s toward GM from random identities)',
            "match": "partial (software A5 = domain-0 Announce-type frames on the RU side)",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "A8 rogue boundary clock",
            "lab_block": "none",
            "match": "not possible (no boundary clock in lab)",
            "hw_evidence_today": "NOT POSSIBLE",
        },
        {
            "sw_class": "C1 interception/removal",
            "lab_block": 'lab "A5 selective drop" (every Follow_Up via ebtables NFQUEUE, inline bridge, 120 s)',
            "match": "partial (lab is truly selective; software was an interface blackhole)",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "C2 malformed",
            "lab_block": "none planned",
            "match": "not covered",
            "hw_evidence_today": "none",
        },
        {
            "sw_class": "C3 whole-second abuse",
            "lab_block": "none planned",
            "match": "not covered",
            "hw_evidence_today": "none",
        },
        {
            "sw_class": "B2 planned GM failover",
            "lab_block": 'lab "B3 GM stop and failover" (if marked as planned via maintenance_window_open=true)',
            "match": "close",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "B_unplanned_failover",
            "lab_block": "same physical event, different operator context (maintenance_window_open=false)",
            "match": "needs a second failover block",
            "hw_evidence_today": "none",
        },
        {
            "sw_class": "B3 congestion",
            "lab_block": 'lab "B1 network load" (iperf3 -c <GM-ip> -t 120 between GM and slave)',
            "match": "partial",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "B7 topology change",
            "lab_block": 'lab "B4 cable pull 15 s" (unplug enp108s0 ~15 s and replug)',
            "match": "partial (only slave unplugged = total outage)",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "B_bc_replacement",
            "lab_block": "none",
            "match": "not possible (no boundary clock in lab)",
            "hw_evidence_today": "NOT POSSIBLE",
        },
        {
            "sw_class": "(new) A4 delay asymmetry",
            "lab_block": 'lab "A6 inline delay" (netem 500 ms +/- 50 ms one way toward slave, ~2 min)',
            "match": "new class, impossible on software testbed",
            "hw_evidence_today": "none yet",
        },
        {
            "sw_class": "(new) CPU stress",
            "lab_block": 'lab "B2 CPU stress" (stress-ng --cpu 0 --timeout 120 s on GM)',
            "match": "new benign class",
            "hw_evidence_today": "none yet",
        },
    ],
    "summary_sentence": (
        "Today the hardware data justifies 1 of the 14 software classes (baseline). "
        "Session 2 as planned would add about 4 close and about 5 partial matches; "
        "adding C2, C3 and a second failover block would raise this to about 11-12 of 14; "
        "A8 and B_bc_replacement need a boundary-clock machine."
    ),
}

with open(os.path.join(OUT, "results", "class_coverage.json"), "w", encoding="utf-8") as f:
    json.dump(coverage, f, indent=2)
print("Saved results/class_coverage.json")
