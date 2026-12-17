"""HTTP integration tests against a real ephemeral loopback server."""
import copy
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from studio.data import demo
from studio.server import App, create_server


class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        demo(self.root/'input')
        self.app=App(self.root/'input',self.root/'out')
        self.server=create_server(self.app,0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.url='http://127.0.0.1:'+str(self.server.server_port)
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.body=dict(actor='finance.planner',name='Browser case',cutoff=3,demand_factor=1.15,price_factor=1.,capacity_factor=1.)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self,path,body=None,headers=None):
        hdr={'Content-Type':'application/json','X-Studio-Token':self.app.token}
        hdr.update(headers or {})
        req=urllib.request.Request(self.url+path,headers=hdr,data=None if body is None else json.dumps(body).encode())
        try:
            with self.opener.open(req) as r:
                raw=r.read().decode()
                return r.status,json.loads(raw) if r.headers['Content-Type'].startswith('application/json') else raw
        except urllib.error.HTTPError as e:
            return e.code,json.loads(e.read())

    def test_http_run_compare_and_freeze(self):
        self.assertEqual(self.request('/')[0],200)
        code,a=self.request('/api/simulate',self.body)
        self.assertEqual(code,200)
        body=dict(self.body,name='Downside',capacity_factor=.8)
        _,b=self.request('/api/simulate',body)
        self.assertLess(sum(r['revenue'] for r in b['run']['rows']),sum(r['revenue'] for r in a['run']['rows']))
        for x,y in zip(a['run']['rows'],b['run']['rows']):
            if x['month']<=3:
                self.assertEqual(x['revenue'],y['revenue'])
        self.assertEqual(len(self.request('/api/versions')[1]),2)
        self.assertEqual(self.request('/api/versions/'+a['run']['run_id'])[1]['run'],a['run'])

    def test_full_approval_and_persistence(self):
        _,created=self.request('/api/simulate',self.body)
        key=created['run']['run_id']
        for expected,target,actor in [('Draft','Submitted','finance.planner'),('Submitted','Approved','finance.reviewer'),('Approved','Locked','finance.reviewer')]:
            code,result=self.request('/api/transition',dict(id=key,actor=actor,expected=expected,target=target))
            self.assertEqual(code,200)
            self.assertEqual(result['state'],target)
        other=App(self.root/'input',self.root/'out')
        self.assertEqual(other.detail(key)['state'],'Locked')
        self.assertEqual(len(other.detail(key)['audit']),4)
        _,same=self.request('/api/simulate',self.body)
        self.assertEqual(same['state'],'Locked')
        self.assertEqual(len(same['audit']),4)

    def test_reject_roles_stale_and_invalid_transition(self):
        _,created=self.request('/api/simulate',self.body)
        key=created['run']['run_id']
        self.assertEqual(self.request('/api/simulate',dict(self.body,actor='finance.reviewer'))[0],403)
        self.assertEqual(self.request('/api/transition',dict(id=key,actor='finance.planner',expected='Draft',target='Approved'))[0],403)
        self.request('/api/transition',dict(id=key,actor='finance.planner',expected='Draft',target='Submitted'))
        self.assertEqual(self.request('/api/transition',dict(id=key,actor='finance.planner',expected='Draft',target='Submitted'))[0],400)
        code,result=self.request('/api/transition',dict(id=key,actor='finance.reviewer',expected='Submitted',target='Rejected'))
        self.assertEqual((code,result['state']),(200,'Rejected'))

    def test_failures_do_not_save_versions(self):
        for changed in (dict(cutoff=4),dict(demand_factor=-1),dict(name=''),dict(extra=True),dict(price_factor='bad')):
            self.assertEqual(self.request('/api/simulate',dict(self.body,**changed))[0],400)
        self.assertEqual(self.request('/api/versions')[1],[])
        self.assertEqual(self.request('/api/versions/missing')[0],404)

    def test_local_request_boundary(self):
        self.assertEqual(self.request('/api/simulate',self.body,{'X-Studio-Token':'bad'})[0],403)
        self.assertEqual(self.request('/api/simulate',self.body,{'Origin':'https://other.example'})[0],403)
        self.assertEqual(self.request('/api/bootstrap',headers={'Host':'other.example'})[0],403)
        self.assertEqual(self.request('/api/simulate',self.body,{'Origin':self.url})[0],200)

    def test_budget_is_pinned_to_saved_snapshot(self):
        _,created=self.request('/api/simulate',self.body)
        baseline=copy.deepcopy(created['variance'])
        self.app.budget['rows'][0]['revenue']=0
        fetched=self.request('/api/versions/'+created['run']['run_id'])[1]
        self.assertEqual(fetched['variance'],baseline)
