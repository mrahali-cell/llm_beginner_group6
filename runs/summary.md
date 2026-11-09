| Strategy | Right / 30 (exact match, incl. second acceptable) | Exact only | Judge mean (1-5) | Right by judge | Cost per 1,000 calls | Median latency | p90 latency | Re-prompted | Gave up |
|---|---|---|---|---|---|---|---|---|---|
| zero_shot | 21/30 | 17/30 | 4.07 | 17/30 | $0.0919 | 1334 ms | 1668 ms | 0 | 0 |
| few_shot | 21/30 | 19/30 | 4.18 | 19/30 | $0.1592 | 1350 ms | 1737 ms | 0 | 0 |
| chain_of_thought | 18/30 | 14/30 | 3.81 | 14/30 | $0.1516 | 3471 ms | 4207 ms | 0 | 0 |

Pareto front (right answers, cost per 1,000, median latency): **zero_shot**

model `openai/gpt-4o-mini` · date `2026-11-09` · temperature `0` · test file `evals/test_cases.csv` (30 cases) · judge `anthropic/claude-haiku-5.5` · prices: `src/llm.PRICES`
