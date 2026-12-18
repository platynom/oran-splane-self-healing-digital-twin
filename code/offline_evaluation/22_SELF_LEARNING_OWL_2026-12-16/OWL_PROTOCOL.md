# Open-world self-learning (OWL) benchmark - recorded before running, 16 Dec 2026
Question: can an AI/ML pipeline that LEARNS from its own past episodes (no human-written rules) detect unseen attacks,
name them on later encounters, and cut its false alarms / escalations over time - and how does it compare with a rule
that only improves when an engineer edits it?

Stream (chronological, real capture order): 8 Dec (S2) lead-in, all trials, 11.5 h overnight; then 15 Dec (R2) lead-in and all trials.
Unit: 42 s segment (7 x 6 s windows, frozen builder). Lead-in segments are commissioning only, never scored.

Pipeline (all parameters fixed here):
 A  zero-day detector: frozen M-TF_ctx (trained on SOFTWARE data only -> every hardware attack is unseen), conformal,
    commissioned on that day's 15-min lead-in, alpha 0.05; segment ATTACK if >=3/5 seeds ATTACK, UNKNOWN if >=3/5 UNKNOWN.
 B  episodic memory + diagnosis: segment embedding = mean of its window feature vectors (61 core + 12 context), robust-scaled
    with the 8 Dec lead-in (median / IQR, IQR 0 -> 1). 1-nearest-neighbour over labelled memory. Known if distance <= tau,
    tau = 99th percentile of leave-one-out NN distances among BENIGN memory segments (recomputed when memory changes).
    Known -> output the memory label (attack class name => ATTACK + diagnosis; benign => BENIGN). Unknown -> output A.
 C  learning: every segment output as ATTACK or UNKNOWN is an episode presented for a label; the label is stored in memory
    right after the segment (online). Initial memory = lead-in segments labelled BENIGN.
    O1 analyst oracle: true label (attack class or benign). Cost = number of labels requested.
    O2 automatic outcome oracle (no human): ATTACK if the client was unhealthy during the segment (any pmc sample with
       |offset| > 110 us, port not SLAVE, or GM not provisioned), else BENIGN.
Baselines on the same stream: A alone (no learning); rule v4 frozen as of 8 Dec; "human-learning" rule = v4 on 8 Dec, v5 on 15 Dec.
Metrics: per attack class recall (first trial of the class vs later trials vs 15 Dec); diagnosis accuracy (O1);
benign false ATTACK; benign escalations (UNKNOWN); labels requested per hour over time.
