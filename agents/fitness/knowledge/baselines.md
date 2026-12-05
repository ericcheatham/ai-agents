# Baselines

<!-- Computed in code (tools/fitness/readiness.py), not by the agent. The thresholds below are the ones the code uses; change both together. -->

| Metric | Baseline | Alert if |
|--------|----------|----------|
| HRV (overnight) | 28-day median | < 85% of avg for 2+ days |
| Resting HR | 28-day median | > avg + 5 bpm for 2+ days |
| Sleep duration | 28-day median | < 6h for 3+ nights |
| Weekly load | 28-day total ÷ 4 | > 130% or < 70% of avg |
