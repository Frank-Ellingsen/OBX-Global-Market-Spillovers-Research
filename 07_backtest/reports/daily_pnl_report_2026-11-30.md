# OBX25 Daily Execution & P&L Audit Report
**Handelsdato:** `2026-11-30` | **Fiduciary Status:** `APPROVED_3X` | **Generert:** `16:30 CET`

---

### 1. Porteføljeoppsummering & Netto P&L
| Nøkkeltall | Verdi | Beskrivelse |
| :--- | ---: | :--- |
| **Start-kapital (NAV)** | `1,000,000.00 NOK` | Inngående kontant- og verdipapirsaldo |
| **Slutt-kapital (NAV)** | `1,002,835.99 NOK` | Utgående mark-to-market saldo kl. 16:25 CET |
| **Urealisert P&L** | `+3,309.29 NOK` | Netto kurseffekt på aktive OBX-posisjoner |
| **Realisert P&L** | `+0.00 NOK` | Gevinst/tap realisert ved eksekvering |
| **Transaksjonskostnader** | `-473.30 NOK` | Kurtasje & Euronext gebyrer (5.0 bps) |
| **Netto Daglig Resultat** | **`+2,835.99 NOK`** | **Netto alpha etter alle avgifter** |
| **Netto Avkastning** | **`+28.4 bps`** | **Relativ avkastning på porteføljen** |

---

### 2. Auksjonskvalitet, Mikrostruktur & FMSB (2026) Guardrails
* **Friction Gatekeeper Multipel:** `5.02x` (Krav: >= 3.00x)
* **Ordrer Sendt / Fylt:** `7/7` (`AtTheOpening`)
* **Gjennomsnittlig Auksjonsslippage:** `+2.4 bps`
* **FMSB Regler 1–5 (NAV/ADV/Collar/VIX/Never-Chase):** 100 % validert og håndhevet kl. 09:00:15 CET

---

### 3. Fiduciary Reconciled Order Blotter
| ticker   | direction   |   shares |   indicative_price |   limit_price |   fill_price |   slippage_bps | status   |
|:---------|:------------|---------:|-------------------:|--------------:|-------------:|---------------:|:---------|
| EQNR.OL  | BUY         |      398 |             380.76 |        381.9  |       380.85 |            2.4 | FILLED   |
| AKRBP.OL | BUY         |      426 |             311.2  |        312.14 |       311.27 |            2.4 | FILLED   |
| DNB.OL   | BUY         |      579 |             327.14 |        328.12 |       327.22 |            2.4 | FILLED   |
| KOG.OL   | BUY         |      397 |             357.1  |        358.18 |       357.19 |            2.4 | FILLED   |
| NHY.OL   | BUY         |     1702 |              66.77 |         66.97 |        66.79 |            2.4 | FILLED   |
| MOWI.OL  | BUY         |      538 |             228.52 |        229.2  |       228.57 |            2.4 | FILLED   |
| FRO.OL   | BUY         |      201 |             470.06 |        471.47 |       470.17 |            2.4 | FILLED   |

*Synkronisert til Excel (`G:\My Drive\OBX Global Market Spillovers Research\07_backtest\obx_portfolio_reconciliation.xlsx`), DuckDB (`G:\My Drive\OBX Global Market Spillovers Research\obx_spillovers.duckdb`) og Telegram iht. FMSB (2026).*
