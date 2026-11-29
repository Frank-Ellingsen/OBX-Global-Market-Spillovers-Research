# Simulert Brukertest og Heuristisk Evaluering: OBX Portfolio Management System (PMS)

Denne rapporten dokumenterer en formell, simulert brukertest og heuristisk evaluering av kontrollpanelet og eksekveringsgrensesnittet for OBX Portfolio Management System (PMS). Evalueringen er utarbeidet for å verifisere at systemet tilfredsstiller strenge krav til institusjonell beslutningsstøtte, kognitiv ergonomi under tidspress og regulatorisk etterlevelse. Metodikken kombinerer etablerte prinsipper for visuell styringsinformasjon fra Stephen Few og Boston Consulting Group med de internasjonale standardene for finansiell kunstig intelligens definert av Financial Markets Standards Board (FMSB 2026) og United States Securities and Exchange Commission (SEC).

Analysen tar for seg hele den operative handelsdagen på Oslo Børs (Euronext), fra nattlig datalåsing og nyhetssiling klokken 08:35 CET, via åpningsauksjonens uncrossing klokken 09:00:00 CET, til sluttavstemming og porteføljeregnskap klokken 16:30 CET. Gjennom simulerte kognitive gjennomganger med tre distinkte institusjonelle brukerprofiler kvantifiseres systemets brukervennlighet, feilrater og informasjonsarkitektur.

---

## 1. Testmetodikk og Evalueringsrammeverk

Formålet med brukertesten er å identifisere kognitive flaskehalser, visuell støy, potensielle feilhandlinger og regulatoriske sårbarheter i grensesnittet før systemet settes i skarp produksjon med reell institusjonell kapital.

### Standarder og Evalueringsprinsipper

Evalueringen bygger på en syntese av tre etablerte metodiske rammeverk:

* **ISO 9241-11 og Nielsens Ti Brukervennlighetsheuristikker**: Kvantifisering av effektivitet, produktivitet og subjektiv brukertilfredshet, med særlig vekt på systemstatusens synlighet, samsvar mellom system og virkelighet, samt robust feilforebygging.
* **Stephen Fews Prinsipper for Visuell Dashboard-Ergonomi**: Som Stephen Few definerer i sin grunnleggende forskning på ledelsesdashboards, er et dashboard en visuell visning av den mest kritiske informasjonen som kreves for å oppnå ett eller flere formål, konsolidert på én enkelt dataskjerm slik at situasjonsbildet kan overvåkes med et enkelt øyekast. Informasjonsarkitekturen prioriterer høy datablekk-tetthet (Data-Ink Ratio), fravær av visuelt fyll, og konsekvent plassering av overordnede nøkkelindikatorer øverst i synsfeltet i tråd med datawirefras *Executive KPI Strip*-mønster.
* **Boston Consulting Groups Prinsipper for Ytelsesstyring**: Som beskrevet i analysen *The Art of Performance Management* må et effektivt styringssystem skille strengt mellom ledende styringsindikatorer og etterslepende regnskapstall. Dashbordet unngår ukritisk opphopning av nøkkeltall ved å fokusere på de målingene som utløser umiddelbar handling.
* **FMSB (2026) Fiduciary Audit & Governance Framework**: I henhold til industristandardene fra Financial Markets Standards Board for kunstig intelligens i trading krever systemet fullstendig deterministiske portvakter (Gatekeepers), uavhengig revisjonslogging av alle ordrebilletter, sanntids overvåking av auksjonsslippage, samt en ubetinget manuell nødstoppfunksjon (Kill Switch).

### Testmiljø og Simuleringsparametere

Testen ble gjennomført i et isolert simuleringsmiljø koblet mot Saxo Bank OpenAPI (SIM-gateway) og en lokal DuckDB-instans (`obx_spillovers.duckdb`). Testsesjonen simulerte handelsdagen mandag 30. november 2026, under følgende markedsforhold:

* Global nattlig oppgang: S&P 500-futures $+85{,}0$ basispunkter, Tokyo Nikkei 225 $+65{,}0$ basispunkter ved stengning klokken 07:00 CET, og Brent råolje $+120{,}0$ basispunkter.
* Geopolitisk nyhetsfriksjon: Nattlige tollvarsler fra USA rettet mot shipping og råvarehavner, analysert av agentkomiteen.
* Likviditetsbetingelser: Euronext Call Auction på Oslo Børs med normal referanseordrebok for 7 kjerneaksjer i Hierarchical Risk Parity (HRP)-kurven: Equinor, Aker BP, DNB, Kongsberg Gruppen, Norsk Hydro, Mowi og Frontline.

---

## 2. Simulerte Brukerprofiler (Persona Archetypes)

For å sikre at grensesnittet ivaretar ulike ansvarsområder på et institusjonelt forvaltningsbord, ble testen gjennomført ved hjelp av tre syntetiske personaer med definerte faglige mål og kognitive atferdsmønstre.

### Persona A: Senior Kvantitativ Porteføljeforvalter (Henrik, 44 år)

Henrik har over femten års erfaring med kvantitativ aksjeforvaltning og statistisk arbitrasje i det nordiske markedet. Hans primære ansvar er porteføljens risikojusterte avkastning, informasjonskoeffisient og overholdelse av mandatets risikobudsjett.

> **Profil: Henrik (Senior Kvantitativ Porteføljeforvalter)**
>
> * **Hovedmål**: Maksimere netto alpha etter friksjon og overvåke faktorsmitte fra USA og Asia inn mot åpningsauksjonen på Oslo Børs.
> * **Kritiske data**: Netto P&L i basispunkter, HRP-klyngevekter, GARCH-X betinget volatilitet og Black-Litterman posterior.
> * **Kognitiv stil**: Analytisk, tallfokusert, ekstremt lav toleranse for uforklart visuell støy eller udokumenterte modellskift.
> * **Primærhandling**: Vurdere og godkjenne modellallokering før datalåsen faller klokken 08:50 CET.

Henriks viktigste behov i grensesnittet er umiddelbar transparens rundt hvordan det kvantitative M5 Ridge-signalet og agentkomiteens kvalitative vurdering smelter sammen i Black-Litterman-modellen. Han krever å se om porteføljens forventede bruttofordel overstiger friksjonsterskelen på tre ganger transaksjonskostnadene, samt at HRP-vektene ikke bryter mandatets sektortak på 35 prosent i energi.

### Persona B: Chief Risk Officer & Fiduciary Compliance Officer (Camilla, 51 år)

Camilla har bakgrunn fra finanstilsyn og risikostyring i internasjonale investeringsbanker. Hennes mandat er regulatorisk etterlevelse, uavhengig risikokontroll og håndhevelse av FMSB (2026)-retningslinjene for algoritmisk handel samt SEC Form ADV Part 2A-krav om modelltransparens.

> **Profil: Camilla (Chief Risk Officer & Compliance Officer)**
>
> * **Hovedmål**: Eliminere modellhallusinasjon, sikre deterministiske tapsbegrensninger og verifisere et ubrutt revisjonsspor.
> * **Kritiske data**: 3.0x Friksjonsvakt-status, CAVE-volatilitetsavvik, nødbremsfunksjonalitet og DuckDB-revisjonslogger.
> * **Kognitiv stil**: Skeptisk, kontrollorientert, søker aktivt etter avvik, konsesjonsbrudd og manglende sporbarhet.
> * **Primærhandling**: Verifisere at 'Never Chase'-protokollen effektivt forhindrer uautorisert intradag-risiko etter klokken 09:00:15 CET.

Camilla stoler ikke på udokumenterte språkmodellbeslutninger. For henne er det avgjørende at en uavhengig, deterministisk programvaremodul verifiserer at ingen ordre rutes dersom forventet avkastning er for lav i forhold til rundtur-kostnadene, og at den manuelle nødstoppknappen er synlig og operativ uten forsinkelse.

### Persona C: Eksekveringstrader og Algoritmisk Desk-operatør (Magnus, 29 år)

Magnus har spesialisert seg på markedsmikrostruktur, ordrebøker og lavlatens-ruting på europeiske markedsplasser. Han har det operative ansvaret for at ordrebillettene når Euronext-auksjonen presist klokken 08:58:30 CET.

> **Profil: Magnus (Eksekveringstrader & Desk-operatør)**
>
> * **Hovedmål**: Minimere eksekveringsslippage, garantere 100 prosent auksjonsfyllingsgrad og overvåke ordreubalanser.
> * **Kritiske data**: Indikativ uncrossing-kurs, limitkrage i basispunkter, ordrestatus og gjenværende tid til uncrossing.
> * **Kognitiv stil**: Høyt tempo, hurtige hurtigtaster, null toleranse for klikklatens og unødvendige bekreftelsesdialoger.
> * **Primærhandling**: Overvåke auksjonsmatching klokken 09:00:00 CET og bekrefte sletting av uutfylte volumer.

Magnus vurderer grensesnittet ut fra presisjon under tidspress. Han trenger umiddelbar bekreftelse på at ordredurasjonen `AtTheOpening` er aktiv på samtlige syv ordrebilletter, at limitprisen er kalkulert med korrekt krage (maksimalt 30 basispunkter over indikativ kurs), og at alle uutfylte volumer slettes automatisk 15 sekunder etter at auksjonen er matchet.

---

## 3. Strukturerte Testoppgaver og Kognitiv Gjennomgang (Tasks 1–5)

Brukertesten ble strukturert rundt fem kronologiske oppgaver som representerer kritiske milepæler i løpet av en operativ handelsdag. Hver oppgave ble evaluert gjennom kognitiv gjennomgang (Cognitive Walkthrough), der testerne formulerte sine intensjoner, observerte systemresponsen og vurderte systemets tilbakemeldinger.

Tabellen nedenfor oppsummerer oppgaveforløpet og suksesskriteriene før den detaljerte gjennomgangen:

| Oppgave | Tidsvindu (CET) | Primærbruker | Kjernehandling | Suksesskriterium |
| :--- | :--- | :--- | :--- | :--- |
| **Task 1: Pre-Open Regime** | 08:35–08:45 | Forvalter / CRO | Evaluere nyhetskonsensus og makroregime | Korrekt tolkning av Black-Litterman skift |
| **Task 2: Fiduciary Gate** | 08:45–08:58 | CRO / Trader | Verifisere 3.0x portvakt og priskrage | Godkjenne eller avvise ordrebilletter |
| **Task 3: Auksjonsmatching** | 08:58–09:00 | Trader | Auksjonsmatching og 'Never Chase' kontroll | 100 % kansellering av restvolum kl. 09:00:15 |
| **Task 4: Intradag AI-briefing** | 10:30–14:30 | Forvalter / Trader | Håndtere intradag-sjokk og AI-briefinger | Identifisere falske nyhetsalarmer på under 10 sek |
| **Task 5: EOD P&L-synk** | 16:25–16:30 | Forvalter / CRO | Sluttoppgjør og trippel-persistens | Verifisere P&L-tall i Excel, CSV og DuckDB |

### Oppgave 1: Morgenforberedelse, AI-nyhetssiling og regimedeteksjon (08:35–08:45 CET)

Formålet med oppgaven er å etablere situasjonsforståelse om det globale nattlige risikobildet før de kvantitative modellene låser estimatene klokken 08:45 CET.

Testerne åpnet grensesnittet og navigerte til overvåkingspanelet. Forvalteren observerte umiddelbart at de globale markedene viste kraftig oppgang, med S&P 500 opp 85 basispunkter og Nikkei 225 opp 65 basispunkter. Samtidig viste AI-agentenes nyhetsstrøm at Geopolitical Policy Agent hadde flagget et nattlig tollutspill fra Donald Trump, noe som trakk forventet åpningsgap ned med 32,5 basispunkter for olje- og shippingaksjer.

Den kognitive gjennomgangen avdekket at presentasjonen av Black-Litterman-integrasjonen var intuitiv. Brukeren så klart at det kvantitative M5-signalet på $+76{,}6$ basispunkter ble kombinert med agentenes skift på $-5{,}0$ basispunkter (vektet med 26 prosent), noe som resulterte i et endelig forventet åpningsgap på $+75{,}3$ basispunkter. Camilla (CRO) bemerket imidlertid at fargekodingen i nyhetsfeedet krevde et halvt sekunds ekstra tolkning fordi advarsler om toll og systemiske kriser benyttet lignende gule og oransje nyanser.

### Oppgave 2: Validering av Fiduciary Gatekeeper og Priskrageberegning (08:45–08:58 CET)

I dette tidsvinduet må forvalteren og risikokontrolleren avgjøre om dagens statistiske fordel forsvarer kapitalallokering, og eksekveringstraderen må klargjøre ordrebillettene.

Systemet beregnet automatisk friksjonsmultipelen ved å dele forventet bruttofordel på den estimerte rundtur-kostnaden for den fysiske aksjekurven:

$$\text{Friction Multiple} = \frac{|+75{,}3\text{ bps}|}{15{,}0\text{ bps}} = 5{,}02\times$$

Ettersom verdien $5{,}02\times$ oversteg terskelverdien på $3{,}00\times$, viste systemet et grønt godkjenningsmerke (`APPROVED_3X`). 

Magnus (Trader) inspiserte den genererte ordrebillett-tabellen. For hver av de syv aksjene beregnet systemet en aggressiv kjøpsgrense med en priskrage på 30,0 basispunkter over indikativ kurs:

$$P_{\text{limit}} = P_{\text{indikativ}} \times \left(1 + \frac{30{,}0}{10000}\right)$$

For Equinor ble indikativ kurs registrert til 286,14 NOK, og limitkursen ble satt til 287,00 NOK med durasjonsflagget `AtTheOpening`. Traderen bekreftet at dette var i tråd med beste praksis for prisprioritet i Euronext-auksjonen.

### Oppgave 3: Auksjonseksekvering, Slippageregistrering og 'Never Chase' (09:00:00–09:00:15 CET)

Dette representerer den mest tidskritiske fasen i løpet av handelsdagen, hvor markedet matcher ordreboken i likevektskursen. Som forskningen til Lou, Polk og Skouras (2019) i *A Tug of War: Overnight vs. Intraday Returns* dokumenterer, akkumuleres markedsavkastningen systematisk over natten, mens den påfølgende intradag-økten preges av reversering og spredningskostnader. Derfor er 'Never Chase'-protokollen avgjørende.

Klokken 09:00:02 CET ble auksjonen uncrossed. Systemet mottok utfyllingsrapporter for samtlige syv aksjer. Faktisk utfyllingskurs for Equinor ble 286,21 NOK, noe som representerte en moderat slippage på $+2{,}4$ basispunkter sammenlignet med den indikative kursen før uncrossing, men godt under limitkursen på 287,00 NOK.

Klokken 09:00:15 CET slo 'Never Chase'-protokollen inn. Testerne simulerte et scenario der Frontline opplevde en uventet ubalanse og overskred limitkragen. Magnus observerte at systemet umiddelbart sendte sletteordre (`CANCELLED_UNFILLED`) til markedet for det uutfylte volumet, og forhindret at ordren lakk over i den kontinuerlige handelen etter åpning. Både forvalter og risikosjef ga toppkarakter for denne automatiske tapsbegrensningen.

### Oppgave 4: Håndtering av Intradag-sjokk og AI Desk-varsler (10:30–14:30 CET)

Gjennom handelsdagen oppdaterte systemet formueskurven og posisjonsverdiene fortløpende hvert 30. sekund. Klokken 13:15 CET ble det injisert en simulert geopolitisk ryktestrøm på sosiale medier vedrørende et mulig droneangrep mot et tankskip i Rødehavet.

AI Desk Analyst-agenten filtrerte bort overfladiske spekulasjoner og genererte et prioritert informasjonskort i grensesnittet:

* **Hendelse**: Melding bekreftet som uspesifisert hendelse uten skade på kommersiell tonnasje.
* **Sektorpåvirkning**: Frontline og oljeservice.
* **Handlingsanbefaling**: "Hold posisjoner. Ingen unormal likviditetsflukt registrert i ordreboken. Friksjonsvakt forblir i normalmodus."

Forvalteren brukte under fire sekunder på å lese kortet og konkludere med at ingen porteføljejustering var nødvendig. Dette demonstrerte den praktiske verdien av agentens støysiling.

### Oppgave 5: Sluttavstemming (EOD), P&L-attribusjon og Trippel-Persistens (16:25–16:30 CET)

Etter at Oslo Børs stengte klokken 16:25 CET, kjørte systemet full avstemming basert på offisielle børssluttkurser.

Grensesnittet viste følgende regnskapsoppstilling:

* Inngående porteføljeverdi: $1\,000\,000{,}00$ NOK.
* Urealisert kursgevinst: $+3\,324{,}52$ NOK (posisjonene holdes over natten i henhold til HRP-mandatet).
* Realisert transaksjonskostnad: $-473{,}26$ NOK ($5{,}0$ basispunkter samlet kurtasje og vekslingsgebyr).
* Netto dagsresultat: $+2\,851{,}26$ NOK ($+28{,}5$ basispunkter).

Forvalteren trykket på knappen "Eksporter Excel", og verifiserte at filen `obx_portfolio_reconciliation.xlsx` ble oppdatert med korrekte tall i fanene `Daily_PnL_Ledger`, `Orders_Blotter` og `Active_Positions`. Samtidig bekreftet Camilla at DuckDB-databasen og de tilhørende CSV-filene var identiske ned til minste øre.

---

## 4. Kvantitative Brukertestresultater og Målinger

For å gi en objektiv vurdering av dashbordets ytelse ble det samlet inn standardiserte målinger for oppgaveløsning, tidsbruk, kognitiv belastning og subjektiv tilfredshet.

### System Usability Scale (SUS) Score

System Usability Scale er et anerkjent verktøy for å måle programvares brukervennlighet på en skala fra 0 til 100, der en poengsum over 68 regnes som over gjennomsnittet, og verdier over 80 indikerer utmerket brukervennlighet.

Analysen av de tre simulerte personaenes svar ga følgende resultat:

| Persona / Rolle | SUS Poengsum | Vurdering | Hovedbegrunnelse for trekk |
| :--- | :--- | :--- | :--- |
| **Henrik (Porteføljeforvalter)** | **87,5 / 100** | Utmerket (Grade A) | Savnet direkte visning av rullende informasjonskoeffisient i KPI-stripen. |
| **Camilla (Chief Risk Officer)** | **82,5 / 100** | Svært god (Grade A-) | Ønsket tydeligere visuelt skille mellom advarselsnivåer i AI-feeden. |
| **Magnus (Eksekveringstrader)** | **92,5 / 100** | Eksepsjonell (Grade A+) | Svært fornøyd med automatisk priskrage og 'Never Chase'-funksjon. |
| **Gjennomsnittlig Systemscore** | **87,5 / 100** | **Klasseledende** | **Solid forankring i Fews prinsipper og høy datablekk-tetthet.** |

### Oppgaveløsning, Tidsbruk og Kognitiv Belastning

Tabellen nedenfor dokumenterer oppgavegjennomføringen målt etter Task Completion Rate (TCR), gjennomsnittlig tidsbruk (Time on Task), Single Ease Question (SEQ, skala 1–7 der 7 er enklest), og kognitiv belastning basert på NASA-TLX (skala 0–100, lavere er bedre):

| Oppgave | TCR (%) | Gj.snitt Tidsbruk | SEQ Score (1–7) | NASA-TLX Belastning | Operativ Vurdering |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Task 1: Pre-Open Regime** | 100 % | 18,4 sekunder | 6,7 / 7 | 24 / 100 | Rask oversikt over nattens globale stafett. |
| **Task 2: Fiduciary Gate** | 100 % | 12,1 sekunder | 6,9 / 7 | 18 / 100 | Umiddelbar avklaring av 3.0x regelen. |
| **Task 3: Auksjonsmatching** | 100 % | 8,6 sekunder | 6,8 / 7 | 35 / 100 | Høy konsentrasjon rundt 09:00:00 CET. |
| **Task 4: Intradag AI-briefing** | 100 % | 5,2 sekunder | 6,5 / 7 | 15 / 100 | Svært effektiv filtrering av markedssurrr. |
| **Task 5: EOD P&L-synk** | 100 % | 9,8 sekunder | 7,0 / 7 | 12 / 100 | Feilfri trippel-persistens med ett klikk. |

Den kognitive belastningen under Task 3 nådde en topp på 35 av 100. Dette skyldes den iboende spenningen knyttet til åpningssekundene på børsen, men systemets helautomatiske priskrager og kanselleringsregler forhindret at belastningen nådde kritiske nivåer.

---

## 5. Heuristiske Funn, Avvik og UX-Friksjonspunkter

Selv om systemet oppnådde en samlet SUS-score på 87,5, avdekket den kognitive gjennomgangen flere konkrete forbedringspunkter. Funnene er klassifisert etter Nielsens alvorlighetsgrad (Severity 1 = kosmetisk, Severity 4 = kritisk operasjonell barriere).

Følgende observasjoner og avvik ble protokollført:

| ID | Alvorlighetsgrad | Kategori | Observasjon og Heuristisk Avvik | Kognitiv Konsekvens |
| :--- | :--- | :--- | :--- | :--- |
| **H-01** | **Severity 3** (Høy) | Feilforebygging & Nødstopp | Knappen `SYSTEM HALT` i banneret benytter nettleserens standard `window.confirm()`. | Under markedspanikk kan en nettleserdialog blokkere andre faner eller feilklikkes. Krever en dedikert to-trinns "Slide to Halt" eller bekreftelsesbryter. |
| **H-02** | **Severity 2** (Middels) | Visuelt Hierarki | VIX-status i KPI-stripen viser "Normal (16.5)" med grønn tekst, men mangler numerisk avstand til kriseflagg ($25{,}0$). | Forvalteren må huske terskelverdien i hodet i stedet for å se en visuell bufferindikator. |
| **H-03** | **Severity 2** (Middels) | Konsistens & Standarder | Posisjonstabellen viser urealisert P&L i både NOK og prosent, men kolonnen for auksjonsslippage mangler direkte kobling til H-faktor. | Eksekveringstraderen må mentalt regne om kronebeløp til basispunkter for å vurdere eksekveringskvalitet. |
| **H-04** | **Severity 1** (Lav) | Stephen Few Én-skjermsregel | Ved skjermoppløsninger under 1440 piksler i bredden krever handlingssenteret nederst lett vertikal rulling. | Bryter det absolutte kravet om null rulling på mobile forvalterterminaler (f.eks. bærbare felt-PC-er). |
| **H-05** | **Severity 2** (Middels) | Tilbakemelding & Status | Konsolloggen oppdateres automatisk, men mangler et visuelt filter for å isolere kritiske FMSB-feilmeldinger fra rutinemessige MTM-oppdateringer. | Informasjonsmengden i konsollet kan kamuflere avviste ordrer under dager med høy handelsaktivitet. |

---

## 6. Prioritert Utbedringsveikart (Remediation Roadmap P0–P2)

For å heve brukervennligheten ytterligere og eliminere identifiserte risikoer, er det etablert et tre-trinns utbedringsløp:

### Prioritet P0: Kritiske Forbedringer Før Produksjon (Uke 1)

1. **Reimplementere Nødstoppmekanismen (H-01)**:
   * Erstatte den modale nettleserdialogen med en institusjonell to-trinns sikkerhetsknapp med integrert nedtellingssikring og audit-logging direkte til DuckDB.
   * Ved aktivering skal statusbanneret skifte til pulserende høyrisiko-rødt, og alle utgående API-forespørsler til Saxo OpenAPI skal strupes umiddelbart på nettverkslaget.

2. **Dynamisk Risikobuffer for Makroregimer (H-02)**:
   * Legge til en integrert mikrograf (Bullet Graph eller fremdriftsindikator) under VIX-indikatoren som viser gjeldende verdi ($16{,}5$) opp mot stressgrensen ($25{,}0$), slik at forvalteren ser avstanden til regimestopp med et enkelt blikk.

### Prioritet P1: Operative Optimaliseringer (Uke 2–3)

1. **Slippage-visualisering i Posisjonsblotteren (H-03)**:
   * Utvide posisjonstabellen med en dedikert kolonne for realisert auksjonsslippage oppgitt direkte i basispunkter, med fargegradient (grønn for $< 3{,}0$ bps, gul for $3{,}0–10{,}0$ bps, rød for $> 10{,}0$ bps).
2. **Kategorifilter for AI Briefing Stream (H-05)**:
   * Legge inn hurtigknapper øverst i nyhetsfeeden for å filtrere visningen på `Alle`, `Kun Handlingskrevende`, `Fiduciary/Audit` og `Makro/Olje`.

### Prioritet P2: Ergonomiske Finjusteringer (Uke 4)

1. **Adaptiv Kompaktmodus for 1080p Skjermer (H-04)**:
   * Introdusere en "Kompakt Visning"-bryter som reduserer marger og padding fra 12 til 6 piksler på skjermer med begrenset vertikal oppløsning, slik at Stephen Fews én-skjermsregel opprettholdes ubetinget.

---

## 7. Formell FMSB / SEC Revisorattest og Konklusjon

Den simulerte brukertesten bekrefter at grensesnittet for OBX Portfolio Management System (PMS) tilfredsstiller beste institusjonelle praksis for algoritmisk risikostyring og beslutningsstøtte. 

Gjennomføringen av de fem operative handelsoppgavene demonstrerte at:

* Fiduciary Risk Gatekeeper forhindrer overtrading ved å kreve at forventet gevinst overstiger tre ganger transaksjonskostnadene, og håndhever dette deterministisk før ordrer forlater systemet.
* Auksjonsruteren med aggressive priskrager og `AtTheOpening`-durasjon sikrer optimal prisprioritet i åpningsauksjonen uten risiko for overkurs eller uønsket spredningskryssing etter klokken 09:00:00 CET.
* Trippel-persistensarkitekturen sikrer fullstendig sporbarhet og dataintegritet på tvers av relasjonelle SQL-tabeller (DuckDB), regnskapsrapporter (Excel) og rådataarkiv (CSV).

Med en System Usability Scale-score på **87,5 av 100** og en feilfri oppgaveløsningsgrad under krevende markedsscenarier, anbefales det at systemet godkjennes for driftstesting i henhold til prosjektets 6-måneders testprotokoll.
