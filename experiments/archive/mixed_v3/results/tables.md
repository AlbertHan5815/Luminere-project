# Generated experiment tables

Source: `experiments/results/summary.json`. Do not edit by hand.

## Table A. Paired C0 versus C3 (designed accounting)

| Measure | C0 mean | C3 mean | Median difference (C3 − C0) | 95% bootstrap CI | Wilcoxon *p* | Rank-biserial |
|---|---:|---:|---:|---:|---:|---:|
| Tokens kept | 111,652.0 | 0 | -101,910.0 | [-126,815.0, -93,725.0] | 2e-06 | -1.000 |
| Tool calls | 52.450 | 0 | -51.500 | [-58.000, -47.000] | 2e-06 | -1.000 |
| Irrelevant fetches | 2.150 | 0 | -2.000 | [-2.000, -2.000] | 2e-06 | -1.000 |
| Stale fetches | 5.200 | 0 | -5.000 | [-6.000, -4.000] | 2e-06 | -1.000 |
| Banned fetches | 1.500 | 0 | -2.000 | [-2.500, 0] | 0.000488 | -1.000 |
| Needed-evidence recall | 1.000 | 0 | -1.000 | [-1.000, -1.000] | 2e-06 | -1.000 |
| Share of rounds answerable | 1.000 | 0.121 | -0.9091 | [-0.9307, -0.8842] | 2e-06 | -1.000 |
| Mean context tokens | 64,457.6 | 3,410.0 | -60,488.3 | [-72,455.5, -54,423.4] | 2e-06 | -1.000 |
| Mean stale tokens in context | 4,018.1 | 0 | -3,940.9 | [-4,853.6, -2,277.4] | 2e-06 | -1.000 |
| Modeled response time (ms) | 10,993.3 | 2,766.6 | -8,179.4 | [-9,834.1, -7,238.3] | 2e-06 | -1.000 |
| Modeled billed input tokens | 1,406,222.1 | 74,371.6 | -1,300,710.0 | [-1,557,775.0, -1,197,315.0] | 2e-06 | -1.000 |
| Modeled cost (USD) | 4.278 | 0.282 | -3.902 | [-4.673, -3.592] | 2e-06 | -1.000 |

## Table B. Paired C0 versus C3 (deployed accounting)

| Measure | C0 mean | C3 mean | Median difference (C3 − C0) | 95% bootstrap CI | Wilcoxon *p* | Rank-biserial |
|---|---:|---:|---:|---:|---:|---:|
| Tokens kept | 111,652.0 | 0 | -101,910.0 | [-126,815.0, -93,725.0] | 2e-06 | -1.000 |
| Tool calls | 52.450 | 0 | -51.500 | [-58.000, -47.000] | 2e-06 | -1.000 |
| Irrelevant fetches | 2.150 | 0 | -2.000 | [-2.000, -2.000] | 2e-06 | -1.000 |
| Stale fetches | 5.200 | 0 | -5.000 | [-6.000, -4.000] | 2e-06 | -1.000 |
| Banned fetches | 1.500 | 0 | -2.000 | [-2.500, 0] | 0.000488 | -1.000 |
| Needed-evidence recall | 1.000 | 0 | -1.000 | [-1.000, -1.000] | 2e-06 | -1.000 |
| Share of rounds answerable | 1.000 | 0.121 | -0.9091 | [-0.9307, -0.8842] | 2e-06 | -1.000 |
| Mean context tokens | 64,457.6 | 11,005.1 | -53,814.2 | [-64,236.7, -47,521.6] | 2e-06 | -1.000 |
| Mean stale tokens in context | 4,018.1 | 0 | -3,940.9 | [-4,853.6, -2,277.4] | 2e-06 | -1.000 |
| Modeled response time (ms) | 10,993.3 | 3,992.4 | -7,063.0 | [-8,358.7, -6,188.6] | 2e-06 | -1.000 |
| Modeled billed input tokens | 1,406,222.1 | 240,122.5 | -1,157,092.5 | [-1,380,229.5, -1,045,476.0] | 2e-06 | -1.000 |
| Modeled cost (USD) | 4.278 | 0.7792 | -3.471 | [-4.141, -3.136] | 2e-06 | -1.000 |

## Table C. C3 decision by gold label

| Gold label | Keep | Skip | Block | Total |
|---|---:|---:|---:|---:|
| needed | 0 | 239 | 318 | 557 |
| useful | 0 | 185 | 130 | 315 |
| irrelevant | 0 | 33 | 10 | 43 |
| stale | 0 | 32 | 72 | 104 |
| banned | 0 | 0 | 30 | 30 |

## Table D. Descriptive means by scenario (designed C3)

| Scenario | C0 tokens kept | C3 tokens kept | C0 needed recall | C3 needed recall | C0 response ms | C3 response ms |
|---|---:|---:|---:|---:|---:|---:|
| Coding | 149,428.0 | 0 | 1.000 | 0 | 12,802.9 | 2,788.2 |
| File editing | 104,558.0 | 0 | 1.000 | 0 | 10,266.6 | 2,776.2 |
| Daily quick ask | 99,892.0 | 0 | 1.000 | 0 | 11,031.7 | 2,739.5 |
| Student studying | 92,730.0 | 0 | 1.000 | 0 | 9,872.1 | 2,762.5 |

## Table E. C3 reject reasons

| Reason | All candidates | Needed candidates |
|---|---:|---:|
| too_long | 212 | 91 |
| below_tau | 277 | 148 |
| redundant | 0 | 0 |
| budget | 5 | 4 |
| blocked_keyword | 30 | 0 |
| abandoned | 525 | 314 |
| clarify | 0 | 0 |
| other | 0 | 0 |

Candidates scored: 1049. Keep/skip/block: {'skip': 489, 'block': 560}.

Shift detector: 47 true positives, 2 missed, 360 false positives out of 49 declared shifts.
