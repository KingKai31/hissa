# Valuation backtest (synthetic(seed=0), 2600 comps)

## Temporal split (train oldest 70%, test newest 30%)

| Method | Answered | Abstain rate | P10 breach (target .10) | P10-P90 coverage (target .80) | Overestimate >20% | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|
| Band (P10) | 727 | 0.069 | 0.105 | 0.765 | 0.242 | 0.677 |
| Guidance alone (same cases) | - | 0.000 | 0.293 | - | 0.133 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.294 | - | 0.138 | 0.000 |

Grades: {'A': 53, 'B': 365, 'C': 309}; n=781

## Leave-one-village-out

| Method | Answered | Abstain rate | P10 breach (target .10) | P10-P90 coverage (target .80) | Overestimate >20% | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|
| Band (P10) | 634 | 0.755 | 0.101 | 0.763 | 0.270 | 0.840 |
| Guidance alone (same cases) | - | 0.000 | 0.254 | - | 0.129 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.319 | - | 0.159 | 0.000 |

Grades: {'A': 0, 'B': 0, 'C': 634}; n=2592
