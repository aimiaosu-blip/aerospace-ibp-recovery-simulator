# Enterprise Planning Studio: user onboarding

Independent portfolio implementation using fictional manufacturing data. The Python/SQL model runs locally without paid services or extra Python packages. The HTTP web application supports parameter editing, server-side simulation, version comparison and approvals. Offline HTML exports remain read-only. This is not a deployed multi-user SaaS application.

## Interactive webpage workflow

```sh
python -m studio.server --demo --source studio-input --output studio-web
```

Keep the terminal running and open **http://127.0.0.1:8765**. If port 8765 is occupied, set `--port 8766`. On later starts omit `--demo` to preserve edited source files. Versions persist in `studio-web/studio.sqlite`. Source data is validated at startup; restart after changing source extracts.

1. Keep **Finance planner** selected. Enter a scenario name, actual cutoff, demand/price/capacity multipliers, then click **Run simulation**. A successful response displays a saved Draft, financial outputs and source-linked diagnostics.
2. Change capacity to `0.8` and the name to `Capacity downside`, then run again. Select the first saved version as the **Comparison baseline**. Filters apply to the displayed plan and comparison.
3. Click **Submit for review**. Switch **Demo role** to **Finance reviewer**, then **Approve version** and **Lock version**. The alternative **Reject version** retains a rejected snapshot.
4. Refresh the browser or restart the service. Select a saved version and inspect the persisted audit trail. Re-running identical parameters/name returns the existing version and does not reset its approval status.
5. To revise a locked/rejected plan, switch back to planner, edit the name or assumptions, then run a new version. Existing snapshot contents never change.
6. Try cutoff `4` without April actuals. The error appears in the page; no version is saved. Restore `3` to continue.

All calculations and workflow checks execute server-side. The request uses a per-service token and same-origin/Host checks; the server binds to loopback only. **Demo role switching is not login/authentication**. Do not expose this service publicly. The web diagnostics use evidence-linked rules; optional local LLM prioritization remains available through the CLI.

## Offline exports (optional)

Use Python 3.9+ with SQLite JSON functions. From the repository root:

```sh
python -m studio --demo --source studio-input --output studio-output
python -m unittest discover -s tests -v
```

Open `studio-output/index.html` in a browser. `--demo` overwrites the four synthetic source CSV files; omit it when using your own prepared files. Do not enter confidential company data into this portfolio demo.

1. In **Plan & performance**, select BERLIN and PUMP. Review shipments, ending backlog, operating profit and cash flow. Then clear the product filter: plant capacity is shared, and must not be summed once per product.
2. In **Scenario comparison**, inspect the price/volume bridge. Each month must satisfy `revenue variance = price effect + volume effect`.
3. In **Model & integration**, note the source batch and run IDs. The batch identifies inputs; the run includes scenario factors, cutoff and model version.
4. In **Diagnostics**, expand an interpretation. Verify its numeric evidence in `financial_plan.csv` or `variance.csv`. Inspect `source_record_id` and `actual_source_record_id` against source CSV line numbers.
5. Export the CSVs for review. Money is USD; units are fractional monthly aggregate planning units.

## Role-based exercises

|Role|Task|Evidence of completion|
|---|---|---|
|Data owner|Load source files; inspect `studio.quality.json`; correct a duplicated CRM key|Quality passes, SQL demand totals agree, no duplicate batch|
|Demand planner|Increase demand to 1.25× while keeping supply assumptions fixed|Backlog/capacity impact identified, no impossible shipments|
|Operations planner|Reduce plant capacity through a scenario factor|Output respects shared hours and material availability|
|FP&A analyst|Review price/volume, margin, AR/AP and cash; advance actual cutoff after providing actuals|Frozen history remains unchanged; financial balances reconcile|
|IBP approver|Review evidence, compare outcomes and approve a selected local version|Separate author/reviewer identities and recorded state changes|
|Implementation consultant|Execute acceptance checklist and collect feedback|UAT results, issues, owners and training record|

These are onboarding exercises, not evidence of actual organizational adoption. Record actual attendance and feedback before claiming adoption outcomes.

## Scenario and rolling forecast exercise

```sh
python -m studio --source studio-input --output studio-downside --cutoff 3 --demand-factor 1.25 --price-factor 0.95 --capacity-factor 0.8
```

The factors apply only after the cutoff. Months 1–3 remain actuals. Budget uses the original demand and economic drivers. To advance to cutoff 4, append complete April actuals for every product/plant to `erp_actuals.csv`, then run with `--cutoff 4`. Missing actuals block the run. The portfolio implements rolling reforecast within a 12-month fiscal horizon, not automatic calendar extension beyond the year.

For audit comparisons, retain separate output directories. SQLite retains version snapshots in one directory; CSV and HTML files there represent the latest run and are overwritten on rerun. Source hashes and full run JSON support reproducibility.

## File contracts and error recovery

See `studio/data.py:MAPPINGS` for exact source headers. `--demo` creates working templates.

- `erp_products.csv`: SKU/site, selling price, material kit and conversion cost, resource hours, opening raw kits/AR/AP, monthly OPEX, integer collection/payment months.
- `erp_capacity.csv`: site/period available hours. One row per plant/month.
- `crm_demand.csv`: SKU/site/period demand and scheduled material kit receipts. All 12 months required per product/plant.
- `erp_actuals.csv`: orders, production, shipments, price, material receipts, collections and payments. Closed periods must be complete and physically feasible.

Keys are case-sensitive. Prices/costs/quantities must be finite and nonnegative; product resource hours must be positive. Period is 1–12. Duplicate keys, unknown dimensions and invalid actual balances reject the batch. Failed imports write a quality report without replacing earlier published batches. Correct source files and rerun without `--demo`.

The simulation combines CRM demand with scheduled material receipts in one contract for simplicity. Production connectors should separate system ownership, authentication, incremental extraction, retries and schema evolution.

## Local version workflow

```python
import json
from studio.governance import Versions
run = json.load(open('studio-output/result.json'))['forecast']
versions = Versions('studio-output/studio.sqlite')
key = versions.save(run, 'finance.planner')
versions.transition(key, 'finance.planner', 'planner', 'Draft', 'Submitted')
versions.transition(key, 'finance.reviewer', 'approver', 'Submitted', 'Approved')
versions.transition(key, 'finance.reviewer', 'approver', 'Approved', 'Locked')
versions.close()
```

The author cannot approve their own version. A stale state fails. Saved snapshots cannot be overwritten, even before locking. Rejection is terminal for that run; a changed assumption creates a new run for resubmission. A repeated identical run retains its state. Query the `versions` and `audit` tables to inspect status and history.

Roles here are supplied by the local caller. This demonstrates workflow rules and optimistic transition checks, **not authenticated access control or tamper-proof audit storage**. Production deployment requires identity-bound roles, database permissions, stronger concurrency handling, backups and retention policies.

## Optional AI prioritization

```sh
python -m studio --source studio-input --output studio-ai --ollama-model YOUR_INSTALLED_MODEL
```

Requires a locally running Ollama service and an installed model. Only candidate IDs and interpretations from synthetic evidence are sent to localhost. The model selects known candidates covering all diagnostic categories; it cannot author financial figures, change calculations, or approve a plan. Timeout, malformed output or invented IDs trigger deterministic fallback, explicitly shown in the report.

Automated tests exercise valid and adversarial selectors. They do not demonstrate live model quality or business uplift. Default diagnostics are rule-based; do not describe a default run as live generative AI inference.

## UAT and sign-off checklist

- [ ] Reproduce default run twice and verify identical run IDs and result JSON.
- [ ] Verify opening inventory + receipts − production = closing inventory.
- [ ] Confirm shared used hours never exceed plant capacity.
- [ ] Reconcile price/volume bridge and profit, AR/AP and cash roll-forwards.
- [ ] Confirm higher forecast factors do not change closed months.
- [ ] Reject duplicate input and missing actuals without corrupting existing batches.
- [ ] Review both deterministic and mocked AI paths, including rejected IDs.
- [ ] Submit, approve and lock a version with separate local identities.
- [ ] Record reviewer, date, expected/actual result, defect ID and resolution.

## Troubleshooting

`Import rejected`: open the quality JSON for file/line/error; model-level failures may report line 0. `Missing actual`: supply all closed product/plant periods or lower cutoff. `Actual exceeds shared plant capacity`: reconcile actual calendar hours; do not bypass the validation. `Cash settlements exceed outstanding balances`: check opening AR/AP, historical sales/purchases and settlements. `no such function json_extract`: use a Python/SQLite build with JSON support. `deterministic` AI mode: inspect fallback reason; it is a supported offline mode.
