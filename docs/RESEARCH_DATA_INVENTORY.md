# Research data inventory

| Dataset | Provider and frequency | Coverage | Rows | Missing cells | Columns | Bytes | Research status |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| `ds_9f1fbdd3cb0e` | Yahoo Finance via yfinance, daily | 2005-01-03 to 2026-11-10 | 5,499 | 2,038 | 16 adjusted closes | 605,836 | Phase 1 pinned research source |
| Bundled sample | Yahoo adjusted-close demonstration, monthly | 2022-01-31 to 2023-12-29 | 24 | 0 | 16 adjusted closes | 2,391 | Application demonstration only |
| `ds_614c736c0d03` | FRED, daily application cache | 2005-01-03 to 2026-11-12 | 5,715 | 4,921 | 2 derived column names | 63,683 | Descriptive factors only |
| Yahoo audit retrieval | Yahoo Finance via yfinance, daily | 2007-04-11 to 2026-11-10 | 4,929 | 0 | 144 bar/action columns | 2,722,257 | Separate vendor retrieval, outside frozen snapshot |

## ETF coverage

Counts apply to the pinned daily cache. Every symbol ends on 2026-11-10. The inception date describes the fund and the first close describes the cache.

| ETF | Exposure | Inception | First cached close | Observed closes | Missing cells |
| --- | --- | --- | --- | ---: | ---: |
| SPY | US large-cap equity | 1993-01-22 | 2005-01-03 | 5,499 | 0 |
| QQQ | Nasdaq-100 equity | 1999-03-10 | 2005-01-03 | 5,499 | 0 |
| IWM | US small-cap equity | 2000-05-22 | 2005-01-03 | 5,499 | 0 |
| EFA | Developed international equity | 2001-08-14 | 2005-01-03 | 5,499 | 0 |
| EEM | Emerging-market equity | 2003-04-07 | 2005-01-03 | 5,499 | 0 |
| TLT | Long US Treasuries | 2002-07-22 | 2005-01-03 | 5,499 | 0 |
| IEF | Intermediate US Treasuries | 2002-07-22 | 2005-01-03 | 5,499 | 0 |
| SHY | Short US Treasuries | 2002-07-22 | 2005-01-03 | 5,499 | 0 |
| LQD | Investment-grade corporate bonds | 2002-07-22 | 2005-01-03 | 5,499 | 0 |
| HYG | High-yield corporate bonds | 2007-04-04 | 2007-04-11 | 4,929 | 570 |
| GLD | Gold | 2004-11-18 | 2005-01-03 | 5,499 | 0 |
| SLV | Silver | 2006-04-21 | 2006-04-28 | 5,167 | 332 |
| USO | Oil futures fund | 2006-04-10 | 2006-04-10 | 5,180 | 319 |
| DBC | Commodity futures fund | 2006-02-03 | 2006-02-06 | 5,224 | 275 |
| VNQ | US real estate equity | 2004-09-23 | 2005-01-03 | 5,499 | 0 |
| UUP | US dollar futures fund | 2007-02-20 | 2007-03-01 | 4,957 | 542 |

Fund metadata sources include the issuer catalogs and USO regulatory filing. [BlackRock](https://www.ishares.com/us/literature/brochure/ishares-product-list-en-us.pdf), [State Street SPY](https://www.ssga.com/us/en/institutional/etfs/state-street-spdr-sp-500-etf-trust-spy), [State Street GLD](https://www.ssga.com/us/en/institutional/etfs/spdr-gold-shares-gld), [Invesco QQQ](https://www.invesco.com/us/en/financial-products/etfs/invesco-qqq-trust-series-1.html), [Invesco DBC](https://www.invesco.com/us/en/financial-products/etfs/invesco-db-commodity-index-tracking-fund.html), [Invesco UUP](https://www.invesco.com/us/en/financial-products/etfs/invesco-db-us-dollar-index-bullish-fund.html), [Vanguard](https://investor.vanguard.com/investment-products/list/etfs?filters=open&riskfilter=4), [SEC USO filing](https://www.sec.gov/Archives/edgar/data/1327068/000141057825000228/uso-20241231x10k.htm).

The FRED cache contains `yield_curve_slope` (T10Y2Y, 5,715 values from 2005-01-03) and `credit_spread` (BAMLH0A0HYM2, 794 values from 2023-11-14). The series are daily percentage-point measures. The application cache contains its own alignment and may include carried marks. DGS10, DGS2, VIXCLS, FEDFUNDS, CPIAUCSL, UNRATE, INDPRO and an investment-grade spread remain candidates outside the approved inputs. No additional series or ALFRED vintages were acquired. [FRED T10Y2Y](https://fred.stlouisfed.org/series/T10Y2Y), [FRED BAMLH0A0HYM2](https://fred.stlouisfed.org/series/BAMLH0A0HYM2).
