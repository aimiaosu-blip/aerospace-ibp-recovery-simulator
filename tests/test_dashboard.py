"""Dashboard data contract and generation tests."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from aeroplan.__main__ import run
from aeroplan.dashboard import build_dashboard, load_dashboard


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name)
        run(cls.out, 42)
        cls.data = load_dashboard(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_reconciled_replay_and_ranking(self):
        scenarios = {s['id']: s for s in self.data['scenarios']}
        self.assertEqual(len(scenarios), 6)
        self.assertTrue(all(len(s['weeks']) == 26 for s in scenarios.values()))
        self.assertEqual(scenarios[0]['weeks'][-1]['backlog'], 43)
        self.assertEqual(scenarios[4]['weeks'][-1]['backlog'], 18)
        self.assertAlmostEqual(scenarios[0]['metrics']['otif'], 0.5244161359)
        self.assertAlmostEqual(scenarios[4]['metrics']['otif'], 0.8832271762)
        self.assertEqual(scenarios[4]['evaluation']['rank'], 1)
        self.assertEqual(self.data['root']['first_receipt_deficit_week'], 15)
        self.assertEqual(self.data['config']['disruption_week'], 10)
        self.assertTrue(self.data['source_hashes']['csv/weekly_kpi.csv'])

    def test_self_contained_generated_html(self):
        target = self.out / 'control_tower.html'
        self.assertTrue(target.exists())
        first = target.read_bytes()
        self.assertEqual(build_dashboard(self.out).read_bytes(), first)
        doc = first.decode()
        payload = re.search(r'<script type="application/json" id="payload">(.*?)</script>', doc, re.S)
        self.assertEqual(json.loads(payload.group(1)), self.data)
        self.assertNotIn('__AEROPLAN_DATA__', doc)
        self.assertNotRegex(doc, r'<script[^>]+src=')
        self.assertIn('Physical supply network', doc)
        self.assertIn('Full 26-week evaluation', doc)


if __name__ == '__main__':
    unittest.main()
