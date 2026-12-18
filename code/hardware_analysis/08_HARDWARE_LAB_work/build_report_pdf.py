#!/usr/bin/env python3
"""
build_report_pdf.py - Build Hardware Lab Evidence: PTP Baseline, 16 Nov 2026 PDF
directly from OUT/results/* data and OUT/report/fig*.png plots.
"""
import csv
import html
import json
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin\08_HARDWARE_LAB_2026-11-16"
RESULTS = os.path.join(OUT, "results")
REPORT = os.path.join(OUT, "report")
PDF_PATH = os.path.join(REPORT, "HARDWARE_LAB_EVIDENCE_2026-11-16.pdf")

TEAL = colors.HexColor("#0f5c6e")
DARK = colors.HexColor("#1f2d3d")
LIGHT_BG = colors.HexColor("#eef5f7")
ALT_ROW = colors.HexColor("#f7fafb")
BORDER = colors.HexColor("#cfd8dc")
WARN_BG = colors.HexColor("#fff8e6")
WARN_BD = colors.HexColor("#d68910")


def add_header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#5d6d7e"))
    canvas.drawString(0.65 * inch, 0.42 * inch, "O-RAN S-Plane | Hardware Lab Evidence: PTP Baseline, 16 Nov 2026")
    canvas.drawRightString(letter[0] - 0.65 * inch, 0.42 * inch, f"Page {doc.page}")
    canvas.setStrokeColor(TEAL)
    canvas.setLineWidth(0.75)
    canvas.line(0.65 * inch, letter[1] - 0.50 * inch, letter[0] - 0.65 * inch, letter[1] - 0.50 * inch)
    canvas.restoreState()


def make_table(data, col_widths, header_bg=TEAL):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 7.8),
        ("LEADING", (0, 0), (-1, -1), 10.2),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), ALT_ROW))
    t.setStyle(TableStyle(style))
    return t


def main():
    bs = json.load(open(os.path.join(RESULTS, "baseline_summary.json"), encoding="utf-8"))
    ver_rows = list(csv.DictReader(open(os.path.join(RESULTS, "baseline_verification.csv"), encoding="utf-8")))
    rule_sum = json.load(open(os.path.join(RESULTS, "rule_on_hw_baseline_summary.json"), encoding="utf-8"))
    nf = json.load(open(os.path.join(RESULTS, "noise_floor.json"), encoding="utf-8"))
    hw_sw = json.load(open(os.path.join(RESULTS, "hw_vs_sw_comparison.json"), encoding="utf-8"))
    dips = list(csv.DictReader(open(os.path.join(RESULTS, "path_delay_dips.csv"), encoding="utf-8")))
    dip_corr = json.load(open(os.path.join(RESULTS, "dip_host_correlation.json"), encoding="utf-8"))
    tri = json.load(open(os.path.join(RESULTS, "triangulation_610ppm.json"), encoding="utf-8"))
    faults = json.load(open(os.path.join(RESULTS, "benign_hw_faults.json"), encoding="utf-8"))
    cov = json.load(open(os.path.join(RESULTS, "class_coverage.json"), encoding="utf-8"))
    refs = json.load(open(os.path.join(RESULTS, "report_reference_constants.json"), encoding="utf-8"))

    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("TitleCustom", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=DARK, spaceAfter=6, alignment=0)
    sub_st = ParagraphStyle("SubCustom", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=colors.HexColor("#4a5568"), spaceAfter=10, leading=13)
    h1_st = ParagraphStyle("H1Custom", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=12.5, textColor=TEAL, spaceBefore=10, spaceAfter=5)
    h2_st = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, textColor=DARK, spaceBefore=7, spaceAfter=4)
    body_st = ParagraphStyle("BodyCustom", parent=styles["Normal"], fontName="Helvetica", fontSize=9, leading=12.5, textColor=DARK, spaceAfter=5)
    cell_st = ParagraphStyle("CellCustom", parent=styles["Normal"], fontName="Helvetica", fontSize=7.6, leading=9.8, textColor=DARK)
    cell_b = ParagraphStyle("CellBold", parent=cell_st, fontName="Helvetica-Bold")
    callout_st = ParagraphStyle("Callout", parent=body_st, backColor=WARN_BG, borderColor=WARN_BD, borderWidth=0.8, borderPadding=6, spaceBefore=5, spaceAfter=7)
    info_st = ParagraphStyle("InfoBox", parent=body_st, backColor=LIGHT_BG, borderColor=TEAL, borderWidth=0.8, borderPadding=6, spaceBefore=5, spaceAfter=7)

    doc = SimpleDocTemplate(
        PDF_PATH,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="Hardware Lab Evidence: PTP Baseline, 16 Nov 2026",
    )

    story = []
    # Title block
    story.append(Paragraph("Hardware Lab Evidence: PTP Baseline, 16 Nov 2026", title_st))
    story.append(
        Paragraph(
            f"<b>Source Archive:</b> ORAN.zip ({refs['environment_and_archive']['oran_zip_bytes']:,} bytes, SHA-256 verified) | "
            "<b>Evidence Tags:</b> MEASURED-HW / MEASURED-SW / EXTERNAL REF / INFERRED / NOT MEASURED",
            sub_st,
        )
    )

    # Section 1
    story.append(Paragraph("1. What This Is", h1_st))
    story.append(
        Paragraph(
            "This report presents the first physical hardware-lab PTP baseline capture (Session 1, 2026-11-16, "
            f"{bs['pcap']['capture_span_h']:.2f} h / 4 h 11 min) across three physical machines on a "
            f"{refs['system_specs']['switch_model']} switch: an HP Z1 G9 grandmaster (software timestamps -S, "
            "CPU governor performance), a 5G-box slave (hardware timestamps -H, steered clock free_running 0), "
            "and a passive NUC capture host (tcpdump --time-stamp-precision=nano). "
            "<b>PTP-only scope (NOT MEASURED):</b> 5G core and UEs were not running; therefore, "
            "<b>5G impact and UE impact are NOT MEASURED</b>. Only logs_baseline is used as the clean baseline; "
            "earlier diagnostic/smoke folders (logs_smoke_ok, logs_run3_noperf, logs_before_baseline) are kept separate.",
            body_st,
        )
    )

    # Section 2
    story.append(Paragraph("2. System Specification Table", h1_st))
    sys_data = [
        [Paragraph("<b>Hostname</b>", cell_b), Paragraph("<b>Role</b>", cell_b), Paragraph("<b>Interface</b>", cell_b), Paragraph("<b>TS Mode</b>", cell_b), Paragraph("<b>Clock Identity</b>", cell_b), Paragraph("<b>OS / Kernel / linuxptp / Driver</b>", cell_b)],
        [Paragraph("administrator-HP-Z1-G9-Tower-Desktop-PC", cell_st), Paragraph("Grandmaster", cell_st), Paragraph("eno1", cell_st), Paragraph("-S (SW)", cell_st), Paragraph("2c58b9fffe943fba", cell_st), Paragraph("OS/Kernel/linuxptp/NIC driver: NOT RECORDED", cell_st)],
        [Paragraph("glab-System-Product-Name", cell_st), Paragraph("PTP Slave", cell_st), Paragraph("enp108s0", cell_st), Paragraph("-H (HW)", cell_st), Paragraph("1c697afffecbdcd4", cell_st), Paragraph("Ubuntu 22.04.5, kernel 6.8.0-138, Intel I225-LM (igc) PHC 0; linuxptp NOT RECORDED", cell_st)],
        [Paragraph("lab5g-NUC12DCMi9", cell_st), Paragraph("Capture PC", cell_st), Paragraph("enp107s0", cell_st), Paragraph("Passive nano", cell_st), Paragraph("Observer only", cell_st), Paragraph("igc (no PHC line printed); linuxptp 4.4 (tools only); OS/Kernel NOT RECORDED", cell_st)],
    ]
    story.append(make_table(sys_data, [1.55 * inch, 0.85 * inch, 0.68 * inch, 0.68 * inch, 1.05 * inch, 2.39 * inch]))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            f"<b>Configured PTP Profile (gm.cfg & slave.cfg):</b> domainNumber {refs['configs']['domainNumber']}, "
            f"L2 multicast {refs['configs']['ptp_dst_mac']}, E2E, G.8275.x, priority1 {refs['configs']['priority1']}, "
            f"priority2 {refs['configs']['priority2']}, maxStepsRemoved {refs['configs']['maxStepsRemoved']}, "
            f"logAnnounceInterval {refs['configs']['logAnnounceInterval']} (8/s), "
            f"logSyncInterval {refs['configs']['logSyncInterval']} (16/s), "
            f"logMinDelayReqInterval {refs['configs']['logMinDelayReqInterval']} (16/s), "
            f"announceReceiptTimeout {refs['configs']['announceReceiptTimeout']}, "
            f"twoStepFlag {refs['configs']['twoStepFlag']}, step_threshold {refs['configs']['step_threshold']}; "
            f"GM clockClass {refs['configs']['gm_clockClass']} (masterOnly 1), Slave clockClass {refs['configs']['slave_clockClass']} (slaveOnly 1).",
            body_st,
        )
    )

    # Section 3
    story.append(Paragraph("3. Baseline Verification (Part 4)", h1_st))
    v_data = [[Paragraph("<b>ID</b>", cell_b), Paragraph("<b>Source</b>", cell_b), Paragraph("<b>Metric</b>", cell_b), Paragraph("<b>Reference</b>", cell_b), Paragraph("<b>Recomputed (MEASURED-HW)</b>", cell_b), Paragraph("<b>Status</b>", cell_b)]]
    for r in ver_rows:
        v_data.append([
            Paragraph(r["group_id"], cell_st),
            Paragraph(r["source_file"].replace("oran_lab/logs_baseline/", ".../"), cell_st),
            Paragraph(r["metric"], cell_st),
            Paragraph(r["reference_value"][:52] + ("..." if len(r["reference_value"]) > 52 else ""), cell_st),
            Paragraph(r["recomputed_value"][:68] + ("..." if len(r["recomputed_value"]) > 68 else ""), cell_st),
            Paragraph(f"<b>{r['status']}</b>", cell_st),
        ])
    story.append(make_table(v_data, [0.35 * inch, 1.35 * inch, 1.45 * inch, 1.35 * inch, 1.92 * inch, 0.78 * inch]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<b>Mismatch explanation (row 11):</b> 21 of 22 verification rows match exactly. Reference timestamps "
            "2026-11-16T07:28:02Z / 11:28:23Z actually come from slave/oran_lab/logs_baseline/events.csv, whereas "
            "capture/oran_lab/logs_baseline/events.csv records 2026-11-16T07:17:01Z / 11:25:53Z. Host and pmc logs prove "
            "all three machines agreed on UTC within ~1 s (~07:11:30Z start); the operator ran lab.sh mark baseline_start ~11 min later on the slave.",
            body_st,
        )
    )

    # Section 4
    story.append(Paragraph("4. Hardware Noise Floor & Comparison to Software Testbed", h1_st))
    full_nf = nf["full_baseline_log_all_samples"]
    nf_data = [
        [Paragraph("<b>Metric (MEASURED-HW)</b>", cell_b), Paragraph("<b>Source</b>", cell_b), Paragraph("<b>n</b>", cell_b), Paragraph("<b>Median</b>", cell_b), Paragraph("<b>p5</b>", cell_b), Paragraph("<b>p95</b>", cell_b), Paragraph("<b>p99</b>", cell_b), Paragraph("<b>Min / Max</b>", cell_b)],
        [Paragraph("Slave rms (ns)", cell_st), Paragraph("ptp4l_slave.log", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['n']:,}", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['median']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['p5']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['p95_idx']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['p99']:,.2f}", cell_st), Paragraph(f"{full_nf['slave_rms_ns']['min']:,.0f} / {full_nf['slave_rms_ns']['max']:,.0f}", cell_st)],
        [Paragraph("|offsetFromMaster| (ns)", cell_st), Paragraph("slave/pmc", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['n']:,}", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['median']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['p5']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['p95_linear']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['p99']:,.1f}", cell_st), Paragraph(f"{full_nf['slave_abs_offset_pmc_ns']['min']:,.0f} / {full_nf['slave_abs_offset_pmc_ns']['max']:,.0f}", cell_st)],
        [Paragraph("meanPathDelay (ns)", cell_st), Paragraph("slave/pmc", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['n']:,}", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['median']:,.1f}", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['p5']:,.1f}", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['p95_linear']:,.1f}", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['p99']:,.1f}", cell_st), Paragraph(f"{full_nf['pmc_mean_path_delay_ns']['min']:,.0f} / {full_nf['pmc_mean_path_delay_ns']['max']:,.0f}", cell_st)],
        [Paragraph("delay (ns)", cell_st), Paragraph("ptp4l_slave.log", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['n']:,}", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['median']:,.1f}", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['p5']:,.1f}", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['p95_linear']:,.1f}", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['p99']:,.1f}", cell_st), Paragraph(f"{full_nf['ptp4l_delay_ns']['min']:,.0f} / {full_nf['ptp4l_delay_ns']['max']:,.0f}", cell_st)],
        [Paragraph("Servo freq (ppb)", cell_st), Paragraph("ptp4l_slave.log", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['n']:,}", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['median']:,.1f}", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['p5']:,.1f}", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['p95_linear']:,.1f}", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['p99']:,.2f}", cell_st), Paragraph(f"{full_nf['servo_freq_ppb']['min']:,.0f} / {full_nf['servo_freq_ppb']['max']:,.0f}", cell_st)],
    ]
    story.append(make_table(nf_data, [1.2 * inch, 0.9 * inch, 0.55 * inch, 0.72 * inch, 0.72 * inch, 0.72 * inch, 0.72 * inch, 1.67 * inch]))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            f"Across all 17 consecutive 15-minute windows, median rms held at {nf['windows_15min_rms_us_range'][0]}–{nf['windows_15min_rms_us_range'][1]} us (no drift). "
            "Because the grandmaster used software timestamps (-S), the floor is tens of microseconds, not nanoseconds (<b>nanosecond accuracy: NOT MEASURED</b>). "
            f"For comparison only (<b>EXTERNAL REF</b>), ITU-T G.8271.1 specifies {refs['external_refs']['g8271_1_ref_point_c_us']} us max|TE| at reference point C and "
            f"{refs['external_refs']['g8271_1_ref_point_e_us']} us at reference point E; <b>G.8271.1 compliance is NOT MEASURED</b> and cannot be demonstrated here. "
            f"In the earlier software testbed (<b>MEASURED-SW</b>, recovery_eval_runs_r13-r17.tgz, n={hw_sw['software_testbed_recovery_baseline']['n_samples']}), "
            f"median |offset| was {hw_sw['software_testbed_recovery_baseline']['abs_offset_median_us']} us and path delay median was "
            f"{hw_sw['software_testbed_recovery_baseline']['path_delay_median_us']} us with free_running 1 (clocks never steered), whereas here the slave clock IS steered.",
            body_st,
        )
    )
    for fig_fn, h_in in [("fig1_rms_over_time.png", 2.95), ("fig2_path_delay_over_time.png", 2.45), ("fig3_freq_over_time.png", 2.35)]:
        story.append(Image(os.path.join(REPORT, fig_fn), width=6.8 * inch, height=h_in * inch))
        story.append(Spacer(1, 4))

    # Section 5
    story.append(PageBreak())
    story.append(Paragraph("5. Frozen Rules on Real Traffic (False-Alarm Test)", h1_st))
    all_r = rule_sum["all_segments_in_capture_baseline_window"]
    story.append(
        Paragraph(
            f"The capture [baseline_start, baseline_end] interval (1,061,025 frames) yielded <b>{all_r['n_segments']}</b> non-overlapping 45-s segments "
            f"({rule_sum['full_45s_segments_only']['n_segments']} full 45.0 s + 1 trailing 39.672 s segment). "
            "Context A retains the unchanged software-campaign identities; Context B provisions the hardware GM (2c58b9fffe943fba) and slave (1c697afffecbdcd4), "
            "with the GM also entered as expected_bc_identity (expected_steps_removed_at_ru=0) because the lab has no boundary clock (<b>INFERRED</b> adaptation).",
            body_st,
        )
    )
    fa_data = [
        [Paragraph("<b>Context</b>", cell_b), Paragraph("<b>Rule Version</b>", cell_b), Paragraph("<b>BENIGN</b>", cell_b), Paragraph("<b>ATTACK</b>", cell_b), Paragraph("<b>UNKNOWN</b>", cell_b), Paragraph("<b>False-Alarm Rate [Wilson 95% CI]</b>", cell_b), Paragraph("<b>Clauses Fired</b>", cell_b)],
        [Paragraph("Context A (SW IDs)", cell_st), Paragraph("Base (decision_rule.py)", cell_st), Paragraph(str(all_r["context_A"]["base_rule"]["BENIGN"]), cell_st), Paragraph(str(all_r["context_A"]["base_rule"]["ATTACK"]), cell_st), Paragraph(str(all_r["context_A"]["base_rule"]["UNKNOWN"]), cell_st), Paragraph(f"{all_r['context_A']['base_rule']['false_alarm_rate']:.4f} [{all_r['context_A']['base_rule']['wilson_95_ci'][0]:.4f}, {all_r['context_A']['base_rule']['wilson_95_ci'][1]:.4f}]", cell_st), Paragraph("A1 (328, expected)", cell_st)],
        [Paragraph("Context A (SW IDs)", cell_st), Paragraph("v3 (decision_rule_v3.py)", cell_st), Paragraph(str(all_r["context_A"]["v3_rule"]["BENIGN"]), cell_st), Paragraph(str(all_r["context_A"]["v3_rule"]["ATTACK"]), cell_st), Paragraph(str(all_r["context_A"]["v3_rule"]["UNKNOWN"]), cell_st), Paragraph(f"{all_r['context_A']['v3_rule']['false_alarm_rate']:.4f} [{all_r['context_A']['v3_rule']['wilson_95_ci'][0]:.4f}, {all_r['context_A']['v3_rule']['wilson_95_ci'][1]:.4f}]", cell_st), Paragraph("A1 (328, expected)", cell_st)],
        [Paragraph("Context B (Lab IDs)", cell_st), Paragraph("Base (decision_rule.py)", cell_st), Paragraph(f"<b>{all_r['context_B']['base_rule']['BENIGN']}</b>", cell_st), Paragraph(f"<b>{all_r['context_B']['base_rule']['ATTACK']}</b>", cell_st), Paragraph(str(all_r["context_B"]["base_rule"]["UNKNOWN"]), cell_st), Paragraph(f"<b>{all_r['context_B']['base_rule']['false_alarm_rate']:.4f} [{all_r['context_B']['base_rule']['wilson_95_ci'][0]:.4f}, {all_r['context_B']['base_rule']['wilson_95_ci'][1]:.4f}]</b>", cell_st), Paragraph("NONE (0 alarms, incl. all 10 dips)", cell_st)],
        [Paragraph("Context B (Lab IDs)", cell_st), Paragraph("v3 (decision_rule_v3.py)", cell_st), Paragraph(f"<b>{all_r['context_B']['v3_rule']['BENIGN']}</b>", cell_st), Paragraph(f"<b>{all_r['context_B']['v3_rule']['ATTACK']}</b>", cell_st), Paragraph(str(all_r["context_B"]["v3_rule"]["UNKNOWN"]), cell_st), Paragraph(f"<b>{all_r['context_B']['v3_rule']['false_alarm_rate']:.4f} [{all_r['context_B']['v3_rule']['wilson_95_ci'][0]:.4f}, {all_r['context_B']['v3_rule']['wilson_95_ci'][1]:.4f}]</b>", cell_st), Paragraph("A_wholesecond (328/328); D1=0, D2=0", cell_st)],
    ]
    story.append(make_table(fa_data, [0.98 * inch, 1.15 * inch, 0.62 * inch, 0.62 * inch, 0.70 * inch, 1.65 * inch, 1.48 * inch]))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "<b>Predicted Finding Confirmed (MEASURED-HW):</b> On real hardware the frozen v3 rule produces false alarms on genuine benign traffic "
            "(328/328 = 100.0%) because of the clockClass-6-without-traceability clause in detect_wholesecond (gm_clock_class <= 6 while timeTraceable=0 "
            "and currentUtcOffsetValid=0). This is a known limitation previously noted (it will also false-alarm on real PRTC hardware). "
            "<b>Options before Session 2 (frozen rule unchanged here):</b> (a) configure the lab GM with clockClass 248 (honest without GPS); "
            "(b) add a context flag declaring an emulated GM; (c) create a hashed v4 rule reading that flag (both (b) and (c) require a new frozen version).",
            callout_st,
        )
    )

    # Section 6
    story.append(Paragraph("6. Anomalies, -610 ppm Triangulation & Benign Hardware Faults", h1_st))
    dip_data = [[Paragraph("<b>Dip</b>", cell_b), Paragraph("<b>Start UTC</b>", cell_b), Paragraph("<b>Trigger (s)</b>", cell_b), Paragraph("<b>Plateau (s)</b>", cell_b), Paragraph("<b>Min (ns)</b>", cell_b), Paragraph("<b>Dip Med (ns)</b>", cell_b), Paragraph("<b>Pre-Dip (ns)</b>", cell_b), Paragraph("<b>Depth (us)</b>", cell_b)]]
    for d in dips:
        dip_data.append([
            Paragraph(d["dip_id"], cell_st),
            Paragraph(d["start_utc"].replace("2026-11-16T", ""), cell_st),
            Paragraph(d["trigger_duration_s"], cell_st),
            Paragraph(d["plateau_duration_s"], cell_st),
            Paragraph(f"{int(d['min_delay_ns']):,}", cell_st),
            Paragraph(f"{float(d['dip_median_delay_ns']):,.1f}", cell_st),
            Paragraph(f"{float(d['pre_dip_median_ns']):,.1f}", cell_st),
            Paragraph(d["depth_vs_pre_dip_us"], cell_st),
        ])
    story.append(make_table(dip_data, [0.4 * inch, 0.95 * inch, 0.8 * inch, 0.85 * inch, 0.85 * inch, 1.05 * inch, 1.1 * inch, 1.2 * inch]))
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            f"<b>Dip correlation (MEASURED-HW):</b> {dip_corr['finding_summary']} "
            f"<br/><b>Offline triangulation of -610 ppm (MEASURED-HW & INFERRED):</b> Follow_Up vs matching Sync capture gives slope "
            f"<b>+{tri['part6_4a_followup_vs_matching_sync_all']['slope_ppm']} ppm</b> (R^2={tri['part6_4a_followup_vs_matching_sync_all']['r_squared']:.9f}, "
            f"n={tri['part6_4a_followup_vs_matching_sync_all']['n']:,}); Delay_Resp vs matching Delay_Req gives "
            f"<b>+{tri['part6_4b_delayresp_vs_matching_delayreq_all']['slope_ppm']} ppm</b> (R^2={tri['part6_4b_delayresp_vs_matching_delayreq_all']['r_squared']:.9f}, "
            f"n={tri['part6_4b_delayresp_vs_matching_delayreq_all']['n']:,}). Combined with slave servo median {tri['slave_servo_median_ppm']} ppm, "
            f"the slave I225-LM PHC and NUC agree within +{tri['implied_slave_phc_vs_nuc_ppm']} ppm, identifying the GM system clock as the abnormal oscillator "
            "(caveat: NUC is free-running without NTP).",
            body_st,
        )
    )
    story.append(Image(os.path.join(REPORT, "fig4_triangulation_610ppm.png"), width=6.6 * inch, height=2.55 * inch))
    story.append(Spacer(1, 4))

    f_data = [[Paragraph("<b>ID</b>", cell_b), Paragraph("<b>Benign Hardware Fault / Look-Alike</b>", cell_b), Paragraph("<b>Evidence & Label</b>", cell_b), Paragraph("<b>SW Analogue</b>", cell_b)]]
    for f in faults:
        f_data.append([
            Paragraph(f["id"], cell_st),
            Paragraph(f["event"], cell_st),
            Paragraph(f["evidence_label"][:95] + ("..." if len(f["evidence_label"]) > 95 else ""), cell_st),
            Paragraph(f["resembles_sw_class"], cell_st),
        ])
    story.append(make_table(f_data, [0.85 * inch, 2.3 * inch, 2.35 * inch, 1.7 * inch]))

    # Section 7
    story.append(Paragraph("7. Class Coverage (Part 7 Summary)", h1_st))
    cov_data = [[Paragraph("<b>Software Class</b>", cell_b), Paragraph("<b>Session 2 Runbook Block</b>", cell_b), Paragraph("<b>Match</b>", cell_b), Paragraph("<b>HW Evidence</b>", cell_b)]]
    for r in cov["rows"]:
        cov_data.append([Paragraph(html.escape(r["sw_class"]), cell_st), Paragraph(html.escape(r["lab_block"]), cell_st), Paragraph(html.escape(r["match"]), cell_st), Paragraph(html.escape(r["hw_evidence_today"]), cell_st)])
    story.append(make_table(cov_data, [1.45 * inch, 2.45 * inch, 2.05 * inch, 1.25 * inch]))
    story.append(Spacer(1, 4))
    story.append(Paragraph(cov["summary_sentence"], info_st))

    # Section 8 & 9
    story.append(KeepTogether([
        Paragraph("8. Limits (NOT MEASURED & Scope Boundaries)", h1_st),
        Paragraph(
            "1) GM software timestamps (-S) cap precision at tens of microseconds (<b>nanosecond accuracy: NOT MEASURED; G.8271.1 compliance: NOT MEASURED</b>). "
            "2) Emulated GM without GPS advertises clockClass 6 with timeTraceable=0, triggering 328/328 v3 false alarms. "
            "3) No 5G/UE link in baseline (<b>5G impact and UE impact: NOT MEASURED</b>). "
            "4) Switch isolation unconfirmed (ports 6, 12, 14 carried unknown devices). "
            "5) Single slave, no boundary clock (A8 and B_bc_replacement NOT POSSIBLE). "
            "6) NUC capture clock is free-running (no NTP). "
            "7) Session 2 not yet run (attack success on hardware: NOT MEASURED).",
            body_st,
        ),
        Paragraph("9. How This Changes the Project's Evidence", h1_st),
        Paragraph(
            "<b>1) First physical hardware evidence (MEASURED-HW):</b> 1,084,252 real PTP frames (0 drops) and 15,053 slave servo samples over 4.19 h. "
            "<b>2) First steered-clock measurements (MEASURED-HW):</b> unlike the free_running 1 software testbed (MEASURED-SW), the physical slave steers its PHC, "
            "exposing real oscillator skew (-609.94 ppm, triangulated to +615.45 ppm GM skew) and bimodal path-delay steps (134.3 us <-> 86.5 us). "
            "<b>3) First benign false-alarm benchmark (MEASURED-HW):</b> confirms 0/328 false alarms for frozen base decision_rule.py (Context B) while "
            "experimentally confirming the predicted 328/328 clockClass-6 false alarm in decision_rule_v3.py.",
            body_st,
        ),
    ]))

    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
    print("Built PDF:", PDF_PATH, "size:", os.path.getsize(PDF_PATH))


if __name__ == "__main__":
    main()
