# Valuation backtest

## Real data: NOT AVAILABLE (portals blocked; see docs/state/session-13.md)

## synthetic(seed=0) (2600 comps)

### Temporal split (train oldest 70%, test newest 30%)

| Method | Answered | Abstain rate | Sales below P10 (target .10) | P10-P90 coverage (target .80) | Overestimate >20% (P50) | Overestimate >20% (lender P10) | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|---|
| Band | 733 | 0.061 | 0.074 | 0.731 | 0.042 | 0.014 | 0.834 |
| Guidance alone (same cases) | - | 0.000 | 0.293 | - | 0.134 | 0.134 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.294 | - | 0.138 | 0.138 | 0.000 |

Grades: {'A': 93, 'B': 361, 'C': 279}; n=781

### Leave-one-village-out

| Method | Answered | Abstain rate | Sales below P10 (target .10) | P10-P90 coverage (target .80) | Overestimate >20% (P50) | Overestimate >20% (lender P10) | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|---|
| Band | 930 | 0.641 | 0.162 | 0.622 | 0.152 | 0.068 | 0.946 |
| Guidance alone (same cases) | - | 0.000 | 0.344 | - | 0.195 | 0.195 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.319 | - | 0.159 | 0.159 | 0.000 |

Grades: {'A': 0, 'B': 0, 'C': 930}; n=2592

## synthetic(seed=0) LEGACY rules (2600 comps)

### Temporal split (train oldest 70%, test newest 30%)

| Method | Answered | Abstain rate | Sales below P10 (target .10) | P10-P90 coverage (target .80) | Overestimate >20% (P50) | Overestimate >20% (lender P10) | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|---|
| Band | 727 | 0.069 | 0.105 | 0.765 | 0.235 | 0.025 | 0.688 |
| Guidance alone (same cases) | - | 0.000 | 0.293 | - | 0.133 | 0.133 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.294 | - | 0.138 | 0.138 | 0.000 |

Grades: {'A': 53, 'B': 365, 'C': 309}; n=781

### Leave-one-village-out

| Method | Answered | Abstain rate | Sales below P10 (target .10) | P10-P90 coverage (target .80) | Overestimate >20% (P50) | Overestimate >20% (lender P10) | Median band width (P90-P10)/P50 |
|---|---|---|---|---|---|---|---|
| Band | 634 | 0.755 | 0.101 | 0.763 | 0.267 | 0.041 | 0.844 |
| Guidance alone (same cases) | - | 0.000 | 0.254 | - | 0.129 | 0.129 | 0.000 |
| Guidance alone (all cases) | - | 0.000 | 0.319 | - | 0.159 | 0.159 | 0.000 |

Grades: {'A': 0, 'B': 0, 'C': 634}; n=2592
