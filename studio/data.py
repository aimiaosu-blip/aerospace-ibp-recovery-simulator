"""CSV ERP/CRM simulator and atomic, idempotent SQLite ingestion."""
import csv
import json
import sqlite3
from pathlib import Path
from .engine import digest, validate, plan

# Explicit source-to-target contracts. Integration is file-based simulation only.
MAPPINGS = {
 'erp_products': ('products', {'sku':'product', 'site':'plant', 'selling_price':'price', 'kit_cost':'material_cost', 'conversion_cost':'labor_cost', 'resource_hours':'hours', 'opening_kits':'opening_inventory', 'opening_receivables':'opening_ar', 'opening_payables':'opening_ap', 'monthly_opex':'opex', 'collection_months':'collection_lag', 'payment_months':'payment_lag'}),
 'erp_capacity': ('capacity', {'site':'plant', 'period':'month', 'available_hours':'hours'}),
 'crm_demand': ('demand', {'sku':'product', 'site':'plant', 'period':'month', 'forecast_units':'units', 'scheduled_kits':'receipts'}),
 'erp_actuals': ('actuals', {'sku':'product', 'site':'plant', 'period':'month', 'order_units':'demand', 'output_units':'produced', 'shipment_units':'shipped', 'net_price':'price', 'received_kits':'receipts', 'cash_collected':'collections', 'cash_paid':'payments'}),
}


def demo(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    products = [dict(product=sku, plant=site, price=price, material_cost=price*.35, labor_cost=price*.15,
                     hours=hours, opening_inventory=10, opening_ar=0, opening_ap=0, opex=1000,
                     collection_lag=1, payment_lag=1)
                for sku, site, price, hours in [('PUMP', 'BERLIN', 1000, 2), ('VALVE', 'BERLIN', 500, 1), ('PUMP', 'BRNO', 1000, 2)]]
    data = dict(products=products, capacity=[dict(plant=s, month=m, hours=h) for s,h in [('BERLIN',210),('BRNO',120)] for m in range(1,13)],
                demand=[dict(product=p['product'], plant=p['plant'], month=m, units=60 if m<7 else 70, receipts=62) for p in products for m in range(1,13)], actuals=[])
    base = plan(data)
    # Synthetic actuals are feasible historical executions, with an observed price variance.
    for r in base['rows']:
        if r['month'] <= 3:
            data['actuals'].append(dict(product=r['product'], plant=r['plant'], month=r['month'], demand=r['demand'], produced=r['produced'], shipped=r['shipped'], price=r['price']*.98, receipts=r['receipts'], collections=r['collections']*.98, payments=r['payments']))
    for source, (target, mapping) in MAPPINGS.items():
        with (path/(source+'.csv')).open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(mapping))
            writer.writeheader()
            writer.writerows({src:r[dst] for src,dst in mapping.items()} for r in data[target])


def ingest(source, database):
    source, database = Path(source), Path(database)
    database.parent.mkdir(parents=True, exist_ok=True)
    data, errors = {}, []
    for filename, (table, mapping) in MAPPINGS.items():
        data[table] = []
        try:
            with (source/(filename+'.csv')).open(newline='') as f:
                reader = csv.DictReader(f)
                if reader.fieldnames != list(mapping):
                    raise ValueError('Headers must match the integration contract')
                for line, raw in enumerate(reader, 2):
                    try:
                        row = {}
                        for src, dst in mapping.items():
                            value = raw[src]
                            row[dst] = value.strip() if dst in ('product','plant') else int(value) if dst in ('month','collection_lag','payment_lag') else float(value)
                            if dst in ('product','plant') and not row[dst]:
                                raise ValueError('Blank dimension')
                        row['source_record_id'] = filename+':'+str(line)
                        data[table].append(row)
                    except (ValueError, TypeError, AttributeError) as e:
                        errors.append(dict(file=filename, line=line, error=str(e)))
        except (OSError, ValueError) as e:
            errors.append(dict(file=filename, line=1, error=str(e)))
    if not errors:
        try:
            validate(data)
            plan(data, cutoff=max((r["month"] for r in data["actuals"]), default=0))
        except (ValueError, KeyError) as e:
            errors.append(dict(file='model', line=0, error=str(e)))
    quality = database.with_suffix('.quality.json')
    quality.write_text(json.dumps(dict(status='rejected' if errors else 'passed', errors=errors), indent=2))
    if errors:
        raise ValueError('Import rejected; see '+str(quality))
    batch = digest(data)
    with sqlite3.connect(database) as con:
        con.execute('CREATE TABLE IF NOT EXISTS batches (batch TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        con.execute('INSERT OR IGNORE INTO batches VALUES (?, ?)', (batch, json.dumps(data)))
        for table, rows in data.items():
            # All names come from the fixed mapping, never user SQL identifiers.
            con.execute('CREATE TABLE IF NOT EXISTS '+table+' (batch TEXT, record_id TEXT, payload TEXT, PRIMARY KEY(batch, record_id))')
            con.executemany('INSERT OR IGNORE INTO '+table+' VALUES (?, ?, ?)', [(batch,r['source_record_id'],json.dumps(r)) for r in rows])
        con.execute('CREATE VIEW IF NOT EXISTS demand_totals AS SELECT batch, json_extract(payload, "$.plant") AS plant, SUM(json_extract(payload, "$.units")) AS units FROM demand GROUP BY batch, plant')
        total = con.execute('SELECT SUM(units) FROM demand_totals WHERE batch=?',(batch,)).fetchone()[0]
        if abs(total-sum(r['units'] for r in data['demand'])) > 1e-8:
            raise ValueError('SQL/Python reconciliation failed')
    return data, batch
