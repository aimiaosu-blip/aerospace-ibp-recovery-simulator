# Manufacturing EPM/IBP implementation and delivery

## Implemented architecture

`simulated ERP/CRM CSV → Python validation → immutable batch + SQLite SQL reconciliation → finite monthly planning → financial subledger → budget/forecast variance → evidence diagnostics → HTML/CSV + local version workflow`

The existing `aeroplan` engine, portfolio analysis and optional AI selector remain unchanged and runnable. `studio` is an additive manufacturing planning implementation sharing the repository's standard-library, reproducibility and evidence-bound conventions. It does not reinterpret aircraft data as industrial equipment or silently replace the weekly aircraft engine. The new example contains PUMP/VALVE products and BERLIN/BRNO plants, with a shared resource at each plant.

## Model dictionary and financial policy

Planning grain is version × product × plant × fiscal month. Capacity grain is version × plant × month; it must not be duplicated across product facts. SQL source tables use batch × source record ID and retain raw mapped payloads. `demand_totals` demonstrates SQL aggregation reconciled to Python.

Production is the minimum of material kits, demand plus backlog, and remaining shared hours divided by unit resource hours. Product ID order gives deterministic allocation, not global optimization. One generic material kit per output unit is a simplifying BOM abstraction. Fractional aggregate units are permitted. Multi-component BOM and lead-time-aware supply remain capabilities of the separate original aerospace engine; they are not implemented in this monthly model.

Finished units ship immediately; there is no finished goods inventory. Revenue equals shipments × net price. Material COGS equals shipped units × kit cost; conversion labor is expensed on shipped units and paid immediately. Operating profit deducts both COGS and per-product/plant monthly OPEX. Raw inventory is valued at kit cost. No absorption costing, depreciation, tax, financing, consolidation or FX is claimed.

AR increases by sales and decreases by collections; AP increases by purchased kits and decreases by payments. Future invoices settle after integer monthly lags. All unpaid balances at the actual cutoff are assumed due in the first forecast month because invoice aging is unavailable. This assumption is explicit and must be replaced with an aging schedule for production forecasting. Operating cash flow = collections − material payments − conversion labor − OPEX. Cumulative cash is a change from zero opening cash, not a full balance sheet cash balance.

Inventory, backlog, AR/AP and working capital are closing snapshots; never sum them across months. Revenue, profit and cash flow are period flows. Variance bridge uses budget price for volume effect and actual/forecast quantity for price effect, reconciling exactly to revenue difference.

## Reproducibility and governance

Batch SHA-256 includes mapped source records. Run identity includes input hash, model version, version name and scenario assumptions. Snapshot payloads cannot be overwritten under the same run ID. Source import is transactional and idempotent. Plans are saved only after calculation succeeds. A successful import can exist without a successful forecast run if scenario parameters fail.

The CLI regenerates output files. Keep separate directories for published review packs. Local SQLite workflow supports Draft → Submitted → Approved → Locked or Submitted → Rejected, author/reviewer separation and an audit ledger. It is a demonstration, not production authorization.

## Implementation delivery sequence

|Gate|Deliverable|Acceptance owner|
|---|---|---|
|Discover|Scope, data ownership and business questions|Business sponsor|
|Design|Dimension dictionary, source mapping and financial policy above|FP&A + operations|
|Build|ETL, model, scenario runner, evidence and review workspace|Technical lead|
|Validate|Automated tests plus onboarding UAT checklist|Data owner + planner|
|Enable|Role exercises, training session, issue log|Change lead|
|Release|Version snapshot, run command, rollback to prior output pack|Application owner|

Suggested issue log columns: ID, requirement, expected behavior, observed behavior, severity, owner, resolution, retest evidence. No sign-off or adoption metrics have been invented.

## Scaling boundary and extension path

Independent version runs can be scheduled as jobs, and inputs use explicit dimension keys rather than hardcoded product counts. This is extensible architecture, not proven enterprise scale. SQLite and a local HTML report are suitable for inspectable portfolio runs. Production requires a transactional database, asynchronous workers, authenticated API/UI, tenant isolation, incremental ingestion, telemetry, tested backups, forecast calendar extension and measured concurrency/latency targets. Establish workload-specific benchmarks before claiming production scalability.

## Interactive web service

`python -m studio.server` serves the browser and JSON API on loopback. POST `/api/simulate` validates role, request schema and drivers, calls the finite planning engine, stores the immutable run, and returns financial output/variance/evidence. GET `/api/versions` and `/api/versions/{id}` restore persisted plans. POST `/api/transition` enforces allowed states and reviewer separation. SQLite write transactions serialize snapshot creation and state transitions. Each web snapshot stores its original budget so later source changes cannot alter its comparison.

UI controls disable during requests; errors preserve the previous selected run. Saved-version comparison, dimension filters, role-specific actions and audit display operate on API responses. Server-side validation remains authoritative. The six HTTP integration tests use real ephemeral loopback servers and cover persistence, failure atomicity, roles/states, local request checks and frozen budget comparisons. This is a synchronous local service, not a distributed job queue or authenticated SaaS deployment.
