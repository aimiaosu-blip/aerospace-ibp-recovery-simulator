"""Finite monthly planning and financial subledger; USD, no tax/financing."""
import copy
import hashlib
import json
import math


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def validate(data):
    required = {'products', 'capacity', 'demand', 'actuals'}
    if set(data) != required:
        raise ValueError('Expected products, capacity, demand, actuals')
    specs = {
        'products': (('product', 'plant'), ('price', 'material_cost', 'labor_cost', 'hours', 'opening_inventory', 'opening_ar', 'opening_ap', 'opex', 'collection_lag', 'payment_lag')),
        'capacity': (('plant', 'month'), ('hours',)),
        'demand': (('product', 'plant', 'month'), ('units', 'receipts')),
        'actuals': (('product', 'plant', 'month'), ('demand', 'produced', 'shipped', 'price', 'receipts', 'collections', 'payments')),
    }
    for table, (keys, numbers) in specs.items():
        seen = set()
        for row in data[table]:
            key = tuple(row[k] for k in keys)
            if key in seen:
                raise ValueError('Duplicate key in ' + table)
            seen.add(key)
            for k in numbers:
                n = row[k]
                if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) or n < 0:
                    raise ValueError('Invalid nonnegative number: ' + table + '.' + k)
            if 'month' in row and (not isinstance(row['month'], int) or not 1 <= row['month'] <= 12):
                raise ValueError('month must be 1..12')
    products = {(r['product'], r['plant']) for r in data['products']}
    if not products or not data['demand']:
        raise ValueError('Empty model')
    capacities = {(r['plant'], r['month']) for r in data['capacity']}
    for row in data['demand'] + data['actuals']:
        if (row['product'], row['plant']) not in products or (row['plant'], row['month']) not in capacities:
            raise ValueError('Unknown product/plant or missing capacity')
    for p in data['products']:
        if p['hours'] <= 0:
            raise ValueError('Product hours must be positive')
        for k in ('collection_lag', 'payment_lag'):
            if not isinstance(p[k], int) or not 0 <= p[k] <= 12:
                raise ValueError('Lag must be an integer 0..12')
    for product, plant in products:
        months = sorted(r['month'] for r in data['demand'] if (r['product'], r['plant']) == (product, plant))
        if months != list(range(1, 13)):
            raise ValueError('Each product/plant needs all 12 months')


def plan(data, version='Forecast', cutoff=0, demand_factor=1.0, price_factor=1.0, capacity_factor=1.0):
    """Freeze actual months; recompute future months from actual closing balances.

    One purchased material kit per unit; material receipts constrain production.
    All production ships immediately. Opening stock is raw material, not finished goods.
    Products share plant capacity allocated in stable product-ID order (not optimal).
    """
    validate(data)
    if not isinstance(cutoff, int) or not 0 <= cutoff <= 12:
        raise ValueError('cutoff must be 0..12')
    for factor in (demand_factor, price_factor, capacity_factor):
        if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not math.isfinite(factor) or factor < 0:
            raise ValueError('Scenario factors must be finite and nonnegative')
    snapshot = digest(data)
    assumptions = dict(cutoff=cutoff, demand_factor=demand_factor, price_factor=price_factor, capacity_factor=capacity_factor)
    run_id = digest(dict(snapshot=snapshot, version=version, assumptions=assumptions, model='1.0'))[:20]
    demand = {(r['product'], r['plant'], r['month']): r for r in data['demand']}
    actuals = {(r['product'], r['plant'], r['month']): r for r in data['actuals']}
    capacity = {(r['plant'], r['month']): r['hours'] for r in data['capacity']}
    states, rows, resources = {}, [], []
    for p in data['products']:
        states[p['product'], p['plant']] = dict(stock=p['opening_inventory'], backlog=0., ar=p['opening_ar'], ap=p['opening_ap'], cash=0., sales={}, purchases={})
    for month in range(1, 13):
        available = {plant: hours * (1 if month <= cutoff else capacity_factor) for (plant, m), hours in capacity.items() if m == month}
        used = {plant: 0. for plant in available}
        for p in sorted(data['products'], key=lambda x: (x['plant'], x['product'])):
            key = p['product'], p['plant'], month
            s, d = states[key[:2]], demand[key]
            opening = copy.deepcopy(s)
            actual = month <= cutoff
            if actual:
                if key not in actuals:
                    raise ValueError('Missing actual: ' + str(key))
                a = actuals[key]
                units, receipts, produced, shipped, price = (a[k] for k in ('demand', 'receipts', 'produced', 'shipped', 'price'))
                if produced != shipped:
                    raise ValueError('This model requires same-month shipment of production')
            else:
                units, receipts, price = d['units'] * demand_factor, d['receipts'], p['price'] * price_factor
                produced = shipped = min(s['stock'] + receipts, s['backlog'] + units,
                                           max(0, available[p['plant']] - used[p['plant']]) / p['hours'])
            if produced > s['stock'] + receipts + 1e-8 or shipped > s['backlog'] + units + 1e-8:
                raise ValueError('Actual violates material or demand conservation')
            used[p['plant']] += produced * p['hours']
            if used[p['plant']] > available[p['plant']] + 1e-8:
                raise ValueError('Actual exceeds shared plant capacity')
            revenue, purchases = shipped * price, receipts * p['material_cost']
            s['sales'][month], s['purchases'][month] = revenue, purchases
            if actual:
                collections, payments = a['collections'], a['payments']
            else:
                # Opening outstanding balances are due at the first forecast month;
                # earlier actual vintages have no invoice-level aging in this demo.
                collections = (s['ar'] if month == cutoff + 1 else 0) + (s['sales'].get(month-p['collection_lag'], 0) if month-p['collection_lag'] > cutoff else 0)
                payments = (s['ap'] if month == cutoff + 1 else 0) + (s['purchases'].get(month-p['payment_lag'], 0) if month-p['payment_lag'] > cutoff else 0)
            if collections > s['ar'] + revenue + 1e-8 or payments > s['ap'] + purchases + 1e-8:
                raise ValueError('Cash settlements exceed outstanding balances')
            cogs = shipped * (p['material_cost'] + p['labor_cost'])
            profit = revenue - cogs - p['opex']
            cash_flow = collections - payments - shipped*p['labor_cost'] - p['opex']
            s.update(stock=s['stock']+receipts-produced, backlog=s['backlog']+units-shipped,
                     ar=s['ar']+revenue-collections, ap=s['ap']+purchases-payments, cash=s['cash']+cash_flow)
            rows.append(dict(run_id=run_id, version=version, product=p['product'], plant=p['plant'], month=month,
                basis='Actual' if actual else 'Forecast', currency='USD', demand=units, produced=produced, shipped=shipped,
                price=price, receipts=receipts, opening_inventory=opening['stock'], inventory=s['stock'], backlog=s['backlog'],
                revenue=revenue, cogs=cogs, opex=p['opex'], operating_profit=profit, inventory_value=s['stock']*p['material_cost'],
                ar=s['ar'], ap=s['ap'], collections=collections, payments=payments, purchases=purchases,
                cash_flow=cash_flow, cumulative_cash=s['cash'], working_capital=s['stock']*p['material_cost']+s['ar']-s['ap'],
                source_record_id=d.get('source_record_id', str(key)), actual_source_record_id=actuals[key].get('source_record_id', str(key)) if actual else None))
        resources.extend(dict(run_id=run_id, plant=plant, month=month, available_hours=available[plant], used_hours=used[plant]) for plant in sorted(available))
    return dict(run_id=run_id, model_version='1.0', snapshot_hash=snapshot, assumptions=assumptions, version=version, rows=rows, capacity=resources)


def variances(budget, forecast):
    baseline = {(r['product'], r['plant'], r['month']): r for r in budget['rows']}
    result = []
    for r in forecast['rows']:
        b = baseline[r['product'], r['plant'], r['month']]
        result.append(dict(product=r['product'], plant=r['plant'], month=r['month'], basis=r['basis'],
            revenue_variance=r['revenue']-b['revenue'], volume_effect=(r['shipped']-b['shipped'])*b['price'],
            price_effect=r['shipped']*(r['price']-b['price']), profit_variance=r['operating_profit']-b['operating_profit'],
            working_capital_variance=r['working_capital']-b['working_capital'], budget_run=budget['run_id'], forecast_run=forecast['run_id']))
    return result
