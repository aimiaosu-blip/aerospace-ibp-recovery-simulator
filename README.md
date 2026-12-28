# Aerospace IBP & Recovery Planning Simulator

**AeroPlan Manufacturing — an entirely fictional aerospace OEM.** A reproducible Python and SQL portfolio project that turns a Week-10 disruption into a finite production plan, an evidence trail, and a cost-aware recovery decision.

> **Synthetic data only.** No Airbus, airline, supplier, customer, confidential, or external operational data is used. Product names, capacities, routes, costs and demand are invented. This is an independent learning project demonstrating SAP IBP-style planning concepts; it does **not** run SAP IBP, reproduce Airbus processes, or imply affiliation or certification.

## Start here

- **Decision maker:** [generated executive brief](artifacts/executive_insights.md) and [scenario comparison](artifacts/csv/scenario_evaluation.csv).
- **Recruiter:** start with the business question below and the [generated executive brief](artifacts/executive_insights.md).
- **Technical reviewer:** [model and KPI methodology](docs/methodology.md), [tests](tests/test_simulator.py), [SQL analytics](sql/analytics.sql).
- **Dashboard builder:** [four-page Power BI specification](powerbi/dashboard_spec.md), [DAX measures](powerbi/measures.dax), [theme](powerbi/theme.json).
- **Interactive control tower:** download [artifacts/control_tower.html](artifacts/control_tower.html) and open it in a browser (no installation or network). Play the 26-week timeline, jump to the disruption / receipt-gap weeks, switch recovery policies, inspect component balances, and compare all five strategies. The isometric supply-network animation is illustrative and synchronized with the validated weekly SQL/CSV facts; it is a standalone Power BI-style web report, not a native PBIX.
- **Quick visual:** open [artifacts/index.html](artifacts/index.html) locally in a browser. GitHub displays HTML source; download/clone to view. This generated HTML report is separate from the Power BI specification. No `.pbix` is claimed or included.

![Synthetic scenario OTIF comparison](artifacts/scenario_otif.svg)

## The business question

How should a planner protect aircraft deliveries when a critical source loses capacity while narrow-body demand rises—without inventing new suppliers or ignoring the factory's limits?

The experiment covers AP-100 narrow-body single-aisle, AP-200 medium-body and AP-300 wide-body long-range aircraft over **26 weekly execution/replanning cycles**. Customer orders, forecast uncertainty, component availability, manufacturing and transportation lead times, existing source capacity and final assembly line (FAL) hours are balanced together.

Planning scope is explicit: select transport mode, allocate volume within an **already qualified** secondary source's fixed capacity, and resequence assembly. There is no procurement, supplier creation, qualification, vendor evaluation, technical component assessment, negotiation or sourcing workflow.

## Run in under a minute

Requires Python **3.9+** with SQLite window-function support (SQLite 3.25+). The runtime and tests use only the Python standard library. No credentials, network, paid API or package installation is required.

```bash
git clone https://github.com/aimiaosu-blip/aerospace-ibp-recovery-simulator.git
cd aerospace-ibp-recovery-simulator
python3 -m aeroplan --seed 42 --output artifacts
python3 -m unittest discover -s tests -v
```

If using the local delivery before publication, enter the supplied repository directory and run the last two commands. On Windows use `python` in place of `python3` if needed. Avoid Python's `-O` switch: validation uses assertions.

The run generates eight requested datasets plus supporting dimensions and result facts, executes an undisrupted reference and five alternatives, validates every plan, builds `artifacts/aeroplan.sqlite`, exports SQL views to CSV, and writes the executive brief, root-cause evidence, sensitivity results and local HTML summary. Re-running replaces generated outputs deterministically. SHA-256 hashes of all CSV files are in `artifacts/manifest.json`.

```bash
# Test another demand/forecast seed without changing the committed reference run:
python3 -m aeroplan --seed 101 --output scratch/seed101
# Optional SQLite CLI (not needed by Python):
sqlite3 artifacts/aeroplan.sqlite 'SELECT * FROM weekly_kpi WHERE scenario=0 AND week>=10;'
```

## End-to-end IBP workflow

```mermaid
flowchart LR
    A[Seeded synthetic master data] --> B[Orders and forecast consensus]
    B --> C[Lead-time-aware source releases]
    A --> C
    C --> D[Finite weekly assembly scheduling]
    D --> E[Undisrupted reference]
    E --> F[Week 10 capacity loss and demand uplift]
    F --> G[Material and FAL exception ledger]
    G --> H[Root causes and counterfactuals]
    H --> I[Recovery scenarios 0 to 4]
    I --> J[Feasibility and conservation checks]
    J --> K[SQLite CTE and window analytics]
    K --> L[Weighted decision and sensitivity]
    L --> M[Executive brief and Power BI exports]
    M --> N[Weekly review and reprioritization]
    N -. policy feedback .-> D
```

## Reference, disruption and recovery

The reference is scenario **-1**, not scenario 0. Scenario 0 receives the disruption but takes no recovery action. All five recovery alternatives face the **same disrupted orders** and share reference execution through Week 9.

At Week 10, the primary airframe source's **available** release capacity falls by **40% for four weeks**. The fixed master remains unchanged. AP-100 demand due in Weeks 10–26 rises by approximately **15%**, using cumulative integer rounding because fractional aircraft cannot be delivered. Extra orders become known at Week 10. A three-week manufacturing lead time plus two-week standard transportation time carries the supplier shortfall to receipts in Weeks 15–18.

|Scenario|Permitted planner action|Limits retained|
|---|---|---|
|0 — No action|Continue committed release policy and due-date scheduling|All source, material, FAL and transport constraints|
|1 — Expedite|Use the existing one-week express lane for critical releases from Week 10|Express lane capacity; no manufacture-time reduction or extra supply|
|2 — Existing secondary allocation|Reallocate lost primary volume and incremental airframe need to S-A2|Already qualified, four shipsets/week, existing lead time|
|3 — Reschedule|Prioritize due/backlog orders by priority; prebuild known orders up to two weeks early when resources remain|No overtime, new line, extra material or master changes|
|4 — Integrated|Combine the three approved planning levers|Same individual limits and cost rules|

The decision framework weighs **OTIF 30%, backlog exposure reduction 25%, inventory stability 15%, incremental recovery cost 20%, operational risk 10%**. Scores use transparent benefit/cost normalization; service-first and cost-cautious sensitivity profiles are also calculated. No winning scenario or outcome is hardcoded. [The generated brief](artifacts/executive_insights.md) is the source of current seed-specific numbers.

The experiment exposes a useful trade-off: prioritization may improve the share of orders delivered on time without reducing total aircraft backlog. Faster transportation shifts receipt timing but cannot replace lost component volume. Existing secondary allocation helps volume, yet residual engine/avionics or FAL constraints can still prevent full recovery.

## Model assumptions and boundaries

- **Time:** 26 fixed weekly buckets, rolled forward one week at a time with inventory and unfinished orders carried forward. This is a bounded experiment with a shrinking remaining horizon, not an indefinitely extended 26-week horizon. Future forecast vintages are archived; the committed supply schedule uses vintage 1.
- **Demand:** one aircraft per order, all original orders known at Week 1. Forecast and booked orders are consumed by `max(booked, rounded forecast)` per product-week, never added together. Firm orders drive delivery eligibility; excess forecast supply can remain as inventory.
- **Assembly:** one bucket per aircraft; three families share one hour-based FAL pool. The duration and BOM are deliberately simplified planning abstractions, not engineering representations. Delivery occurs at assembly completion; early completion is accepted as on time.
- **Supply:** homogeneous components, no substitution, quality loss or yield uncertainty. Weekly release capacity is a simplified throughput constraint, not detailed upstream shop-floor scheduling. Pre-horizon pipeline releases are explicitly recorded; no receipt can precede manufacturing plus transportation lead time.
- **Control:** masters remain fixed. Source availability changes only through the disruption event. No spontaneous overtime, supplier expansion or expedited manufacturing.
- **Planning algorithm:** deterministic feasible greedy heuristic. It proves the returned plan respects modeled constraints; it does not prove global optimality.
- **Costs:** fictional incremental USD only; no total aircraft margin, procurement spend, holding cost or missed-delivery penalty model. Operational risk is an explicit proxy, not a failure probability.
- **Horizon:** unfilled orders are retained as ending backlog and count against OTIF. Delays on open orders are censored at Week 26. Stock coverage is blank when no remaining future demand denominator exists.

See [methodology](docs/methodology.md) for equations, tie-break rules, time ordering, causal limits and extension ideas.

## Dataset dictionary

All files are regenerated under `artifacts/csv/` and are also SQLite tables/views.

|Requested dataset|Grain / key|What it contains|
|---|---|---|
|`customer_orders`|Original `order_id`|Family, unit quantity, due week, priority, information availability|
|`demand_forecast`|Vintage × target week × family|Seeded fractional forecast with archived weekly vintages|
|`aircraft_bom`|Family × component|Fixed integer consumption per aircraft|
|`suppliers`|Supplier ID|Component, qualification, fixed release capacity, manufacturing lead time|
|`inventory`|Component|Opening on-hand and target coverage|
|`production_capacity`|Week|Shared FAL available hours and ramp-up|
|`production_plan`|Scenario × week × family|Feasible output, demand, backlog, reference deviation, due-order service|
|`transportation`|Supplier|Fixed standard/express lead times and express lane capacity|

Supporting facts: `supply_shipments`, `material_balance`, `order_fulfillment`, `capacity_execution`, `planning_exceptions`, `scenario_metrics`, `scenario_evaluation`. Dimensions: products, components, weeks, release weeks, scenarios. SQL views include rolling four-week OTIF/WAPE, prioritized order risk, source utilization and exception reporting. [Full grains, fields, units and relationships](docs/data_dictionary.md).

## KPI methodology at a glance

|KPI|Definition / caution|
|---|---|
|OTIF|Complete one-aircraft orders delivered by due week / all orders due in the evaluation horizon; early delivery accepted|
|Backlog|Cumulative due orders minus deliveries of those due orders; do not sum week-end snapshots to get ending backlog|
|Backlog exposure|Sum of weekly backlog = aircraft-weeks; used for recovery scoring|
|Capacity utilization|Used FAL hours / available FAL hours; shared capacity is stored once per scenario-week|
|Plan adherence|`max(0, 1 − sum(abs(actual − reference)) / sum(reference))` across family-week buckets|
|Inventory coverage|Closing units / average BOM demand over the next up-to-four remaining weeks; unknown orders excluded|
|WAPE|Sum absolute vintage-1 forecast errors / sum synthetic booked demand, including uplift after announcement|
|Inventory stability|Inverse of one plus coverage variability plus mean absolute distance from target coverage|
|Recovery cost|Express cost + secondary allocation cost + applicable resequencing proxy cost|
|Operational risk|Documented blend of late/open service exposure and execution complexity; see methodology|

Demand overload is a diagnostic exception, **not an infeasible executed plan**. Material blocking is measured as order-week events; repeat appearances do not imply distinct orders.

## Validation and SQL evidence

The test suite checks seeded reproducibility, seed sensitivity, conservation of inventory and backlog, BOM consumption, lead times, fixed capacity, express lane limits, frozen history, integer demand uplift, no-event equivalence, complete supplier outage, zero post-event FAL capacity, tie handling, cost-sensitive ranking, deliberate data corruption and SQL/Python reconciliation. The full pipeline is run twice and compared by CSV hashes.

`sql/analytics.sql` demonstrates CTEs, `LAG`, `ROW_NUMBER`, `DENSE_RANK`, rolling `SUM ... ROWS BETWEEN 3 PRECEDING AND CURRENT ROW`, safe ratio denominators, and `UNION ALL` exceptions. Keys receive unique indexes in SQLite. The dashboard uses separate fact grains to avoid multiplying factory capacity across product rows.

## Repository map

```text
aerospace-ibp-recovery-simulator/
├── README.md
├── LICENSE
├── requirements.txt                 # Standard library; no third-party runtime packages
├── Makefile
├── .github/workflows/ci.yml         # Python matrix, tests, regeneration, artifacts
├── aeroplan/
│   ├── __main__.py                  # Reproducible end-to-end CLI
│   ├── config.py                    # Frozen inputs, scenario names and policy weights
│   ├── data.py                      # Seeded master data, forecasts and orders
│   ├── supply.py                    # Finite releases and transport receipts
│   ├── planning.py                  # Weekly feasible scheduling and order fulfillment
│   ├── analysis.py                  # KPIs, root causes, scoring and sensitivity
│   ├── validation.py                # Physical/accounting invariants
│   ├── storage.py                   # CSV, SQLite and hash manifest
│   ├── reporting.py                 # Dynamic memo, SVG and local HTML
│   ├── dashboard.py                 # Build and validate interactive control tower
│   └── dashboard_template.html      # Offline HTML, charts and isometric replay
├── sql/analytics.sql
├── tests/test_simulator.py
├── docs/
│   ├── methodology.md
│   ├── data_dictionary.md
│   └── publishing.md
├── powerbi/
│   ├── dashboard_spec.md
│   ├── measures.dax
│   ├── import_csv.pq
│   └── theme.json
└── artifacts/                      # Generated seed-42 evidence; reproducible
    ├── aeroplan.sqlite
    ├── csv/
    ├── manifest.json
    ├── validation.json
    ├── root_causes.json
    ├── sensitivity.json
    ├── executive_insights.md
    ├── scenario_otif.svg
    ├── index.html
    └── control_tower.html          # Interactive replay, generated from CSVs
```

## Interactive animated control tower

Open `artifacts/control_tower.html` directly from disk. The main simulation command regenerates it along with the existing executive report. To rebuild it from an existing output folder without running the model again:

```bash
python -m aeroplan.dashboard --output artifacts
```

- **Weekly replay:** the 26 weekly snapshots take about 65 seconds at default speed. Select reference or S0–S4, pause, scrub the week slider, and jump to the capacity-loss or first receipt-deficit milestone. Weekly OTIF and rolling four-week OTIF preserve their due-order denominator.
- **Physical network:** procedural isometric suppliers, trucks, material staging, final assembly and aircraft delivery animate alongside separate KPI cards. Truck icons illustrate flow, not the number of real trucks, actual telemetry, detailed routes or engineering geometry. Weekly release and arrival data are distinguished.
- **Material and FAL:** receive, consume and close each component independently; compare primary releases against available and fixed capacity; inspect actual family output and backlog. Shared FAL hours are not replicated across product records.
- **Recovery decision:** compare full-horizon OTIF, ending backlog, backlog exposure, incremental fictional USD and balanced score separately from the selected week. Sensitivity winners come from the generated evidence.

The generator reconciles weekly output, OTIF, backlog, material conservation and arrival quantities to exported facts. The embedded dataset records the source CSV hashes in the manifest. The dashboard itself does not alter the simulated policy, execute planning actions, or substitute for the original Power BI Desktop build specification.

## What this demonstrates

This project provides inspectable evidence of demand–supply balancing, ramp-up capacity planning, time-phased constraint analysis, order-level exception management, scenario governance and executive communication relevant to an aerospace IBP planning role. It is evidence of a synthetic portfolio implementation, **not employment experience, production SAP proficiency, or realized savings**.

Conceptual references (documentation only, not data sources): [SAP supply planning](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/c1fb60cb1e9c49d99ada277ae57e9e6c/66a038fcf40f4f779c6b4696aede83a6.html) and [Microsoft Power BI star-schema guidance](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema).

## Evidence-grounded AI-assisted analytics

The IBP engine remains the quantitative source of truth. After Python/SQL planning,
`aeroplan/insights.py` joins synthetic demand, capacity, material, shipment,
order-exception and scenario records into a structured evidence package. It surfaces
five exception categories: demand/capacity mismatch, material shortage, supply
capacity risk, inventory/backlog coexistence, and recovery trade-offs.

Run the normal CLI above; then inspect:

- `artifacts/exception_evidence.json`: complete candidate explanations, calculated
  source records, composite record IDs, CSV paths and a source SHA-256 digest.
- [Planning interpretation brief](artifacts/ai_insights.md): interpretations shown
  separately from calculated facts, with source IDs and CSV links.
- [Machine-readable brief](artifacts/ai_insights.json): selected insights and the
  actual mode/fallback reason. The HTML report links to both interpretation and evidence.

**Default: deterministic fallback, no LLM inference.** Rule-authored synthesis is
fully runnable offline with no keys or dependencies. It does not claim generative AI.
An optional Ollama adapter lets an already installed local LLM select briefing
priorities from validated candidates. It cannot author text, calculate KPI values,
change scenario rankings or send planning commands. This deliberate restriction
prevents fluent but unsupported conclusions; a valid citation alone would not do so.

```bash
# Optional: requires your own running Ollama and an already installed model.
python3 -m aeroplan --ollama-model YOUR_INSTALLED_MODEL --output scratch/local-ai
```

The adapter sends only synthetic candidate evidence to `127.0.0.1:11434`, bypasses
proxies, and times out after 30 seconds. It uses a bounded sample (first/middle/last
candidate per category, up to four source records each); full evidence stays in the
package. Only unique, known candidate IDs with complete category coverage are
accepted. Unavailable model, malformed output, extra fields or invented IDs trigger
an explicitly labeled fallback. Model output never replaces the factual records or
rule-authored interpretations. A planner still makes the decision.

This supports investigation of fragmented supply-chain information and potential
hidden operational cost drivers. It **does not** estimate total lifecycle cost,
inventory holding cost, delay penalties, realized savings or causal effects beyond
the modeled experiment. See [architecture and trust boundary](docs/architecture.md).

Validation includes exact evidence-to-SQL reconciliation, immutable input/KPI checks,
adversarial model responses, adapter contract tests, offline fallback and seed
sensitivity. Local-model success is tested with a mocked endpoint; actual model
quality is not benchmarked and no live LLM run is claimed.


## Portfolio Complexity & Cost Analytics

**Synthetic independent portfolio project — no Ericsson/company data or realized savings claims.** The new module compares Baseline, Standardization, Consolidation and Global Product Adoption by changing actual component/BOM, supplier, route and inventory masters and rerunning the same finite IBP engine. It measures nine complexity dimensions with configurable weights/scales, a transparent illustrative Cost of Complexity model, and cost–standardization–flexibility–resilience trade-offs. Every portfolio uses the same aircraft demand, disruption and integrated recovery policy.

Run the complete original + portfolio pipeline:

```sh
python -m aeroplan --seed 42 --output artifacts
python -m unittest discover -s tests -v
# Optional JSON coefficient / index overrides:
python -m aeroplan --portfolio-config policy.json --output artifacts-custom
```

Start with [portfolio comparison and trade-offs](artifacts/portfolio/report.md), [HTML report](artifacts/portfolio/index.html), [CSV](artifacts/portfolio/comparison.csv), [assumptions](artifacts/portfolio/assumptions.json) and [evidence](artifacts/portfolio/evidence.json). Full scenario master data and IBP ledgers are in the four subfolders. Methodology defines every formula and proxy: [portfolio methodology](docs/methodology.md#portfolio-complexity--cost-analytics).

Python/SQL remain the quantitative source of truth. The module reuses the existing evidence-linked AI candidate selector: AI can change briefing emphasis only, never KPIs or ranking. Default offline fallback is deterministic. `cost_rank` is a cost-only reporting order, not a multi-objective recommendation; flexibility and resilience are explicitly limited proxies. Lower complexity is not assumed to improve service or total cost.
