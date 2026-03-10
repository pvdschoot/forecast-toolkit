# Scenario-advies: welke analyse bij welk vraagstuk

## Overzicht beschikbare analyses

Dit document beschrijft per scenario welke module(s) je inzet, welke data je nodig hebt, en waar de valkuilen liggen.

---

## 1. Budgetplanning: "Hoeveel extra kosten voor X% groei?"

### Methode
Elasticiteitsanalyse + groeiformule.

### Modules
- `models/elasticity.py` → `elasticity_loglog()` (aanbevolen) of `elasticity_simple()`
- `models/growth_scenarios.py` → `scenario_table()`

### Stappenplan
1. Bereken elasticiteit op basis van minimaal 6 maanden dagelijkse kosten en omzet.
2. Schat de efficiency-verbetering (bijv. ROAS-verbetering sept–nov vs jan–aug, gehalveerd als conservatieve aanname).
3. Vul in: `revenue_growth = cost_growth × elasticity + efficiency`.
4. Genereer scenariotabel met verschillende kostenniveaus.

### Valkuilen
- Elasticiteit is **niet constant**: bij hogere budgetten neemt het rendement af.
- Herbereken elasticiteit **elk kwartaal** met verse data.
- Een hoge elasticiteit (> 1.5) kan wijzen op confounders (seizoen); controleer met deseasonalized data.

### Minimale data
6+ maanden dagelijks (kosten + omzet), bij voorkeur 12+ maanden.

---

## 2. Kanaalvergelijking: "Welk platform verdient meer budget?"

### Methode
Correlatie per platform + elasticiteit per platform.

### Modules
- `models/correlation.py` → `correlation_matrix()`
- `models/elasticity.py` → `elasticity_loglog()` per platform

### Stappenplan
1. Laad platform-level data (clicks, kosten, omzet per kanaal per dag).
2. Bereken correlatie van elk platform met totale omzet.
3. Bereken elasticiteit per platform.
4. Rangschik op elasticiteit (niet op correlatie!): het platform met de hoogste **marginale** opbrengst verdient meer budget.

### Valkuilen
- Correlatie meet **associatie**, niet **incrementeel effect**. Google kan hoge correlatie hebben simpelweg omdat het het grootste kanaal is.
- Kleine kanalen (bijv. Bing met 92 clicks/dag) hebben weinig datapunten → brede betrouwbaarheidsintervallen.
- Kanalen zijn niet onafhankelijk: meer Google-ads kan Bing-traffic kannibaliseren.

### Minimale data
3+ maanden dagelijkse platform-data met minimaal 3 kanalen.

---

## 3. Jaarforecast: "Wat wordt de omzet volgend jaar?"

### Methode
Baseline + seizoenspatronen + groeiscenario.

### Modules
- `models/baseline.py` → `calculate_baseline()`
- `models/seasonal_patterns.py` → `weekday_index()`, `monthly_index()`
- `models/growth_scenarios.py` → `generate_forecast()`

### Stappenplan
1. Bepaal de baseline: werkelijke omzet basisjaar + extrapolatie ontbrekende maanden.
2. Bereken seizoensindexen (weekdag, maand) op basis van gecorrigeerde data.
3. Kies groeipercentage en kostenstijging (uit elasticiteitsanalyse of management-target).
4. Genereer dag-/week-/maandforecast.

### Valkuilen
- Extrapolatie van ontbrekende maanden met vlak gemiddelde onderschat seizoenspieken. Gebruik maandindex.
- Weekdag × maand interactie kan dubbeltelling veroorzaken; normaliseer de gecombineerde index.
- De forecast veronderstelt dat het komende jaar dezelfde patronen volgt. Grote marktveranderingen (nieuwe concurrent, prijsverhoging) worden niet meegenomen.

### Minimale data
12 maanden dagelijks (basisjaar), liefst 2-3 jaar voor robuustere patronen.

---

## 4. Forecast-validatie: "Klopt mijn model?"

### Methode
Temporal backtest + foutmaten.

### Modules
- `models/validation.py` → `temporal_backtest()`, `accuracy_metrics()`

### Stappenplan
1. Splits data: train op jan–aug, test op sept–nov (of andere split).
2. Gebruik het forecastmodel om de testperiode te voorspellen.
3. Bereken MAE, MAPE, RMSE.
4. MAPE < 10% = uitstekend; 10-20% = goed; 20-30% = redelijk; > 30% = onvoldoende.

### Valkuilen
- Eén split is geen echte cross-validatie. Ideaal: rolling window (bijv. train op 9 mnd, test op 1, schuif door).
- Seizoensbreuk in het splitpunt: als sept structureel anders is dan aug, meet je seizoenseffect in plaats van modelkwaliteit.
- MAPE is gevoelig voor dagen met lage omzet (1 slechte dag kan MAPE exploderen).

### Minimale data
8+ maanden train + 3 maanden test.

---

## 5. Data-opschoning: "Zitten er rare maanden in mijn data?"

### Methode
Outlierdetectie + correctie.

### Modules
- `models/outlier_correction.py` → `detect_outliers()`, `correct_outliers()`

### Stappenplan
1. Draai `detect_outliers()` met z-score methode (threshold 2.0).
2. Beoordeel de gevonden outliers: zijn het incidenten (websitestoring, foutieve data) of structureel (vakantieseizoen)?
3. Kies correctiemethode:
   - **Manual**: als je precies weet waarom (bijv. website 3 dagen plat in juni).
   - **IQR**: als je geen domeinkennis hebt, maar extreme waarden wilt afvlakken.
   - **Z-score**: als je normaalverdeling veronderstelt (dagcijfers zijn dat vaak niet).
4. Pas correctie alleen toe op **patronen**, niet op de **baseline**.

### Valkuilen
- Black Friday, Sinterklaas, zomervakantie zijn **geen outliers** — het zijn terugkerende patronen.
- Overcorrectie verwijdert juist de informatie die je nodig hebt voor seizoensmodellering.
- Altijd de baseline op werkelijke data houden; alleen patronen corrigeren.

### Minimale data
12 maanden dagelijks.

---

## 6. Historische patronen: "Wat zijn structurele trends?"

### Methode
Year-on-year + seizoensdecompositie.

### Modules
- `models/seasonal_patterns.py` → `year_on_year()`, `decompose()`, `quarterly_summary()`

### Stappenplan
1. Laad 2-3 jaar dagelijkse data.
2. Bereken YoY-groei op basis van gemiddeld dagcijfer.
3. Vergelijk seizoenspatronen per jaar: verschuiven de pieken?
4. Gebruik 2-3 jarig gemiddelde voor maandpatronen (stabieler dan 1 jaar).

### Valkuilen
- YoY-groei op onvolledige jaren (bijv. 310 dagen) geeft een vertekend beeld. Gebruik gemiddeld dagcijfer, niet totalen.
- Als het bedrijf fundamenteel veranderd is (nieuw productaanbod, prijswijziging), zijn oude patronen minder relevant.

### Minimale data
2+ jaar dagelijks.

---

## 7. Marktverificatie: "Is mijn forecast plausibel?"

### Methode
Impression share + concurrentie-analyse.

### Modules
Niet als module in de toolkit (data is platform-specifiek), maar het concept:
1. Bereken eigen impression share vs concurrenten.
2. Schat marktvolume: eigen impressions / eigen share.
3. Vergelijk jaarlijkse groei in marktvolume met je omzetforecast.

### Wanneer
- Altijd als laatste stap: plausibiliteitscheck.
- Als de forecast > 20% groei voorspelt, is marktverificatie essentieel.

---

## Samenvattende keuzematrix

| Data beschikbaar | Scenario | Aanbevolen modules |
|------------------|----------|--------------------|
| 12+ mnd dagelijks + platform | Volledig | Alle 7 modules |
| 12+ mnd dagelijks, geen platform | Jaarforecast | baseline + patterns + scenarios |
| 6-12 mnd dagelijks | Budgetplanning | elasticity + scenarios |
| 3-6 mnd dagelijks | Verkenning | correlation + elasticity (simple) |
| Alleen maandtotalen | Quick estimate | baseline + scenarios (geen patronen) |
| < 3 mnd | Onvoldoende | Verzamel meer data |

---

## Aanbevolen volgorde per kwartaal

1. **Q1**: Volledige pipeline draaien voor jaarforecast. Baseline vaststellen.
2. **Q2**: Eerste backtest: vergelijk Q1-actuals met forecast. Herbereken elasticiteit.
3. **Q3**: Halfjaarlijkse evaluatie. Pas scenario's aan als nodig. Outliercheck.
4. **Q4**: Voorbereiding volgend jaar. Nieuwe historische patronen berekenen. Nieuwe forecast genereren.
