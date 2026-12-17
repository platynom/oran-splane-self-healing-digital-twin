// PRISM S-plane final review deck v11 — every number taken from PRISM_IEEE_Paper_v2.pdf (16 Dec 2026)
const pptxgen = require('pptxgenjs');
const { applyTheme } = require('/root/.claude/skills/synced/47ee8308-853e-4f3e-93bb-7940ef714cf7_2a4cc0da-8a79-4202-ae6a-a5ae77b9fb7c/pptx/scripts/apply_theme.js');

const THEME = {
  name: 'PRISM SPlane',
  headFontFace: 'Cambria', bodyFontFace: 'Calibri',
  colors: { dk1: '1B2A30', lt1: 'FFFFFF', dk2: '0B3C49', lt2: 'EAF1F3',
    accent1: '0B3C49', accent2: 'E07A1F', accent3: '2E7D5B', accent4: 'B23A3A', accent5: '5B7A86', accent6: 'C9D6DB',
    hlink: '0B5C9E', folHlink: '5B7A86' }
};
const HEX = THEME.colors;
const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE';
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'PRISM - S-Plane attack vs benign fault detection and control-matched recovery';
pres.author = 'Tanmaya Kumar, Raghu Ram K, Munipalle Jaswanth Kumar';
const C = pres.SchemeColor;
const FOOT = 'PRISM - AI-Native Self-Healing O-RAN Network using a Digital Twin';

pres.defineSlideMaster({
  title: 'TITLE_DARK', background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.7, y: 1.5, w: 11.9, h: 2.0, fontFace: 'Cambria', fontSize: 38, bold: true, color: C.background1, valign: 'bottom' }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 0.7, y: 3.7, w: 11.9, h: 3.0, fontFace: 'Calibri', fontSize: 18, color: C.background2, valign: 'top' }, text: '' } },
  ],
});
pres.defineSlideMaster({
  title: 'CONTENT', background: { color: HEX.lt1 },
  margin: [0.5, 0.5, 0.6, 0.5],
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.5, y: 0.3, w: 12.3, h: 0.9, fontFace: 'Cambria', fontSize: 32, bold: true, color: C.text2, valign: 'middle' }, text: '' } },
    { text: { text: FOOT, options: { x: 0.5, y: 7.02, w: 9, h: 0.3, fontFace: 'Calibri', fontSize: 10, color: C.accent5 } } },
  ],
  slideNumber: { x: 12.3, y: 7.02, w: 0.6, h: 0.3, fontFace: 'Calibri', fontSize: 10, color: HEX.accent5, align: 'right' },
});

let n = 0;
function content(title, section) {
  const s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: section });
  s.addText(title, { placeholder: 'title' });
  n++; return s;
}
function card(s, x, y, w, h, head, body, opt = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: opt.fill || C.background2 }, line: { color: opt.fill || C.background2 }, rectRadius: 0.08, objectName: 'card ' + head });
  s.addText([{ text: head, options: { bold: true, fontSize: opt.hs || 18, color: opt.hc || C.text2, breakLine: true } },
             { text: body, options: { fontSize: opt.bs || 15, color: C.text1 } }],
    { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: h - 0.3, valign: 'top', isTextBox: true, paraSpaceAfter: 4, fontFace: 'Calibri' });
}
function stat(s, x, y, w, big, label, color) {
  s.addText(big, { x, y, w, h: 0.9, fontFace: 'Cambria', fontSize: 40, bold: true, color: color || C.accent1, isTextBox: true, margin: 0 });
  s.addText(label, { x, y: y + 0.9, w, h: 0.7, fontFace: 'Calibri', fontSize: 14, color: C.accent5, isTextBox: true, margin: 0, valign: 'top' });
}
function bullets(s, items, x, y, w, h, fs = 16) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontFace: 'Calibri', fontSize: fs, color: C.text1, valign: 'top', isTextBox: true, paraSpaceAfter: 8 });
}
function tableOpts(colW, x, y) {
  return { x, y, w: colW.reduce((a, b) => a + b, 0), colW, fontFace: 'Calibri', fontSize: 13, color: HEX.dk1,
    border: { type: 'solid', pt: 0.5, color: HEX.accent6 }, valign: 'middle', margin: 0.05 };
}
const H = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } });

// 1 Title
pres.addSection({ title: 'Opening' });
{
  const s = pres.addSlide({ masterName: 'TITLE_DARK', sectionTitle: 'Opening' }); n++;
  s.addText('Telling Timing Attacks from Benign Faults on the O-RAN Fronthaul S-Plane', { placeholder: 'title' });
  s.addText([
    { text: 'Standards-grounded detection with abstention and control-matched recovery on software and hardware PTP testbeds', options: { breakLine: true, italic: true } },
    { text: ' ', options: { breakLine: true } },
    { text: 'Samsung PRISM worklet: AI-Native Self-Healing O-RAN Network using a Digital Twin', options: { breakLine: true, bold: true } },
    { text: 'Tanmaya Kumar · Raghu Ram K · Munipalle Jaswanth Kumar', options: { breakLine: true } },
    { text: 'Mentors: Navin Kumar (Amrita School of Engineering, Bengaluru) · Bikas Singh (NovaThink Tech)' },
  ], { placeholder: 'body' });
  s.addNotes('This review covers the full worklet: the problem, the two testbeds, the frozen decision rule, the recovery loop, the learned detectors, and every result reported in the IEEE draft v2, including the hardware recovery trials of 14 and 15 December.');
}

// 2 Problem
pres.addSection({ title: 'Problem and model' });
{
  const s = content('Why the S-plane needs attack-vs-fault discrimination', 'Problem and model');
  card(s, 0.5, 1.45, 3.95, 2.6, 'Timing feeds the radio', 'The O-RU takes phase and time from PTP on the open fronthaul. Loss of sync becomes loss of service within seconds.');
  card(s, 4.69, 1.45, 3.95, 2.6, 'PTP is unauthenticated', 'A device on the fronthaul can pose as a better grandmaster, forge Sync or Announce, flood, replay or remove PTP traffic.');
  card(s, 8.88, 1.45, 3.95, 2.6, 'Benign look-alikes', 'Planned GM failover, BC replacement, congestion and topology changes produce the same symptoms as attacks.');
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 4.4, w: 12.33, h: 2.3, fill: { color: C.background1 }, line: { color: C.accent6, width: 1 }, rectRadius: 0.08, objectName: 'key question' });
  s.addText([
    { text: 'The decision the monitor must make', options: { bold: true, fontSize: 18, color: C.accent2, breakLine: true } },
    { text: 'Attack, benign fault, or not enough evidence to tell? The right response differs, and an automated action on a false alarm can itself cause an outage. TIMESAFE showed a spoofing attack can make a production-ready O-RAN base station fail within 2 seconds.', options: { fontSize: 16, color: C.text1 } },
  ], { x: 0.75, y: 4.55, w: 11.8, h: 2.0, valign: 'top', isTextBox: true, fontFace: 'Calibri' });
  s.addNotes('Two constants frame the problem: the radio needs time from PTP, and PTP on the fronthaul is normally unauthenticated. The hard part is not detecting an anomaly but deciding whether it is an attack or a benign operation that looks like one.');
}

// 3 Threat & fault model
{
  const s = content('Three verdicts, three responses', 'Problem and model');
  const cols = [
    ['ATTACK', 'Legality or provisioning is violated (e.g., unprovisioned GM wins BMCA, forged identity, malformed frames, timescale abuse).', 'Isolate the source after 2-of-3 persistence, then verify; roll back if verification fails.', C.accent4],
    ['BENIGN', 'Observations are explained by a provisioned change or a fault inside normal bounds.', 'No action.', C.accent3],
    ['UNKNOWN', 'Evidence fits both an attack and an unprovisioned benign change (e.g., unplanned failover to an unlisted GM).', 'Escalate to an operator. Never automatic action.', C.accent2],
  ];
  cols.forEach((c, i) => {
    const x = 0.5 + i * 4.19;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.45, w: 3.95, h: 4.6, fill: { color: C.background2 }, line: { color: C.background2 }, rectRadius: 0.08, objectName: 'verdict ' + c[0] });
    s.addText(c[0], { x: x + 0.2, y: 1.6, w: 3.55, h: 0.6, fontFace: 'Cambria', fontSize: 24, bold: true, color: c[3], isTextBox: true, margin: 0 });
    s.addText([{ text: 'When', options: { bold: true, breakLine: true } }, { text: c[1], options: { breakLine: true } }, { text: ' ', options: { breakLine: true } },
      { text: 'Response', options: { bold: true, breakLine: true } }, { text: c[2] }],
      { x: x + 0.2, y: 2.3, w: 3.55, h: 3.6, fontFace: 'Calibri', fontSize: 15, color: C.text1, valign: 'top', isTextBox: true, margin: 0 });
  });
  s.addText('Adversary: an internal Layer-2 injector on the fronthaul (RFC 7384). It holds no key and does not control the legitimate grandmaster.', { x: 0.5, y: 6.25, w: 12.3, h: 0.5, fontFace: 'Calibri', fontSize: 14, italic: true, color: C.accent5, isTextBox: true, margin: 0 });
  s.addNotes('UNKNOWN is a legitimate outcome, not a failure. It is how the system avoids forcing a binary verdict when the evidence does not support one.');
}

// 4 Testbeds
pres.addSection({ title: 'System and design' });
{
  const s = content('Two testbeds: software and hardware', 'System and design');
  card(s, 0.5, 1.45, 6.0, 2.6, 'Software testbed', '6 linuxptp 4.0 ptp4l daemons in Linux network namespaces: GM-A, GM-B, a boundary clock, RU1-RU3. G.8275.1 settings, software timestamps, free_running 1 (offsets measured, clocks never steered). No O-DU, O-RU or radio.', { bs: 15 });
  card(s, 6.83, 1.45, 6.0, 2.6, 'Hardware lab (4 PCs, isolated switch)', 'PC1 passive capture (NUC) · PC2 grandmaster (software timestamps, clockClass 6) · PC3 client with hardware timestamps (Intel I225-LM) + monitor · PC4 attacker / standby GM. No 5G core, radio or UE connected.', { bs: 15 });
  s.addImage({ path: 'fig2_hardware_lab.png', x: 6.83 + (6.0 - 5.6) / 2, y: 4.4, w: 5.6, h: 5.6 * 276 / 903, altText: 'Four-PC hardware lab topology' });
  bullets(s, ['Domain 24, Layer-2 multicast, E2E delay, two-step', 'Announce 8/s · Sync 16/s · Delay_Req 16/s', 'announceReceiptTimeout 3'], 0.5, 4.45, 6.0, 1.9, 16);
  s.addNotes('Both testbeds use the same G.8275.1-style profile. The software testbed gives scale and repeatability; the hardware lab gives real NICs, a real switch and real clock behaviour.');
}

// 5 Architecture
{
  const s = content('Monitoring and recovery chain', 'System and design');
  const w = 12.3; s.addImage({ path: 'fig1_monitoring_recovery_chain.png', x: 0.5, y: 1.5, w, h: w * 572 / 1928, altText: 'Monitoring and recovery chain' });
  bullets(s, ['Only a persistent ATTACK on an unprovisioned source leads to isolation', 'UNKNOWN, and anything a safety guard blocks, escalates only', 'A separate service-continuity channel fails over to a standby source when no provisioned Announce arrives for more than 2 s', 'The learned detector runs in shadow mode and never triggers actions'], 0.5, 5.35, 12.3, 1.6, 15);
  s.addNotes('Window 6 s evaluated every 1 s; 2-of-3 persistence with a 12 s warm-up; verification through pmc within 20 s; at most four actions per incident.');
}

// 6 Frozen rule
{
  const s = content('A frozen, standards-grounded decision rule', 'System and design');
  bullets(s, [
    'Clauses test legality and provisioning, not learned statistics: unprovisioned GM that can win BMCA, MAC vs clock-identity mismatch, sequenceId regressions, priority1 ≠ 128, undefined messageType, timePropertiesDS abuse, rate starvation',
    'Hash-frozen (SHA-256) before the data they are evaluated on are collected or opened',
    'Lineage: base → v3 (starvation, malformed, whole-second) → v4 (emulated-GM context flag) → v5 = v4 + D4 for hardware recovery trials',
  ], 0.5, 1.45, 6.6, 5.2, 16);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 7.5, y: 1.45, w: 5.33, h: 5.2, fill: { color: C.background2 }, line: { color: C.background2 }, rectRadius: 0.08, objectName: 'equations' });
  s.addText([
    { text: 'Verdict', options: { bold: true, color: C.text2, breakLine: true } },
    { text: 'v_t = R(φ(W_t), C) ∈ {ATTACK, BENIGN, UNKNOWN}', options: { fontFace: 'Cambria', breakLine: true } },
    { text: ' ', options: { breakLine: true } },
    { text: 'Rate starvation', options: { bold: true, color: C.text2, breakLine: true } },
    { text: 'r_m(W_t) / r*_m < 0.5', options: { fontFace: 'Cambria', breakLine: true } },
    { text: ' ', options: { breakLine: true } },
    { text: 'D4: Delay_Req flood (v5)', options: { bold: true, color: C.text2, breakLine: true } },
    { text: 'unprovisioned Delay_Req share > 1 % AND count ≥ 10 in the window', options: { fontFace: 'Cambria', breakLine: true } },
    { text: 'Keys on Ethernet source: the hardware flood used a new random clock identity in every frame.', options: { italic: true, color: C.accent5 } },
  ], { x: 7.75, y: 1.65, w: 4.85, h: 4.8, fontFace: 'Calibri', fontSize: 16, color: C.text1, valign: 'top', isTextBox: true });
  s.addNotes('No thresholds were fitted to data. Every version is frozen by hash before evaluation, so results on later data are genuinely out-of-sample for that version.');
}

// 7 Recovery loop
{
  const s = content('Detect, isolate, verify, roll back', 'System and design');
  const steps = [['1', 'Detect', 'Rule verdict every 1 s on a 6 s window'], ['2', 'Persist', '2 of last 3 ATTACK, after a 12 s warm-up'], ['3', 'Localize', 'Ethernet source of the offending frames'], ['4', 'Guard', 'Never isolate a provisioned or rolled-back source: escalate'], ['5', 'Act', 'Isolate source (nftables on software, generic XDP on hardware) or fail over'], ['6', 'Verify', 'pmc: provisioned parent and GM, SLAVE / UNCALIBRATED within 20 s; else roll back + escalate']];
  steps.forEach((st, i) => {
    const x = 0.5 + i * 2.07;
    s.addShape(pres.shapes.OVAL, { x: x + 0.62, y: 1.6, w: 0.7, h: 0.7, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: 'step ' + st[0] });
    s.addText(st[0], { x: x + 0.62, y: 1.6, w: 0.7, h: 0.7, fontFace: 'Cambria', fontSize: 20, bold: true, color: C.background1, align: 'center', valign: 'middle', isTextBox: true, margin: 0 });
    s.addText(st[1], { x, y: 2.45, w: 1.95, h: 0.45, fontFace: 'Cambria', fontSize: 18, bold: true, color: C.text2, align: 'center', isTextBox: true, margin: 0 });
    s.addText(st[2], { x, y: 2.95, w: 1.95, h: 1.9, fontFace: 'Calibri', fontSize: 14, color: C.text1, align: 'center', valign: 'top', isTextBox: true, margin: 0 });
  });
  card(s, 0.5, 5.05, 12.33, 1.65, 'Why a separate service-continuity channel', 'Inside a sliding window the rate-starvation clause cannot see an ongoing total blackhole (its persistence and rate conditions exclude each other). If no provisioned master is heard for > 2 s (10 s in a maintenance window), the loop activates a standby source.', { bs: 15 });
  s.addNotes('On hardware, ptp4l reads frames through a packet socket that sees them before netfilter and tc ingress, so the healer uses a generic XDP program that admits PTP only from provisioned sources.');
}

// 8 Software detection
pres.addSection({ title: 'Results' });
{
  const s = content('Software testbed: detection over 168 live runs', 'Results');
  const rows = [[H('Scenario'), H('Type'), H('Correct')],
    ['A1 rogue GM, A2 Sync spoof, A3 replay, A5 flood, A8 rogue BC', 'attack', '12/12 each'],
    ['C1 packet removal (blackhole)', 'attack', '11/12'],
    ['C2 malformed, C3 whole-second abuse', 'attack', '12/12 each'],
    ['Baseline, B2 GM failover, B7 topology', 'benign', '12/12 each'],
    ['B3 PDV congestion', 'benign', '11/12 (1 UNKNOWN)'],
    ['B_bc_replacement', 'benign', '0/12'],
    ['B_unplanned_failover', 'ambiguous', '12/12 UNKNOWN']];
  s.addTable(rows, tableOpts([5.1, 1.4, 1.9], 0.5, 1.5));
  stat(s, 9.4, 1.5, 3.4, '0.990', 'macro sensitivity (v3)');
  stat(s, 9.4, 3.2, 3.4, '0.783', 'macro specificity; 0.979 (47/48) without B_bc_replacement', C.accent2);
  bullets(s, ['C1 miss is a measured limit: a 60 % blackhole gives ratio 0.505 vs the 0.5 threshold', 'B_bc_replacement: the base rule\'s rogue-BC clause reads only the primary BC identity', 'Random Forest on servo features: 24/56 runs vs 20/56 always-BENIGN vs 51/56 for the rule'], 0.5, 5.0, 12.3, 1.8, 14);
  s.addNotes('The base rule alone reached a macro sensitivity of 0.625, so the v3 clauses account for most of the coverage. The one benign scenario that fails is fully explained and has a concrete fix.');
}

// 9 Software recovery
{
  const s = content('Software testbed: recovery in 140 pre-registered runs', 'Results');
  s.addChart(pres.charts.BAR, [
    { name: 'Control (no action)', labels: ['A1 rogue GM', 'C1 interception', 'C3 whole-second'], values: [38.5, 39.0, 38.5] },
    { name: 'Loop (median)', labels: ['A1 rogue GM', 'C1 interception', 'C3 whole-second'], values: [2.0, 2.5, 2.0] },
  ], { x: 0.5, y: 1.4, w: 7.2, h: 5.3, barDir: 'col', barGrouping: 'clustered', chartColors: [HEX.accent5, HEX.accent2],
    showTitle: true, title: 'RU1/RU2 unhealthy time (s of 40 s)', titleFontFace: '+mn-lt', titleFontSize: 14, titleColor: HEX.dk1,
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0.0', dataLabelFontFace: '+mn-lt', dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
    showLegend: true, legendPos: 'b', legendFontFace: '+mn-lt', legendFontSize: 12,
    catAxisLabelFontFace: '+mn-lt', catAxisLabelFontSize: 12, catAxisLabelColor: HEX.dk1, valAxisLabelFontFace: '+mn-lt', valAxisLabelFontSize: 11, valAxisLabelColor: HEX.accent5,
    valAxisMaxVal: 45, valAxisLabelFormatCode: '0', valGridLine: { color: 'DDE5E8', size: 0.5 }, catGridLine: { style: 'none' } });
  const hyp = [['H1 restoration', 'PASS', C.accent3], ['H2 containment', 'PASS', C.accent3], ['H3 no harm', 'FAIL', C.accent4], ['H4 abstention', 'PASS', C.accent3], ['Control integrity', 'PASS', C.accent3]];
  hyp.forEach((h, i) => {
    const y = 1.5 + i * 0.62;
    s.addText(h[0], { x: 8.1, y, w: 3.0, h: 0.5, fontFace: 'Calibri', fontSize: 16, color: C.text1, isTextBox: true, margin: 0, valign: 'middle' });
    s.addText(h[1], { x: 11.2, y, w: 1.6, h: 0.5, fontFace: 'Calibri', fontSize: 16, bold: true, color: h[2], isTextBox: true, margin: 0, valign: 'middle' });
  });
  bullets(s, ['5/5 restored in A1, C1, C3; A2, A3, A5, A8, C2 had no effect without action, so the loop shows containment there', 'H3: 1/25 benign loop runs took a disruptive action (B3 r17, a real 16.5 s outage cut to 3.5 s), Wilson 95 % CI [0.007, 0.195]', '0 actions in 70 control runs'], 8.1, 4.75, 4.75, 2.1, 13);
  s.addNotes('Detection came about 1.1 s after the fault, the action about 2.1 s after it. The no-harm hypothesis failed and is reported as a failure even though the action helped.');
}

// 10 HW Session 1
{
  const s = content('Hardware Session 1: 4.19 h benign baseline', 'Results');
  const w = 7.6; s.addImage({ path: 'fig_s1_path_delay.png', x: 0.5, y: 1.5, w, h: w * 756 / 1800, altText: 'Session 1 path delay' });
  s.addText('Client path delay: about 134 µs for 72.2 % of the time, ten episodes near 86 µs lasting 29 s to 1,282 s; cause unknown', { x: 0.5, y: 4.85, w: 7.6, h: 0.7, fontFace: 'Calibri', fontSize: 13, italic: true, color: C.accent5, isTextBox: true, margin: 0 });
  stat(s, 8.6, 1.4, 4.2, '1,084,252', 'PTP frames, 0 capture drops, no sequenceId gaps');
  stat(s, 8.6, 2.85, 4.2, '+615.45 ppm', 'GM vs capture PC (OLS slope); client servo applied −609.94 ppm');
  stat(s, 8.6, 4.3, 4.2, '328/328', 'false alarms by rule v3 (base rule 0/328)', C.accent4);
  s.addText('Median ptp4l rms offset 23.4 µs (22.7-24.0 µs in all 17 windows of 15 min). The v3 false alarms come from one clause: clockClass 6 with timeTraceable 0 (no GNSS).', { x: 0.5, y: 6.05, w: 12.3, h: 0.8, fontFace: 'Calibri', fontSize: 14, color: C.text1, isTextBox: true, margin: 0 });
  s.addNotes('Both the delay shift and the large frequency offset resemble attack signatures. They are exactly the benign look-alikes a detector must tolerate.');
}

// 11 HW Session 2 figure
{
  const s = content('Hardware Session 2: measured attack impact', 'Results');
  const h = 5.3; s.addImage({ path: 'fig_victim_impact.png', x: 0.5, y: 1.4, w: h * 2100 / 1380, h, altText: 'Victim offset per attack class' });
  const x = 0.5 + h * 2100 / 1380 + 0.4;
  bullets(s, ['Forged Sync: offset 25.8-25.9 s (median), SLAVE ↔ UNCALIBRATED cycling', 'Rogue GM (priority1 = 1): client on the rogue for 99-100 % of the window', 'Whole-second Announce: up to 3.44-373 ms, onset 7.1-76.1 s', 'Delay_Req flood and malformed frames: no offset effect', 'Benign |offset|: median 14.4 µs, p99.9 110 µs'], x, 1.45, 12.83 - x, 5.3, 15);
  s.addNotes('18 trials started 11 minutes apart: 300 s before, 120.9 s of injection, 181.4 s after. Panels show repeat 1 of each class; grey is the injection window, dashed is the benign p99.9.');
}

// 12 HW Session 2 table
{
  const s = content('Session 2: injected condition vs observed impact', 'Results');
  const rows = [[H('Class'), H('Max |θ| in window'), H('Time on rogue GM'), H('Onset'), H('Recovery after stop')],
    ['a1 forged Sync', '32.2-38.9 s', '0 %', '0.3-1.0 s', '5.4-7.5 s'],
    ['a2 rogue GM', '5.6-22.8 µs (to rogue)', '99-100 %', '0.1-0.8 s', '2.8-4.0 s'],
    ['c3 whole-second', '3.44-373 ms', '0 %', '7.1-76.1 s', '3.9-6.0 s'],
    ['a3 Delay_Req flood', '71-82 µs', '0 %', 'no effect', '-'],
    ['c2 malformed', '65-78 µs', '0 %', 'no effect', '-'],
    ['null control', '67-76 µs', '0 %', '-', '-']];
  s.addTable(rows, tableOpts([2.9, 2.6, 2.2, 2.1, 2.5], 0.5, 1.5));
  card(s, 0.5, 5.0, 12.33, 1.7, 'How ground truth was set', 'Host wall clocks were not synchronized, so injection start was taken from the first attack frame on the capture PC, not from host marks. The capture was near-lossless (one 2.6 s capture-side gap). 3 repeats per class; ranges are across repeats.', { bs: 15 });
  s.addNotes('Flood: about 1,600 frames/s achieved against 2,000 configured; the GM answered every request and the client mean path delay dropped from about 195 to 81 microseconds, inside the benign envelope.');
}

// 13 Detectors on hardware
{
  const s = content('Detectors on the hardware attack data', 'Results');
  stat(s, 0.5, 1.45, 3.7, '4 of 5', 'attack classes detected by frozen rule v4 (a1, a2, c2, c3: 3/3 each)', C.accent3);
  stat(s, 0.5, 3.15, 3.7, '0', 'false alarms on 18 pre-attack slices, controls, CPU stress and 69 overnight slices (≈11.5 h)', C.accent3);
  s.addText('Flood missed (0/3): each forged Delay_Req carried a new random clock identity. D4 fired on 57/57 flood windows and 0/8,111 benign windows, but was designed on this session (development data).', { x: 0.5, y: 4.95, w: 3.7, h: 1.8, fontFace: 'Calibri', fontSize: 13, color: C.text1, isTextBox: true, margin: 0, valign: 'top' });
  const rows = [[H('Detector (features)'), H('a1'), H('a2'), H('a3'), H('c2'), H('c3'), H('FA')],
    ['Envelope (packet)', '1.00', '1.00', '1.00', '1.00', '1.00', '0.16 %'],
    ['kNN distance (packet)', '1.00', '1.00', '1.00', '1.00', '1.00', '0.65 %'],
    ['Envelope (victim only)', '1.00', '1.00', '1.00', '0.00', '1.00', '0.33 %'],
    ['Isolation Forest (packet)', '0.01', '0.00', '0.00', '0.00', '0.00', '0.25 %'],
    ['HGB, class seen (packet)', '1.00', '1.00', '1.00', '1.00', '1.00', '0.00 %'],
    ['HGB, class held out (packet)', '1.00', '1.00', '1.00', '0.00', '0.00', '0.00 %']];
  s.addTable(rows, tableOpts([3.1, 0.75, 0.75, 0.75, 0.75, 0.75, 1.05], 4.55, 1.5));
  s.addText('5 s windows, leave-one-repeat-out, 1,224 benign windows. In a two-node benign network almost any third source leaves the envelope, so it largely encodes provisioning. Open-set: 0 % on held-out c2 and c3.', { x: 4.55, y: 5.0, w: 8.28, h: 1.7, fontFace: 'Calibri', fontSize: 13, italic: true, color: C.accent5, isTextBox: true, margin: 0, valign: 'top' });
  s.addNotes('Victim-only features flagged 24/24 CPU-stress windows through the same path-delay shift the flood causes; packet features raised 0/118 false flags on the stress trial.');
}

// 14 AI layer
{
  const s = content('AI layer with conformal abstention', 'Results');
  stat(s, 0.5, 1.45, 3.0, '3 / 5', 'pre-registered AI hypotheses passed / failed');
  card(s, 3.9, 1.45, 4.35, 2.55, 'Passed', 'Hardware transfer with commissioning: 0/263 false ATTACK (95 % CI [0, 1.44 %]), 31.2 % UNKNOWN; rules v3/v4 raised 263/263.\nTIMESAFE transfer: recall 0.94 (141/150) as trained, but 46/47 benign windows abstained; 0/150 after commissioning, so not counted as transfer.\nAI rule repair removed 328/340 v3 false ATTACKs, 0/96 attacks changed.', { bs: 13, hc: C.accent3 });
  card(s, 8.48, 1.45, 4.35, 2.55, 'Failed or fragile', 'With abstention (α = 0.05) software balanced accuracy fell from 1.000 to 0.764.\nHeld-out benign B7 called ATTACK in 12/12 runs.\nM-TF seeds disagree on 65 % of hardware segments; 9 attack segments per class.', { bs: 13, hc: C.accent4 });
  bullets(s, ['Session 2, M-GBT after 15 min commissioning: 0 false ATTACK, 39 % benign UNKNOWN (27 % / 23 % with 2 h / 6 h more); flags a1, a2; abstains on a3, c2, c3, never answers BENIGN', 'M-TF after commissioning: all 5 classes flagged at 2.2 % benign ATTACK, 73.2 % UNKNOWN, 24.6 % BENIGN; not yet reliable', 'Correction found: the 5 M-GBT and M-ID "seeds" are bit-identical, i.e. single models'], 0.5, 4.3, 12.3, 2.5, 14);
  s.addNotes('Abstention turns many failures on unseen classes into UNKNOWN instead of a wrong answer, at the price of a high UNKNOWN rate that only commissioning on the target network reduces.');
}

// 15 Hardware recovery protocol
{
  const s = content('Hardware recovery trials: protocol', 'Results');
  card(s, 0.5, 1.45, 6.0, 2.55, 'Design (hashed before the first trial)', 'Every trial 600 s, event at 300 s, healer acting (ON) or only logging what it would do (OFF). Healer = rule v5 on PC3, 6 s window, 1 s period, 2-of-3, generic-XDP isolation.', { bs: 15 });
  card(s, 6.83, 1.45, 6.0, 2.55, 'Two runs, 43 trials', 'Run 1 (14 Dec): planned and unplanned failover, 15 s cable pull; PC4 provisioned standby; 3 trials per arm.\nRun 2 (15 Dec): forged Sync, rogue GM (3 per arm), flood and whole-second (3 ON, 1 OFF), 3 no-attack controls, 2 CPU-stress trials.', { bs: 14 });
  const rows = [[H('Gate (before any trial)'), H('Result')],
    ['G1 XDP on PC3 blocks PC4 Delay_Req', '16.1/s → 0/s → back on detach'],
    ['G1b standby behaviour', 'PC3 on standby about 2 s after GM stop, back after restart'],
    ['G2 10 min observe, no trial', '622 evaluations, no isolation'],
    ['G3 lead-in quality', 'median |θ| 17.0 µs, no sample above 1 ms']];
  s.addTable(rows, tableOpts([5.0, 7.33], 0.5, 4.3));
  s.addNotes('Injected condition verified on the wire for Run 2: 1,914 forged Sync and Follow_Up pairs (a1), 956-957 Announce with priority1 = 1 (a2), 192,825-193,099 Delay_Req (a3), 480 forged Announce from the real GM MAC (c3); none in benign trials. Run 1 has no capture: the replacement capture PC was started on the wrong interface.');
}

// 16 Hardware recovery results
{
  const s = content('Hardware recovery: unhealthy time, healer ON vs OFF', 'Results');
  const w = 5.2; s.addImage({ path: 'fig_hw_recovery.png', x: 0.5, y: 1.35, w, h: w * 840 / 1035, altText: 'Unhealthy time per trial, healer ON vs OFF' });
  stat(s, 6.2, 1.4, 3.3, '1.1-4.4 s', 'ON, forged Sync and rogue GM; OFF 121-124 s (3 trials per arm)');
  stat(s, 9.75, 1.4, 3.1, 'p = 0.05', 'exact one-sided, the smallest attainable with 3 vs 3; no Bonferroni', C.accent2);
  bullets(s, ['Attacker MAC isolated in 9/9 ON trials of a1, a2, a3; never a provisioned source', 'Flood: isolated 3/3, first test of D4 on new data; single OFF trial had a 16 s FAULTY after a transmit-timestamp timeout, not attributable with n = 1', 'Whole-second: escalated 3/3 without action (real GM MAC); the loop cannot help', '23 benign trials: no action in either arm; 12 failovers escalated as UNKNOWN, BMCA moved to the standby itself'], 6.2, 3.35, 6.63, 3.5, 14);
  s.addNotes('Unhealthy = |offset| > 1 ms, not SLAVE, or GM not provisioned, from PC3 pmc at about 1 Hz. The 1 ms threshold is our choice from measured benign behaviour (max 135 µs over 37,608 overnight samples), not a standard limit. Isolation does not prevent the first hit: forged Sync still reached 0.38-0.62 s in two of three ON trials.');
}

// 17 Reaction time and exposed gaps
{
  const s = content('Reaction time and what the trials exposed', 'Results');
  stat(s, 0.5, 1.45, 3.9, '1.0-2.0 s', 'first attacker frame at PC3 → isolation decision (PC3 clock only)');
  stat(s, 4.7, 1.45, 3.9, '20-29 ms', 'decision → XDP attached (a1, a2); 100-157 ms for the flood');
  stat(s, 8.9, 1.45, 3.9, '8 / 8', 'OFF attack trials raised the same alarm 1.1-2.1 s after the mark', C.accent3);
  card(s, 0.5, 3.6, 12.33, 3.1, 'Gaps the trials exposed', '• Verification accepted the client 0.1-0.7 s after isolation, in 4 of 9 cases while still UNCALIBRATED: it confirms parent and GM, not servo lock.\n• After the filter is attached the healer no longer sees the attacker, so it cannot tell when the attack ends; there is no automatic release.\n• Rollback was never triggered on hardware.\n• Host clocks were not synchronized, so no cross-machine latency is claimed.', { bs: 15, hc: C.accent4 });
  s.addNotes('Isolation follows exactly one evaluation after the first alarm because of the 2-of-3 rule at a 1 s period; this step is configured, not emergent.');
}

// 18 Secondary AI re-test
{
  const s = content('Secondary AI re-test on the Run 2 captures', 'Results');
  const rows = [[H('Segments (Run 2)'), H('v4'), H('M-TF 3-of-5'), H('v4 OR M-TF'), H('M-GBT')],
    ['60 attack (a1, a2, a3, c3)', 'a1, a2, c3 all; flood none', '60/60', '60/60', 'a1, a2; abstains on a3, c3'],
    ['210 benign', '0 ATTACK', '0 ATTACK', '0/210 (upper bound 1.8 %)', '6/28 CPU-stress ATTACK']];
  s.addTable(rows, tableOpts([2.9, 2.5, 2.0, 2.6, 2.33], 0.5, 1.5));
  bullets(s, ['Pre-registered before the trials; models commissioned on the run\'s own first 15 min, α = 0.05', 'All 28 frozen inputs matched their hashes; 8 Dec outputs reproduced byte for byte first', 'M-TF seeds still disagree: all five agree on only 32 % of segments; three seeds abstain on 95-100 % of benign segments', 'M-GBT\'s 6 false ATTACKs fall inside the CPU-stress windows, a benign look-alike', 'Same attacker and tools as the development data: a re-test, not an open-set test; Run 1 not scorable (no capture)'], 0.5, 3.6, 12.3, 3.2, 15);
  s.addNotes('The fusion result is the strongest AI number on hardware so far, but it rests on one run with the attack tools the models were checked against before.');
}

// 19 Conclusion
pres.addSection({ title: 'Closing' });
{
  const s = content('Conclusion and challenges', 'Closing');
  card(s, 0.5, 1.45, 6.0, 5.25, 'What we showed', '• A frozen, standards-grounded rule separates attacks from benign look-alikes with explicit UNKNOWN: macro sensitivity 0.990 on 168 software runs.\n• Recovery against matched controls in software: 38.5-39.0 s of 40 s unhealthy without action vs a median of 2.0-2.5 s with the loop.\n• On hardware, v4 detected 4 of 5 attack classes with no false alarm over 11.5 h; the healer cut unhealthy time from 121-124 s to 1.1-4.4 s for forged Sync and rogue GM, took no action in 23 benign trials, and escalated the attack it cannot repair.', { bs: 14 });
  card(s, 6.83, 1.45, 6.0, 5.25, 'Challenges we met', '• An early ML pipeline\'s results were withdrawn (test sessions duplicated training files). This led to pre-registration and hash-freezing.\n• A silenced script failure copied one capture into twelve replicate folders; a congestion scenario injected nothing (no netem). Found by audit, re-run.\n• Hardware: GM NIC clock unusable for HW timestamps, unsynchronized host clocks, GM clock ~615 ppm fast, mixed Ubuntu releases.\n• Run 1 capture lost (wrong interface); two Run 2 archives truncated and recovered.', { bs: 14, hc: C.accent2 });
  s.addNotes('The common thread is honest measurement: frozen rules, matched controls, and reporting failures such as H3, the missed flood and the attack the healer cannot fix.');
}

// 20 Limitations and relation to other defences
{
  const s = content('Limitations and relation to other defences', 'Closing');
  card(s, 0.5, 1.45, 6.0, 5.25, 'Limitations', '• Small samples: 3 trials per arm for two attacks, 1 control trial for flood and whole-second, one run per condition, one attacker host.\n• GM with software timestamps: G.8271.1 time error not measured; the 1 ms health threshold is our choice.\n• No O-DU, O-RU, radio or UE; no boundary clock on hardware.\n• Healer cannot repair attacks from a provisioned address; no automatic release.\n• No digital twin rehearsed actions.', { bs: 14 });
  card(s, 6.83, 1.45, 6.0, 5.25, 'No head-to-head benchmark', '• Not run on our testbeds: TIMESAFE monitor, PTPsec, PRTESLA-C, Moussa et al. No claim of being better.\n• They answer different questions: authentication prevents injection; redundant paths target delay attacks we cannot resolve below about 100 µs; learned monitors are evaluated on trained attack types.\n• Our addition: ATTACK / BENIGN / UNKNOWN under ambiguity, with control-matched evidence of when acting helps, harms or does nothing.', { bs: 14, hc: C.accent2 });
  s.addNotes('Next steps named in the paper: more repeats and a second attacker host, an authenticated-PTP baseline, a hardware-timestamped GM, and a radio unit in the loop.');
}

// 21 References
{
  const s = content('References', 'Closing');
  const refs = ['[1] ETSI TS 103 859 V12.0.1, O-RAN Fronthaul CUS-plane specification, 2024', '[2] IEEE Std 1588-2019, Precision Clock Synchronization Protocol', '[3] ITU-T G.8275.1, PTP telecom profile, full timing support, Feb 2026', '[4] ITU-T G.8271.1, Network limits for time synchronization, 2022', '[5] ETSI TR 104 106 V3.0.0, O-RAN Security Threat Modeling, 2025', '[6] T. Mizrahi, RFC 7384, Security Requirements of Time Protocols, 2014', '[7] J. Groen et al., TIMESAFE, ACM Trans. Privacy and Security, 2025', '[8] Y. Zhang et al., Tick-Tock on the Open Fronthaul, arXiv:2609.22525, 2026', '[9] A. Finkenzeller et al., PTPsec, IEEE INFOCOM 2024', '[10] E. Shereen, G. Dán, TSA detectors against PMUs, IEEE JSAC, 2020', '[11] O. Cabana et al., Stealthy PTP delay attack mitigation, IEEE PESGM 2026', '[12] B. Moussa, M. Debbabi, C. Assi, PTP delay attack detection and mitigation, IEEE Trans. Smart Grid, 2018', '[13] R. C. Borges Hink et al., ML for power system disturbance and cyber-attack discrimination, ISRCS 2014', '[14] M. S. Aljumaily et al., Attribution in oilfield digital twins, arXiv:2609.31973, 2026', '[15] A. N. Angelopoulos, S. Bates, Conformal Prediction, FnT ML, 2023'];
  s.addText(refs.map((t, i) => ({ text: t, options: { breakLine: i < refs.length - 1 } })), { x: 0.5, y: 1.4, w: 12.3, h: 5.4, fontFace: 'Calibri', fontSize: 13, color: C.text1, valign: 'top', isTextBox: true, paraSpaceAfter: 2 });
  s.addNotes('Same 15 references as the IEEE draft v2, in the same order.');
}

(async () => {
  const f = 'PRISM_SPlane_Final_Review_v11.pptx';
  await pres.writeFile({ fileName: f });
  await applyTheme(f, THEME);
  console.log('slides', n);
})();
