"""Behavioral acceptance: conservation, rolling history, ETL and AI boundaries."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from studio.data import demo, ingest
from studio.engine import plan, variances
from studio.diagnostics import diagnose
from studio.governance import Versions
from studio.__main__ import run


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/'input'
        self.db=self.root/'studio.sqlite'
        demo(self.source)
        self.data,self.batch=ingest(self.source,self.db)

    def test_end_to_end_repeatability(self):
        a=run(self.source,self.root/'out')
        b=run(self.source,self.root/'out')
        self.assertEqual(a,b)
        self.assertTrue((self.root/'out/index.html').exists())
        self.assertNotIn('__DATA__',(self.root/'out/index.html').read_text())

    def test_driver_and_financial_conservation(self):
        r=plan(self.data,cutoff=3,demand_factor=1.25,capacity_factor=.7)
        state={ (p['product'],p['plant']):dict(stock=p['opening_inventory'],backlog=0,ar=p['opening_ar'],ap=p['opening_ap'],cash=0) for p in self.data['products']}
        for x in r['rows']:
            s=state[x['product'],x['plant']]
            self.assertAlmostEqual(x['inventory'],s['stock']+x['receipts']-x['produced'])
            self.assertAlmostEqual(x['backlog'],s['backlog']+x['demand']-x['shipped'])
            self.assertAlmostEqual(x['ar'],s['ar']+x['revenue']-x['collections'])
            self.assertAlmostEqual(x['ap'],s['ap']+x['purchases']-x['payments'])
            self.assertAlmostEqual(x['operating_profit'],x['revenue']-x['cogs']-x['opex'])
            self.assertAlmostEqual(x['working_capital'],x['inventory_value']+x['ar']-x['ap'])
            self.assertAlmostEqual(x['cumulative_cash'],s['cash']+x['cash_flow'])
            for k in ('inventory','backlog','ar','ap'):
                self.assertGreaterEqual(x[k],-1e-7)
            s.update(stock=x['inventory'],backlog=x['backlog'],ar=x['ar'],ap=x['ap'],cash=x['cumulative_cash'])
        for c in r['capacity']:
            self.assertLessEqual(c['used_hours'],c['available_hours']+1e-8)

    def test_frozen_actuals_and_zero_capacity(self):
        a=plan(self.data,cutoff=3)
        b=plan(self.data,cutoff=3,demand_factor=2,price_factor=1.4,capacity_factor=0)
        for x,y in zip(a['rows'],b['rows']):
            if x['month']<=3:
                self.assertEqual({k:v for k,v in x.items() if k!='run_id'},{k:v for k,v in y.items() if k!='run_id'})
            else:
                self.assertEqual(y['produced'],0)
                self.assertEqual(y['revenue'],0)
        self.assertNotEqual(a['run_id'],b['run_id'])

    def test_revenue_bridge_reconciles(self):
        b=plan(self.data,'Budget')
        f=plan(self.data,cutoff=3,demand_factor=1.2,price_factor=1.1)
        for row in variances(b,f):
            self.assertAlmostEqual(row['revenue_variance'],row['price_effect']+row['volume_effect'])

    def test_lag_zero_and_long_lag(self):
        for lag in (0,2,12):
            d=copy.deepcopy(self.data)
            for p in d['products']:
                p['collection_lag']=lag
                p['payment_lag']=lag
            r=plan(d)
            for x in r['rows']:
                if lag==0:
                    self.assertAlmostEqual(x['ar'],0)
                    self.assertAlmostEqual(x['ap'],0)
                elif x['month']<=lag:
                    self.assertEqual(x['collections'],0)

    def test_import_idempotency_and_rejection(self):
        ingest(self.source,self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM batches').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM demand').fetchone()[0],36)
        path=self.source/'crm_demand.csv'
        with path.open('a') as f:
            f.write(path.read_text().splitlines()[1]+'\n')
        with self.assertRaises(ValueError):
            ingest(self.source,self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM batches').fetchone()[0],1)
        self.assertEqual(json.loads(self.db.with_suffix('.quality.json').read_text())['status'],'rejected')

    def test_bad_dimensions_numbers_and_actuals(self):
        for mutate in (lambda d:d['demand'][0].update(product='UNKNOWN'),lambda d:d['products'][0].update(hours=0),lambda d:d['demand'][0].update(units=float('nan')),lambda d:d['actuals'][0].update(produced=999,shipped=999)):
            d=copy.deepcopy(self.data)
            mutate(d)
            with self.assertRaises(ValueError):
                plan(d,cutoff=3)
        with self.assertRaises(ValueError):
            plan(self.data,cutoff=4)
        with self.assertRaises(ValueError):
            plan(self.data,demand_factor=float('inf'))

    def test_diagnostics_adversarial_and_valid_model(self):
        r=plan(self.data,cutoff=3,demand_factor=2)
        before=copy.deepcopy(r)
        v=variances(plan(self.data,'Budget'),r)
        bad=diagnose(r,v,lambda _:dict(selected_ids=['invented']))
        self.assertEqual(bad['mode'],'deterministic')
        good=diagnose(r,v,lambda cs:dict(selected_ids=[c['id'] for c in cs]))
        self.assertEqual(good['mode'],'local_llm_prioritization')
        self.assertEqual(r,before)
        for item in good['insights']:
            for ref in item['evidence_ids']:
                self.assertIn(ref,good['sources'])

    def test_version_workflow_and_lock(self):
        v=Versions(self.db)
        self.addCleanup(v.close)
        r=plan(self.data)
        key=v.save(r,'planner')
        v.transition(key,'planner','planner','Draft','Submitted')
        with self.assertRaises(PermissionError):
            v.transition(key,'planner','approver','Submitted','Approved')
        v.transition(key,'reviewer','approver','Submitted','Approved')
        v.transition(key,'reviewer','approver','Approved','Locked')
        with self.assertRaises(ValueError):
            v.transition(key,'reviewer','approver','Approved','Locked')
        r['rows'][0]['revenue']=0
        with self.assertRaises(ValueError):
            v.save(r,'planner')
        self.assertEqual(v.db.execute('SELECT COUNT(*) FROM audit').fetchone()[0],4)
