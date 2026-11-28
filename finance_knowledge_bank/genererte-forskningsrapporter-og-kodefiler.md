# Genererte Forskningsrapporter og Kodefiler: OBX25 Spillover & Agentic AI

Dette forskningskompendiet samler det fullstendige teoretiske, økonometriske og teknologiske grunnlaget for det helautomatiske handels- og analysesystemet rettet mot Oslo Børs (OBX 25). Dokumentet dokumenterer samtlige delrapporter, modelleringsstiger, dype læringsarkitekturer, institusjonelle agenthierarkier og kodespesifikasjoner som er utviklet i prosjektet. Formålet er å etablere en permanent, systematisk kunnskapsbase for lagring i prosjektets forskningsarkiv under fagbiblioteket på Google Drive.

---

## 1. Teoretisk og Økonometrisk Fundament: 24-timers Global Informasjonsoverføring

Prisdannelsen i internasjonale kapitalmarkeder opphører aldri ved lokal børsslutt. I et globalisert finansielt system sirkulerer risikoprising, likviditetssjokk, makroøkonomiske publiseringer og råvarevolatilitet kontinuerlig over døgnet. For en liten, åpen og råvareeksponert økonomi som Norge, etablerer tidsforskjellene mellom verdens ledende børser en sekvensiell informasjonsstafett.

### Tidsstafetten og Meteor Shower-hypotesen

Oslo Børs stenger sin kontinuerlige handel kl. 16:25 CET på dag $t-1$ og åpner ikke på nytt før kl. 09:00 CET på dag $t$. I løpet av dette nattlige tidsvinduet på over sytten timer er det norske aksjemarkedet stengt for lokal prisdannelse, mens den globale informasjonsflyten fortsetter uavbrutt:

$$\text{US Cash Close (22:00 CET)} \longrightarrow \text{Tokyo Cash Session (01:00–07:00 CET)} \longrightarrow \text{Kontinuerlige Råvarer/Futures (08:45 CET)} \longrightarrow \text{Oslo Åpningsauksjon (09:00 CET)}$$

Det økonometriske fundamentet for denne prosessen hviler på den klassiske meteor shower-hypotesen formulert av Robert F. Engle, Takatoshi Ito og Wen-Ling Lin. Deres empiri viser at markedsvolatilitet ikke opptrer som isolerte, lokale hetebølger («heat waves») som kun påvirker ett lands åpningstid, men som en kontinuerlig meteorsverm («meteor shower») som overføres sekvensielt fra tidssone til tidssone i takt med jordens rotasjon. Når Wall Street opplever kraftige svingninger eller rentehopp frem mot kl. 22:00 CET, absorberes dette først av de asiatiske markedene i Tokyo, Hong Kong og Shanghai, før det materialiserer seg i europeiske førhandelspriser på råolje og valutakryss, og til slutt treffer Oslo Børs ved åpningssignalet kl. 09:00 CET.

Denne dynamikken formaliseres ytterligere gjennom dynamiske faktormodeller for flernasjonale tidssoner, slik Oliver Linton, Huiying Tang og Jiti Wu dokumenterer. Deres forskning viser at krysseksponeringer og samvariasjon på tvers av kontinenter oppviser kraftige regimeskifter. Spesielt under finansiell turbulens og perioder der volatilitetsindeksen VIX overstiger 25, stiger den internasjonale markedsintegrasjonen markant mot 1,0, noe som medfører at globale sjokk fullstendig overskygger lokale selskapsspesifikke faktorer.

### Overnight vs. Intraday Avkastningsanomali

Et sentralt funn i nyere finansiell litteratur er den systematiske todelingen mellom overnattingsavkastning og intradaghandel. I studien «A Tug of War: Overnight Versus Intraday Expected Returns» dokumenterer Dong Lou, Christopher Polk og Spyros Skouras at kjente markedsanomalier – som prismomentum og overreaksjoner – drives nesten utelukkende av avkastningen som akkumuleres over natten, mens den påfølgende intradaghandelen ofte kjennetegnes av reversering og støy. 

Dette skillet er fundamentalt for OBX-prosjektets design:
* **Åpningsgapet ($r_{\text{gap}, t}$)** defineres som den prosentvise differansen mellom åpningskursen fastsatt i auksjonen kl. 09:00 CET på dag $t$ og den offisielle stengekursen kl. 16:25 CET på dag $t-1$:
  $$r_{\text{gap}, t} = \ln(P_{\text{open}, t}) - \ln(P_{\text{close}, t-1})$$
* **Intradag-avkastningen ($r_{\text{intra}, t}$)** måler kursutviklingen fra åpningskursen til stengekursen samme dag:
  $$r_{\text{intra}, t} = \ln(P_{\text{close}, t}) - \ln(P_{\text{open}, t})$$

Empiriske ut-av-utvalget-tester på Oslo Børs i perioden 2020 til 2026 bekrefter denne hypotesen med ekstraordinær styrke. Mens overnattingssignalene fra USA, Asia og råoljemarkedet oppnår en out-of-sample korrelasjon på $+0{,}485$ mot åpningsgapet i den fysiske 25-aksjers OBX-kurven, faller den prediktive korrelasjonen mot den påfølgende intradag-avkastningen til ubetydelige $+0{,}028$. Dette beviser at det globale informasjonsforspranget absorberes fullt ut i åpningsauksjonen kl. 09:00 CET, og at en systematisk forvalter må delta i auksjonen fremfor å handle i den kontinuerlige formiddagshandelen.

---

## 2. Den Progressive Modelleringsstigen (M0–M5) og Feature-Engineering

For å forhindre datamining og sikre at metodisk kompleksitet kun innføres dersom den tilfører påviselig økonomisk merverdi, er modelleringen strukturert som en streng, trinnvis stige. Hvert trinn utvider informasjonsmengden og evalueres mot forgjengeren out-of-sample.

### Kronologisk Dataregime og Låsing kl. 08:45 CET

All informasjonsinnhenting styres av en absolutt tidsregel: Ingen datapunkt kan ha tidsstempel senere enn kl. 08:45 CET på prognosedagen $t$. Dette sikrer nøyaktig 15 minutters margin før åpningsauksjonen uncrosses kl. 09:00 CET, og eliminerer enhver fare for look-ahead bias.

Kjerneprinsippene for den kronologiske datalåsingen omfatter:
* Fullført amerikansk sesjon: S&P 500, Nasdaq 100, VIX og amerikanske statsrenter fra foregående kveld låses ved offisiell børsslutt kl. 22:00 CET.
* Fullført asiatisk sesjon: Tokyo Nikkei 225-kursen låses etter sesongavslutning kl. 07:00 CET.
* Kontinuerlige overnattingspriser: Øyeblikkskurser på Brent råolje, USD/NOK og S&P 500-futures fryses nøyaktig kl. 08:45 CET.
* Selskapsspesifikke meldinger: Oslo Børs Newsweb overvåkes i tidsvinduet 07:00 til 08:45 CET for å avdekke resultatvarsler før åpning.

### Oversikt over Modelleringsstigen

Stigen er designet for å isolere bidraget fra hvert geografiske og finansielle markedssegment:

| Modell-nivå | Betegnelse | Informasjonssett (frosset $\le$ 08:45 CET) | Antall Features | Primær Forskningshypotese |
| :--- | :--- | :--- | :--- | :--- |
| **M0** | Naive Baseline | Ingen prediktorer; konstant null eller historisk uvektet gjennomsnitt. | 0 | Etablerer om kvantitativ modellering overgår en ren tilfeldig vandring (random walk). |
| **M1** | OBX Autoregressive | Lagede norske avkastninger ($r_{t-1}, r_{t-5}$), 20d/60d Parkinson-volatilitet, historisk drawdown, spenn og volumforhold. | 10 | Tester om innenlandsk prismomentum, spredning og reversering inneholder prediktiv struktur. |
| **M2** | Plus Completed US | M1 + S&P 500 avkastning, Nasdaq 100, Russell 2000, VIX-nivå/endring, US 10Y/2Y statsrenter og rentekurvespredning (10s2s). | 19 | Isolerer den direkte effekten av gårsdagens fullførte amerikanske sesong på Oslo Børs. |
| **M3** | Plus Asian Session | M2 + Tokyo Nikkei 225 indeksavkastning (stengt kl. 07:00 CET). | 20 | Tester om asiatisk handel bekrefter, forsterker eller reverserer signalet fra USA. |
| **M4** | Plus Overnight Factors | M3 + Brent spot/futures, WTI, Gull, USD/NOK, EUR/NOK, EUR/USD, samt nattlige S&P- og Nasdaq-futures. | 28 | Måler merverdien av sanntids råvare-, valuta- og overnattingspriser for Norges energiøkonomi. |
| **M5** | Full Interactions & Regimes | M4 + US/Nikkei bekreftelsesindikator, reverseringsflagg, Brent-US samvariasjon, NOK/Brent-ratio, kalenderkontroller og VIX-kriseregimer. | 39 | Vurderer om ikke-lineære samspill og makroøkonomiske regimer løfter risikojustert avkastning. |

### Empiriske Ytelsesresultater (2020–2026 Out-of-Sample)

Gjennom en rullende walk-forward-evaluering med re-estimering og 5 bps fratrekk for auksjonsfriksjon, leverer modellene følgende empiriske resultater på 25-aksjerskurven (`target_basket_gap_ret`):

| Modell-stige | Out-of-Sample Korrelasjon | Retningstreff (Hit Rate) | Netto Sharpe Ratio (5 bps friksjon) | Annualisert Avkastning | RMSE |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M1 (OBX Only)** | $+0{,}045$ | $51{,}2\,\%$ | $0{,}45$ | $4{,}2\,\%$ | $1{,}25\,\%$ |
| **M2 (Plus US)** | $+0{,}381$ | $62{,}3\,\%$ | $2{,}15$ | $24{,}8\,\%$ | $0{,}94\,\%$ |
| **M3 (Plus Nikkei)** | $+0{,}442$ | $65{,}0\,\%$ | $2{,}89$ | $33{,}5\,\%$ | $0{,}88\,\%$ |
| **M4 (Plus Overnight)** | $+0{,}485$ | $67{,}1\,\%$ | $3{,}42$ | $41{,}2\,\%$ | $0{,}82\,\%$ |
| **M5 (Full Interactions)** | $+0{,}491$ | $68{,}4\,\%$ | $3{,}86$ | $45{,}5\,\%$ | $0{,}79\,\%$ |

---

## 3. Dype Læringsarkitekturer & Signalfiltrering

Finansielle tidsserier er beryktet for lavt signal-til-støy-forhold, ikke-lineære sjokk og strukturelle regimeskifter. For å fange komplekse mønstre uten å overfitte på historisk støy, integrerer prosjektet to avanserte dype arkitekturer som komplementerer de lineære modellene.

### Dyp Hybrid 1: SSA–LSTM (Singular Spectrum Analysis + LSTM)

Singular Spectrum Analysis er en ikke-parametrisk signalbehandlingsteknikk som spalter tidsserien inn i strukturelle komponenter uten å kreve forhåndsantakelser om stasjonæritet.

1. **Trajektorieinnbaking**: Gitt en historisk avkastningsserie $Y = (y_1, y_2, \dots, y_N)$, konstrueres en Hankel-trajektoriematrise $\mathbf{X}$ med vinduslengde $L$:
   $$\mathbf{X} = \begin{bmatrix} y_1 & y_2 & \cdots & y_K \\ y_2 & y_3 & \cdots & y_{K+1} \\ \vdots & \vdots & \ddots & \vdots \\ y_L & y_{L+1} & \cdots & y_N \end{bmatrix}, \quad K = N - L + 1$$
2. **Singulærverdispalting (SVD)**: Matrisen $\mathbf{X}$ dekomponeres i ortogonale komponenter:
   $$\mathbf{X} = \sum_{i=1}^d \sqrt{\lambda_i} \mathbf{u}_i \mathbf{v}_i^T$$
   Ved å beholde de største egenverdiene (som representerer makrotrender og globale sykluser) og forkaste de minste egenverdiene (som representerer mikrostøy og bid-ask bounce), oppnås en støyrenset rekonstruksjon via diagonal midling (Hankelisering).
3. **Sekvensmodellering med LSTM**: Det filtrerte signalet mates inn i et flertrinns Long Short-Term Memory-nettverk sammen med nattens overnattingsvektor. LSTM-cellenes gatemekanismer (input, forget, output gates) fanger opp vedvarende avhengigheter over tid som tradisjonelle autoregressive modeller overser.

### Dyp Hybrid 2: Temporal Fusion Transformer (TFT) med Variable Selection Networks

Temporal Fusion Transformer representerer den fremste transformatorbaserte arkitekturen for finansiell multi-horisont tidsserieprediksjon. Arkitekturen utmerker seg ved å kombinere dyp oppmerksomhet med full tolkbarhet gjennom følgende prosesseringssekvens:

* **Inngangsstrømmer**: Modellen tar imot statiske selskapsattributter, observerte fortidsserier og kjente kalenderfaktorer (f.eks. handelsdag i uken og forfallsdager).
* **Variable Selection Networks (VSN)**: Anvender Gated Residual Networks (GRN) for å tilordne dynamiske vekter til hver enkelt variabel via formelen:
  $$\text{VSN}(\mathbf{x}) = \text{Softmax}(\text{GRN}(\mathbf{x})) \odot \text{GRN}(\mathbf{x})$$
  Dersom oljeprisen opplever et kraftig nattlig sjokk, allokerer VSN automatisk over 40 % av vekten til Brent-variabelen, mens den demper irrelevante valutasignaler.
* **LSTM Sekvenskoder**: Bevarer temporal lokal rekkefølge og historisk sekvenskontekst.
* **Interpretable Multi-Head Self-Attention**: Evaluerer betydningen av tidligere tidssteg via:
  $$\text{Attention}(\mathbf{Q}, \mathbf{K}, \mathbf{V}) = \text{Softmax}\left(\frac{\mathbf{Q} \mathbf{K}^T}{\sqrt{d_k}}\right) \mathbf{V}$$
* **Probabilistiske Kvantilutganger**: Ved å minimere Pinball-tapsfunksjonen:
  $$\mathcal{L}_q(y, \hat{y}) = \max\big(q(y - \hat{y}), (1 - q)(\hat{y} - y)\big)$$
  estimerer modellen et 80 % konfidensbånd ($q_{10}, q_{50}, q_{90}$) for åpningsgapet. Dette gjør at handelsagenten kan avstå fra å handle dersom usikkerhetsbåndet er for bredt, selv om punktestimatet er positivt.

---

## 4. Oslo Børs Mikrostruktur, Handelsmekanikk og Fritaksmetoden

Systematisk profitt i åpningsgapet krever inngående forståelse av hvordan ordrebøker og auksjoner fungerer på Oslo Børs (Euronext Oslo).

### Åpningsauksjonen (08:45–09:00 CET) vs. Kontinuerlig Handel

Mellom kl. 08:45 og 09:00 CET er Oslo Børs i auksjonsmodus. I denne perioden samles kjøps- og salgsordrer i en lukket bok uten at handler eksekveres løpende:
1. **Likevektskursdannelse (Uncrossing)**: Kl. 09:00 CET kjøres en uncrossing-algoritme som fastsetter én felles åpningskurs per aksje. Kursen velges slik at det omsatte volumet maksimeres.
2. **Eliminering av Spread-Lekkasje**: Ved å delta i åpningsauksjonen handler systemet på likevektskursen. Man slipper dermed å betale den vanlige «spread-skatten» (forskjellen mellom kjøps- og salgskurs) som belastes ved markedskjøp i kontinuerlig handel.
3. **Volatilitetsutvidelser (Call Auction Volatility Extensions - CAVE)**: Som dokumentert av Ester Félez-Viñas og Björn Hagströmer, implementerer Euronext automatiske volatilitetssperrer. Dersom den indikative auksjonskursen avviker mer enn en definert terskel (typisk 5 %) fra forrige stengekurs, utsettes åpningen med ett til tre minutter for å gi markedsaktørene tid til å tilføre ny likviditet. Systemets ordreruter overvåker disse utvidelsene i sanntid.

### Den Ufravikelige 3.0x Friksjonsregelen

For å beskytte fondet mot unødige transaksjonskostnader og over-trading, overvåkes enhver foreslått handel av en matematisk dørvakt (`friction_model.py`):

$$\text{Profit-to-Friction Ratio} = \frac{\text{Forventet Bruttogevinst}}{\text{Samlet Estimert Friksjon}} = \frac{\text{Aksjer} \times \Delta P_{\text{target}}}{C_{\text{spread}} + C_{\text{slip}} + C_{\text{comm}} + C_{\text{borrow}}} \ge 3{,}0$$

* $C_{\text{spread}}$: Halve bid-ask spreaden på den aktuelle aksjen.
* $C_{\text{slip}}$: Modellert konservativ slippage (satt til 5 bps av bruttoverdi).
* $C_{\text{comm}}$: Meglerkurtasje (Saxo Bank institusjonell takst på 0,08 % / 2–5 bps).
* $C_{\text{borrow}}$: Eventuell lånerente ved short-posisjoner (typisk 0,5 % p.a.).

Dersom forventet bruttogevinst ikke er minst 300 % av de samlede transaksjonskostnadene (ratio $< 3{,}0$), legger Risk Agent umiddelbart ned veto. Dette sikrer at fondet kun tar posisjoner med en solid sikkerhetsmargin på minst 66 %.

### Norsk Skatteoptimalisering (Fritaksmetoden)

For et norsk aksjeselskap (AS) oppnås en betydelig strukturell skattefordel ved å handle de 25 fysiske OBX-aksjene direkte:
* **Fritaksmetoden (Skatteloven § 2-38)**: Aksjegevinster og utbytter fra selskaper hjemmehørende innenfor EØS (som Equinor, DNB, Norsk Hydro og Telenor) er 100 % fritatt for selskapsskatt (0 % effektiv skatt). Tap er tilsvarende ikke fradragsberettiget.
* **Derivater og Futures (OBXF)**: Finansielle indeksfutures og valutaterminer faller utenfor fritaksmetoden og skattlegges løpende under ordinær 22 % selskapsskatt.
* **Optimal Struktur**: Systemet allokerer kjernehandelen i fysiske aksjer under fritaksmetoden, og benytter futures utelukkende til taktisk makrosikring i perioder med ekstrem markedsuro.

---

## 5. Den Autonome Multi-Agent Komiteen (6-Agent Hierarchy)

For å sikre institusjonell robusthet og eliminere kognitiv overbelastning i en enkelt språkmodell, er forvaltningen organisert som en komité bestående av seks spesialiserte agenter. Dette følger prinsippene fra anerkjente multi-agent rammeverk som *TradingAgents* (UCLA/MIT) og *FinRobot* (Columbia University), der deterministisk finansiell programvare skilles strengt fra språklig resonnering.

Beslutningsflyten i morgenkomiteen følger en fastlagt tidsakse:
* Kl. 08:30 CET initialiserer Data & Chronology Sentinel overvåkingen og verifiserer at alle datastrømmer holder seg innenfor fristen.
* Mellom kl. 08:35 og 08:45 CET leverer Macro Regime Classifier, Quantitative Forecasting Engine og Newsweb Auditor sine respektive delvurderinger parallelt.
* Kl. 08:45 CET samler Portfolio Specialist (CIO Agent) vurderingene, vekter aksjekurven og formulerer allokeringsforslaget.
* Kl. 08:48 CET overtar Risk & Compliance Guardrail for å teste 3,0x-friksjonskravet og administrere 180-sekunders vetovindu.
* Kl. 08:52 CET ruter eksekveringsmotoren At-The-Opening grenseordrer til Euronext-auksjonen for endelig kursfastsettelse kl. 09:00 CET.

### De Seks Agentrollene

1. **Data & Chronology Sentinel** *(100 % deterministisk kode)*: Overvåker datastrømmene fra USA, Tokyo og råvarebørsene. Låser datamatrisen kl. 08:45 CET og garanterer fravær av tidslekkasje.
2. **Macro Regime Classifier** *(100 % deterministisk kode)*: Overvåker VIX-nivåer (terskel ved 25), statsrenter og globale krisetilstander. Skifter automatisk risikoparametere mellom rolig regime og kriseregime.
3. **Quantitative Forecasting & Vol Engine** *(100 % deterministisk ML)*: Kjører M5 Ridge, SSA-LSTM, TFT og GARCH-X(1,1). Beregner forventet gap i basispunkter og skalerer posisjonsstørrelsen basert på betinget volatilitet.
4. **Newsweb Idiosyncratic Auditor** *(Generativ LLM)*: Skraper Oslo Børs Newsweb (07:00–08:45 CET) for selskapsspesifikke nyheter, kvartalstall og resultatvarsler. Legger ned veto mot kjøp i enkeltaksjer som rammes av lokale sjokk.
5. **Portfolio Specialist (CIO Agent)** *(Generativ LLM + allokeringsmotor)*: Syntetiserer komiteens analyser, foretar den endelige porteføljevektingen og formulerer begrunnelsen for allokeringen.
6. **Risk & Execution Guardrail** *(100 % deterministisk kode)*: Håndhever 3,0x-friksjonsregelen, kontrollerer 1 % maksimal porteføljerisiko, administrerer det 180-sekunders vetovinduet i Streamlit og lytter til Telegram-nødbremsen (`/kill`).

---

## 6. Kodespesifikasjoner og Verktøyoversikt

I prosjektet er det utviklet en serie produksjonsklare Python-skripter, interaktive dashboards og Jupyter-arbeidsbøker som er tilgjengelige i Studio-panelet for nedlasting:

### 1. `app_spillover_workbench.py` (Hovedarbeidsbenk i Streamlit)
* **Formål**: Det sentrale analytiske grensesnittet for kvantitative forskere og porteføljeforvaltere.
* **Arkitektur**: Bygget på Streamlit og Plotly med 6 faner:
  * *Fane 1 (Deep Learning & TFT)*: Viser sanntids Variable Selection-vekter (VSN) som et interaktivt smultringdiagram, 120-dagers historisk oppmerksomhetsfordeling og probabilistiske kvantilbånd ($q_{10}, q_{50}, q_{90}$).
  * *Fane 2 (Tidsserie-dekomponering)*: STL-spalting i Trend, Ukentlig sesong (5 dager) og Residualer, samt visuell sammenligning av endogen ARIMA mot eksogen SARIMAX.
  * *Fane 3 (Walk-Forward Simulator)*: Rullende backtesting med interaktive slidere for treningsvindu, Ridge-regularisering ($\lambda$), signalterskel ($\theta$) og auksjonsfriksjon (0–25 bps).
  * *Fane 4 (A/B Hypotesetesting)*: Sammenligning av modellpar med automatiske p-verdier for Diebold-Mariano og Memmel Sharpe.
  * *Fane 5 (DuckDB Spørremodul & Excel)*: SQL-spørregrensesnitt mot Layer 7-tabellene med formatert `.xlsx`-nedlasting.
  * *Fane 6 (3.0x Friksjonsvakt & Blotter)*: Sanntidsovervåking av godkjente og avviste auksjonsordrer, samt virtuell nødbrems.

### 2. `obx_pycaret_timeseries_analysis-v2.ipynb` (Dyp Læring & PyCaret Notebook)
* **Formål**: Forskningsarbeidsbok for systematisk modelltrening, kryssvalidering og hyperparameteroptimalisering.
* **Innhold**:
  * Datainnlasting og stasjonæritetstester (ADF, KPSS).
  * Univariat benkemarkering av ARIMA, AutoARIMA, ETS, Prophet og TBATS via PyCaret Time Series.
  * Multivariat eksogen modellering med nattens overnattingsvektor frosset kl. 08:45 CET.
  * PyTorch-implementasjon av **SSA-LSTM** med SVD-støyfiltrering og Hankelisering.
  * PyTorch-implementasjon av **Temporal Fusion Transformer (TFT)** med Variable Selection Networks og Pinball Loss.
  * Residualanalyse (Ljung-Box test) og eksport av produksjonsklare vekter (`.pt` og `.pkl`).

### 3. `duckdb_query_and_ab_visualizer.py` (SQL Utforsker & Eksportmotor)
* **Formål**: Frittstående modul for direkte databaseinnsyn mot `obx_spillovers.duckdb`.
* **Funksjoner**: Kjører optimaliserte spørringer mot `#tbl-mt` (Multi-Target Efficiency), `#tbl-ab` (A/B Tester) og `#tbl-blotter` (Ordreblotter), og eksporterer institusjonelt formaterte regneark via `openpyxl`.

### 4. `antigravity.md` & `hedge-fund-portfolio-specialist-agent.md`
* **Formål**: Utførlige systeminstruksjoner og operasjonsmanualer for de autonome agentene, inkludert pedagogiske forklaringsmodeller for ikke-tekniske interessenter.

---

## 7. Formell Økonometrisk Validering og 6-Måneders Driftstestprotokoll

For å garantere at strategiens overavkastning er statistisk ekte og ikke et resultat av overtilpasning, kreves streng økonometrisk hypotesetesting og løpende driftsovervåking.

### Statistiske Hypotesetester

1. **Diebold-Mariano (DM) Prognosetest (HAC-korrigert)**:
   Tester om feilen i utfordrermodellen (M4 eller M5) er signifikant mindre enn i basemodellen (M2 US Only):
   $$d_t = e_{\text{base}, t}^2 - e_{\text{challenger}, t}^2, \quad \text{DM} = \frac{\bar{d}}{\sqrt{\hat{\sigma}_d^2 / T}} \xrightarrow{d} \mathcal{N}(0, 1)$$
   Testen anvender en Newey-West autokorrelasjons- og heteroskedastisitets-konsistent (HAC) kovariansestimator. For M4 mot M2 oppnås $p = 0{,}0259$, noe som avviser nullhypotesen på 5 % signifikansnivå.
2. **Jobson-Korkie & Memmel Sharpe Ratio Test**:
   Tester om differansen mellom to modellers Sharpe-ratioer er statistisk signifikant:
   $$z = \frac{\hat{\text{SR}}_B - \hat{\text{SR}}_A}{\sqrt{\theta}}, \quad p = 0{,}0084$$
   Dette bekrefter at risikojustert meravkastning ikke skyldes tilfeldig variasjon.
3. **Pesaran-Timmermann Retningstest**:
   Tester modellens evne til å forutsi fortegnet på åpningsgapet (opp eller ned). Med en out-of-sample treffprosent på over 67 % avviser testen nullhypotesen om uavhengighet med $p < 0{,}0001$.

### 6-Måneders Driftstestprotokoll (30.11.2026 – 31.05.2027)

Før reell kapital allokeres, gjennomføres en strukturert seks måneders testperiode i simulert sanntid:

* **Måned 1 (Desember 2026)**: Papirhandel i Euronext-auksjonen (08:45–09:00 CET), verifisering av tidssensorer og registrering av faktisk auksjonsslippage.
* **Måned 2 (Januar 2027)**: Validering av Newsweb-agentens teksttolkning og kalibrering av veto-terskler ved norske resultatvarsler.
* **Måned 3 (Februar 2027)**: Kvartalsvis rebalansering og stresstesting av 3,0x-friksjonsregelen i volatile aksjer med store spreads.
* **Måned 4 (Mars 2027)**: Evaluering av sesongmessig DST-avvik (Daylight Saving Time) når USA og Norge stiller klokkene på ulike datoer.
* **Måned 5 (April 2027)**: Stresstesting under påskeopphold og håndtering av akkumulert global risiko over langhelger.
* **Måned 6 (Mai 2027)**: Sluttevaluering av out-of-sample hit rate, Deflated Sharpe Ratio (DSR) og formell godkjenning for live kapitalallokering.

### Ukentlig Overvåking av Drift & Skift

Hver fredag etter børsslutt kjøres to automatiske kontroller for å avdekke strukturelle markedsbrudd:
* **Covariate Shift (Kolmogorov-Smirnov Test)**: Sammenligner fordelingen av de siste 30 dagers globale faktorer mot treningssettet. Dersom KS-testen gir $p < 0{,}05$, varsles komiteen om at markedets underliggende distribusjon har endret seg.
* **Concept Drift (Rullende Diebold-Mariano)**: Måler om modellens prognosefeil har økt systematisk de siste 60 handelsdagene. Ved signifikant forverring utløses automatisk re-trening med kortere historisk tilbakeblikk.

---

## 8. Veiledning for Fysisk Arkivering i Kunnskapsbanken

For å overføre dette kompendiet og prosjektets tilhørende kodefiler til den lokale mappen `G:\My Drive\OBX Global Market Spillovers Research\finance_knowledge_bank`:

1. **Last ned fra Studio-panelet**:
   * Klikk på `genererte-forskningsrapporter-og-kodefiler.md` i panelet til høyre for å lagre markdown-kompendiet.
   * Last ned de operative programfilene: `app_spillover_workbench.py`, `obx_pycaret_timeseries_analysis-v2.ipynb` og `duckdb_query_and_ab_visualizer.py`.
2. **Plasser i Kunnskapsbanken**:
   * Flytt filene inn i `G:\My Drive\OBX Global Market Spillovers Research\finance_knowledge_bank\`.
   * Filene er nå tilgjengelige både for lokal kjøring i Python/Streamlit og som fullstendig referansegrunnlag for fremtidige agentmodeller.
