# Milestone 4 Phase 4 · Benchmark portfolio strategies

Source revision 7da3cd532eebfe633b49ceea3582b8fba49fc7b3 on milestone-4-phase-4 builds on Phase 3 merge 02ceb2d. The [implementation](BENCHMARK_IMPLEMENTATION.md) and [verification record](BENCHMARK_VALIDATION.md) cover the typed registry, solver contracts, accounting and tests.

## Provisional gross validation results

The frozen primary panel covers 1,008 XNYS sessions from 2018-01-02 to 2021-12-31. Monthly restoring trades start from one unit of cash. D–F use 252-session rolling estimates. EB is a separate two-asset context. Annualized volatility is the sample standard deviation of daily simple returns times √252. Drawdown is the minimum wealth relative to its running peak minus one. Cumulative half-L1 turnover includes the opening cash leg. Returns omit transaction costs.

| Arm | Ending NAV | Gross return | Annualized volatility | Max drawdown | Turnover |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 1.4664 | 46.64% | 11.11% | -19.95% | 1.666 |
| B | 1.4683 | 46.83% | 11.27% | -19.94% | 1.668 |
| C | 1.2668 | 26.68% | 4.69% | -9.23% | 1.343 |
| D | 1.1810 | 18.10% | 4.74% | -10.13% | 2.877 |
| E | 1.1795 | 17.95% | 4.71% | -10.07% | 2.735 |
| F | 1.2433 | 24.33% | 5.68% | -11.18% | 1.821 |
| EB | 1.5988 | 59.88% | 11.40% | -18.66% | 1.553 |

Every arm had 49 successful signals including the prior training close and terminal signal, 48 fills, and 1,007 usable daily intervals. There were zero failed decisions, delayed or cancelled orders, missing marks, constraint violations and fallback events. A–F shared all 1,007 opportunities. The terminal signal generated no purchase. The separate EB series does not enter the paired sample.

## Local timing and memory

| Arm | Decisions ms | Covariance ms | Optimization ms | Replay s | Peak MiB | Matrix hits/misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0.66 | 0.00 | 0.00 | 0.867 | 291.2 | 0/147 |
| B | 0.95 | 0.00 | 0.00 | 0.798 | 305.4 | 0/147 |
| C | 4.45 | 0.98 | 2.65 | 0.839 | 305.4 | 0/148 |
| D | 163.93 | 43.87 | 103.50 | 1.017 | 305.4 | 0/196 |
| E | 193.77 | 85.61 | 92.18 | 1.034 | 323.8 | 0/196 |
| F | 1191.47 | 74.68 | 1098.56 | 2.080 | 325.9 | 0/196 |
| EB | 0.54 | 0.00 | 0.00 | 0.632 | 325.9 | 0/147 |

The three millisecond columns are cumulative across decisions. The first includes the next two. Replay time includes decision reads and accounting after reader construction. Peak RSS is the cumulative process high-water mark in row order. Cache counts are changes in the shared matrix cache, including inputs. Its bounded capacity gave no hits on this sequential pass. C estimates once. E includes shrinkage intensity extraction. These are single local measurements with warm shared dependencies and variable load.

These descriptive observations do not establish superiority. The primary comparison remains R3 minus E on paired net Sharpe. Validation cannot provide fresh confirmatory evidence. The prior visibility of the 2022–2026 quarantine, revised adjusted closes, unavailable original release times and vintages, and ETF selection and survivorship bias constrain inference.

## Local experiment identifiers

- A · 4997fac1-7326-4b26-8135-f885eb3819c7
- B · 2eb87532-91bc-43df-bfc1-59347fb97e2b
- C · a2bacc93-75d9-4d30-ad1f-b278f65f6339
- D · 7a1b1cc0-6b5a-49a7-b432-e3a882d96fb8
- E · 5a4c0d1a-a4da-4bc8-8db6-29fbf44d05b3
- F · 18072a4c-6ec2-4e94-9d6b-38f0ccea4aa2
- EB · f6744c41-af1d-46dc-9ee4-b375b998d3ca
