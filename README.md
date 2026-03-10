# Forecast Toolkit

Klant-onafhankelijke toolkit voor marketing-forecast-analyses: van data-opschoning tot volledige jaar-/maand-/weekprognoses.

---

## Mappenstructuur

```
forecast-toolkit/
├── README.md                         ← dit document
├── config/
│   └── example_config.yaml           ← configuratietemplate (kopieer naar config.yaml)
├── data/
│   └── example_daily.csv             ← synthetische voorbeelddata (731 dagen, 2024-2025)
├── models/
│   ├── __init__.py
│   ├── correlation.py                ← Pearson-correlatie + significantietoets
│   ├── elasticity.py                 ← Elasticiteit (dag-over-dag + log-log + efficiency)
│   ├── seasonal_patterns.py          ← Weekdag-, maand-, kwartaal-indexen
│   ├── baseline.py                   ← Jaarbaseline + extrapolatie ontbrekende maanden
│   ├── growth_scenarios.py           ← Groeiscenario's + dagelijkse forecast
│   ├── outlier_correction.py         ← Outlierdetectie: manual / IQR / z-score
│   └── validation.py                 ← Backtest: MAE, MAPE, RMSE
├── pipeline/
│   ├── __init__.py
│   ├── data_loader.py                ← Generieke CSV-inlezer (NL/US formaat)
│   └── forecast_runner.py            ← Orchestratie: 9 stappen, rapport-generatie
├── output/                           ← Gegenereerde forecasts (CSV + MD rapport)
└── docs/
    └── SCENARIO_ADVIES.md            ← Welke analyse bij welk vraagstuk
```

### Vereisten

- **Python 3.9+** (gebruikt `from __future__ import annotations`, type hints met `X | Y`, `dict`, `list`)
- Geen externe dependencies (alleen Python standaard library)

### Gebruik

```bash
# 1. Kopieer en pas config aan
cp config/example_config.yaml config/config.yaml
# Vul paden, kolomnamen, targets en correcties in

# 2. Draai de pipeline
python -m pipeline.forecast_runner --config config/config.yaml
```

### Snel testen met voorbeelddata

```bash
# Kopieer config en verwijs naar de meegeleverde voorbeelddata
cp config/example_config.yaml config/config.yaml
# Pas daily_csv aan naar "data/example_daily.csv", decimal_separator naar "," en encoding naar "utf-8-sig"
python -m pipeline.forecast_runner --config config/config.yaml
```

---

## Deel 1 — Uitgebreide samenvatting van de Mamaloes-analyses

### 1.1 Overzicht MD-bestanden (met maand-/jaarinschattingen)

Er zijn **10 forecasting-documenten** gevonden in `~/Downloads/Mamaloes/`:

| # | Bestand | Kern |
|---|---------|------|
| 1 | `FORECAST_2026_SAMENVATTING.md` | Eerste assessment: 15% groei, elasticiteit 1.22, correlatie 0.77 |
| 2 | `README_FORECAST_ANALYSIS.md` | Technische documentatie van `complete_forecast_analysis.py` |
| 3 | `FORECAST_HERIJKING_SAMENVATTING.md` | Herijking op opgeschoonde dagdata (310 dagen 2025) |
| 4 | `VALIDATIE_EN_CORRECTIE_SAMENVATTING.md` | Backtest onthult overschatting (49% → 17.8%) |
| 5 | `GEOPTIMALISEERDE_VOORSPELLING_SAMENVATTING.md` | Realisticiteit: 15% groei met 0% kosten = onhaalbaar |
| 6 | `FINAL_SCENARIO_GECORRIGEERD_SAMENVATTING.md` | Definitief: werkelijke baseline, 15% + 8.7% |
| 7 | `FINAL_SCENARIO_15PCT_8.7PCT_SAMENVATTING.md` | Uitwerking met maandvergelijking 2025 vs 2026 |
| 8 | `HISTORISCHE_PATRONEN_SAMENVATTING.md` | 3-jarig patronenonderzoek 2023–2025 |
| 9 | `REVENUE_DRIVERS_SAMENVATTING.md` | Correlatie- en elasticiteitsanalyse per platform |
| 10 | `VERIFICATIE_IMPRESSION_SHARE_SAMENVATTING.md` | Marktvolume-check met impression share |

### 1.2 Python-scripts

**Direct in de MD's vernoemd:**

| Script | Functie |
|--------|---------|
| `complete_forecast_analysis.py` | All-in-one: merge, analyse, 2026-forecast |
| `clean_daily_revenue_costs.py` | Opschonen dagdata uit Excel-export |
| `recalibrate_forecast_with_daily_data.py` | Herijken met echte dagpatronen |
| `validate_forecast_model.py` | Backtest: jan–aug → voorspel sept–nov |
| `forecast_2026_corrected.py` | Gecorrigeerde 2026-prognose |
| `analyze_historical_patterns.py` | Weekdag/maand/jaar patronen 2023–2025 |
| `analyze_revenue_drivers.py` | Correlatie + elasticiteit per platform |
| `verify_with_impression_share.py` | Verificatie met shopping impression share |

**Afgeleide scripts (output in MD's):**

`forecast_2026_assessment.py`, `forecast_2026_optimized.py`, `forecast_2026_corrected_baseline.py`, `forecast_2026_final_scenario.py`, `forecast_2026_improved.py`, `forecast_2026_with_patterns.py`, `forecast_with_historical_patterns.py`, `forecast_2026_summary.py`

### 1.3 Gebruikte methoden en modellen

| # | Methode | Hoe toegepast | Scripts |
|---|---------|---------------|---------|
| 1 | **Pearson-correlatie** | r tussen kosten/clicks en omzet | `complete_forecast_analysis.py`, `analyze_revenue_drivers.py` |
| 2 | **Dag-over-dag elasticiteit** | Gem. ΔY%/ΔX% per dagpaar | Idem |
| 3 | **Baseline + extrapolatie** | Actuals + gem. dagcijfer voor nov/dec | `complete_forecast_analysis.py`, `recalibrate_forecast_with_daily_data.py` |
| 4 | **Weekdag-/maandpatronen** | Gemiddelde per weekdag/maand als multiplicatieve index | Alle forecast-scripts |
| 5 | **Outliercorrectie** | Vaste factoren (juni ×1.25, juli ×1.11) | `complete_forecast_analysis.py` |
| 6 | **Groeiformule** | Revenue = (Kosten × Elasticiteit) + Efficiency | `forecast_2026_optimized.py`, samenvattings-MD's |
| 7 | **Backtest** | Sept–nov voorspellen o.b.v. jan–aug | `validate_forecast_model.py` |
| 8 | **Impression share verificatie** | Marktvolume en concurrentie als plausibiliteitscheck | `verify_with_impression_share.py` |

---

## Deel 2 — Toetsing: is de aanpak correct?

Hieronder een kritische beoordeling per methode. Per punt: wat is goed, wat kan beter, en hoe de toolkit dit oplost.

### 2.1 Pearson-correlatie

**Goed:**
- Correcte formule-implementatie (handmatig, zonder numpy).
- Nuttig als verkenning om de sterkste drivers te identificeren.

**Verbeterpunten:**
- Geen **significantietoets** (p-waarde): bij 330 datapunten is r=0.27 al significant; bij 10 datapunten is r=0.60 dat misschien niet. Zonder p-waarde kun je niet beoordelen of het verband echt is of toeval.
- Geen **betrouwbaarheidsinterval**: je weet niet hoe breed de onzekerheid is.
- **Confounders** niet meegenomen: zowel kosten als omzet stijgen in drukke maanden (seizoen), wat de correlatie kunstmatig verhoogt (spurious correlation).

**Toolkit-oplossing:**
`models/correlation.py` berekent nu r, t-toets, p-waarde en 95%-CI via Fisher-z transformatie, zonder externe dependencies.

### 2.2 Elasticiteitsanalyse

**Goed:**
- Het concept is juist: elasticiteit meet rendement van marginale investering.
- Correct toegepast in de groeiformule.

**Verbeterpunten:**
- De **dag-over-dag methode** (gem. ΔY%/ΔX%) is extreem ruisgevoelig. Eén dag met -50% kosten en +10% omzet geeft elasticiteit -0.2, maar dat zegt niets over het structurele verband.
- De **mediaan** is robuuster dan het gemiddelde, maar werd niet gerapporteerd.
- **Log-log regressie** (ln(Y) = α + β·ln(X)) geeft dezelfde elasticiteit maar met R², standaardfout en significantie. Dit is de standaardmethode in economie.

**Toolkit-oplossing:**
`models/elasticity.py` biedt beide methoden: `elasticity_simple` (origineel + mediaan + stdev) en `elasticity_loglog` (OLS op log-waarden met R² en SE).

### 2.3 Baseline-bepaling

**Goed:**
- Werkelijke actuals als uitgangspunt (geen modelfictie).
- Juni/juli expliciet gemarkeerd als outliers en alleen uitgesloten uit patronen, niet uit de baseline zelf.

**Verbeterpunten:**
- Nov/dec extrapolatie met **vlak gemiddelde** negeert seizoenseffecten. Historisch is november (Black Friday) sterker dan gemiddeld en december ook. Een vlak gemiddelde onderschat die maanden.
- De toolkit biedt nu optioneel extrapolatie **met maandindex**, zodat november/december een hogere weging krijgen.

**Toolkit-oplossing:**
`models/baseline.py` accepteert optioneel `monthly_indices` uit `seasonal_patterns.py` voor seizoens-gewogen extrapolatie.

### 2.4 Seizoenspatronen

**Goed:**
- Weekdag- en maandpatronen zijn berekend en juist toegepast als multiplicatieve indexen.
- Historische analyse over 3 jaar (2023–2025) geeft robuustere patronen.

**Verbeterpunten:**
- **Weekdag × maand interactie**: in `complete_forecast_analysis.py` worden weekdag- en maandindex vermenigvuldigd, maar niet genormaliseerd. Dit kan tot een systematische over-/onderschatting leiden als beide indexen tegelijk hoog of laag zijn.
- Geen **trend-seizoen-decompositie**: als de omzet structureel groeit (trend), wordt dat verward met het seizoenspatroon.

**Toolkit-oplossing:**
`models/seasonal_patterns.py` biedt nu `decompose()` voor basis multiplicatieve decompositie, en de forecast-generator normaliseert de gecombineerde index.

### 2.5 Outliercorrectie

**Goed:**
- Correcte identificatie van juni/juli 2025 als structureel afwijkend.
- Correctie alleen toegepast op patronen, niet op de baseline.

**Verbeterpunten:**
- Correctiefactoren (1.25 en 1.11) zijn **niet statistisch onderbouwd**. Waar komen deze getallen vandaan? Waarschijnlijk visuele inschatting.
- Beter: gebruik de historische juni/juli uit 2023–2024 als referentie, of detecteer outliers automatisch met IQR of z-score.

**Toolkit-oplossing:**
`models/outlier_correction.py` biedt drie methoden: `manual` (bestaand), `iqr` (interkwartielafstand) en `zscore` (standaarddeviatie). Plus `detect_outliers()` voor rapportage zonder correctie.

### 2.6 Groeiformule

**Goed:**
- De formule `Revenue = (Kosten × Elasticiteit) + Efficiency` is een heldere en bruikbare benadering.
- Meerdere scenario's doorgerekend (inclusief "onhaalbaar" conclusie bij 0% kosten).

**Verbeterpunten:**
- Veronderstelt **constante elasticiteit** — in werkelijkheid neemt elasticiteit af bij hogere budgetten (diminishing returns).
- Veronderstelt **onafhankelijkheid** van kosten- en efficiency-effecten — als efficiency door kostenoptimalisatie komt, zijn ze gekoppeld.
- De efficiency van 4.4% is gebaseerd op **één vergelijking** (jan–aug vs sept–nov), die seizoenseffecten bevat.

**Beoordeling:** Als eerste-orde benadering is dit acceptabel, mits:
1. De elasticiteit regelmatig wordt herberekend met verse data.
2. Men erkent dat het een lineaire benadering is.
3. De efficiency-inschatting conservatief wordt gehouden (50% van gemeten verbetering is goed).

### 2.7 Backtest / validatie

**Goed:**
- Dat er uberhaupt gevalideerd is, is positief. Veel forecast-projecten slaan dit over.
- De ontdekking van overschatting (49% → 17.8%) is een directe waarde van de validatie.

**Verbeterpunten:**
- Slechts **één split-punt** (jan–aug vs sept–nov). Dit is geen echte cross-validatie.
- Sept–nov is **seizoensgevoelig**: het kan intrinsiek beter/slechter zijn dan jan–aug, ongeacht optimalisaties.
- Geen kwantitatieve foutmaat (MAE, MAPE, RMSE) — alleen een totaalvergelijking.

**Toolkit-oplossing:**
`models/validation.py` biedt `accuracy_metrics()` (MAE, MAPE, RMSE, bias) en `temporal_backtest()` met configureerbaar split-punt.

### 2.8 Samenvattende beoordeling

| Aspect | Score | Toelichting |
|--------|-------|-------------|
| Data-kwaliteit & opschoning | 7/10 | Goed opgepakt; outliers herkend; encoding afgehandeld |
| Statistische methoden | 5/10 | Correcte basismethoden, maar geen significantie, geen log-log, geen foutmaten |
| Seizoensmodellering | 7/10 | Goede patronen; weekdag+maand correct; interactie niet genormaliseerd |
| Scenarioanalyse | 8/10 | Meerdere scenario's, duidelijke conclusies, groeiformule helder |
| Validatie | 6/10 | Goed dat het gedaan is; maar één split, geen MAPE/RMSE |
| Documentatie | 9/10 | Uitstekend: 10 MD-bestanden, duidelijke stappen en conclusies |
| Herbruikbaarheid | 3/10 | Alles hardcoded op Mamaloes; geen configuratie, geen modules |

**Eindoordeel**: De analyses zijn **methodisch verantwoord voor een eerste forecast-iteratie**. De conclusies (15% groei bij +8.7% kosten, elasticiteit ~1.22, ROAS 10.7) zijn plausibel en doorgerekend vanuit meerdere hoeken. De belangrijkste risico's zijn het ontbreken van significantietoetsen en de ruisgevoelige elasticiteitsberekening.

---

## Deel 3 — Scenario-advies: welke analyse wanneer

Zie ook `docs/SCENARIO_ADVIES.md` voor de volledige versie.

### Beslisboom

```
Heb je dagelijkse data voor minimaal 1 jaar?
├── Ja ──→ Heb je platform-level data (clicks, kosten per kanaal)?
│          ├── Ja ──→ VOLLEDIGE PIPELINE (alle 7 modellen)
│          └── Nee ─→ BASISFORECAST (baseline + patronen + scenario's)
└── Nee ─→ Heb je maandelijkse totalen?
           ├── Ja ──→ MAANDFORECAST (baseline + maandpatronen + scenario)
           └── Nee ─→ Onvoldoende data; verzamel eerst minimaal 12 maanden
```

### Snelreferentie per vraagstuk

| Vraagstuk | Methode(n) | Module(s) | Minimale data |
|-----------|------------|-----------|---------------|
| **"Hoeveel kost 15% groei?"** | Elasticiteit + groeiformule | `elasticity.py`, `growth_scenarios.py` | 6+ mnd dagelijks |
| **"Welk kanaal verdient meer budget?"** | Correlatie + elasticiteit per platform | `correlation.py`, `elasticity.py` | 3+ mnd platform-data |
| **"Maandbudget verdeling 2026"** | Baseline + maandindex + forecast | `baseline.py`, `seasonal_patterns.py`, `growth_scenarios.py` | 12+ mnd dagelijks |
| **"Is mijn forecast realistisch?"** | Backtest + impression share check | `validation.py` | 8+ mnd (train) + 3 mnd (test) |
| **"Zitten er rare maanden in mijn data?"** | Outlierdetectie | `outlier_correction.py` | 12+ mnd dagelijks |
| **"Hoe goed presteert het model?"** | MAE, MAPE, RMSE | `validation.py` | Actuals vs predicted |
| **"Welke weekdagen zijn het sterkst?"** | Weekdagindex | `seasonal_patterns.py` | 3+ mnd dagelijks |
| **"Hoe groeit de omzet jaar-op-jaar?"** | Year-on-year analyse | `seasonal_patterns.py` | 2+ jaar |

### Wanneer welk model NIET gebruiken

| Methode | NIET gebruiken als... |
|---------|----------------------|
| Pearson-correlatie | < 30 datapunten; niet-lineair verband; sterke seizoensconfounders |
| Elasticiteit (dag-over-dag) | Veel nuldagen; extreme dagvariatie; beter: log-log |
| Elasticiteit (log-log) | Nulwaarden in kosten/omzet (log niet mogelijk); < 30 punten |
| Vaste correctiefactoren | Geen domeinkennis over waarom maand afwijkt; beter: IQR/zscore |
| Groeiformule | Elasticiteit niet stabiel; markt sterk veranderd; concurrentie drastisch anders |
| Backtest (1 split) | Data < 10 maanden; sterk niet-stationair; seizoensbreuk in splitpunt |

---

## Deel 4 — Van Mamaloes naar een andere klant

### Stap-voor-stap

1. **Kopieer de toolkit** naar een nieuwe map (of gebruik als git-submodule).
2. **Kopieer `example_config.yaml`** naar `config/config.yaml`.
3. **Pas de config aan**:
   - `project.name`: klantnaam
   - `data.daily_csv`: pad naar de dagelijkse data
   - `data.*_column`: kolomnamen in de CSV
   - `targets.*`: groeiscenario's
   - `outlier_correction.*`: welke maanden corrigeren, welke methode
4. **Lever de data** als CSV met minimaal kolommen: Date, Revenue, Cost.
5. **Draai de pipeline**:
   ```bash
   python -m pipeline.forecast_runner --config config/config.yaml
   ```
6. **Controleer de output** in `output/` en pas parameters aan.

### Wat je per klant NIET hoeft te veranderen

- Alle modules in `models/` zijn generiek.
- De pipeline in `pipeline/` leest alles uit config.
- Alleen de config en de input-CSV zijn klantspecifiek.
