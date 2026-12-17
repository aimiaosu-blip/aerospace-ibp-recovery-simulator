"""Loopback-only interactive planning service: python -m studio.server --demo."""
import argparse
import json
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .data import demo, ingest
from .engine import plan, variances
from .diagnostics import diagnose
from .governance import Versions

ACTORS = {'finance.planner': 'planner', 'finance.reviewer': 'approver'}


class App:
    def __init__(self, source, output):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.database = self.output / 'studio.sqlite'
        self.data, self.batch = ingest(source, self.database)
        self.budget = plan(self.data, 'Budget')
        self.token = secrets.token_urlsafe(32)
        v = Versions(self.database)
        v.close()

    def list_versions(self):
        with sqlite3.connect(self.database) as db:
            rows = db.execute('SELECT id,state,owner,payload FROM versions ORDER BY rowid DESC').fetchall()
        return [dict(id=key, state=state, owner=owner, name=json.loads(payload)['version'], assumptions=json.loads(payload)['assumptions']) for key,state,owner,payload in rows]

    def detail(self, key):
        with sqlite3.connect(self.database) as db:
            row = db.execute('SELECT state,owner,payload FROM versions WHERE id=?', (key,)).fetchone()
            audit = db.execute('SELECT seq,actor,action FROM audit WHERE version=? ORDER BY seq', (key,)).fetchall()
        if not row:
            raise KeyError('Unknown version')
        run = json.loads(row[2])
        # A snapshot always compares against its own immutable source budget.
        baseline = run.get('comparison_budget', self.budget)
        variance = variances(baseline, run)
        return dict(run=run, state=row[0], owner=row[1], variance=variance,
                    diagnostics=diagnose(run, variance), audit=[dict(seq=s,actor=a,action=t) for s,a,t in audit])

    def simulate(self, body):
        if set(body) != {'actor','name','cutoff','demand_factor','price_factor','capacity_factor'}:
            raise ValueError('Unexpected or missing scenario fields')
        if ACTORS.get(body['actor']) != 'planner':
            raise PermissionError('Only the planner can run scenarios')
        name = body['name']
        if not isinstance(name,str) or not 1 <= len(name.strip()) <= 80:
            raise ValueError('Scenario name must contain 1–80 characters')
        run = plan(self.data, name.strip(), body['cutoff'], body['demand_factor'], body['price_factor'], body['capacity_factor'])
        run['comparison_budget'] = self.budget
        versions = Versions(self.database)
        try:
            key = versions.save(run, body['actor'])
        finally:
            versions.close()
        return self.detail(key)

    def transition(self, body):
        if set(body) != {'id','actor','expected','target'}:
            raise ValueError('Unexpected or missing transition fields')
        actor = body['actor']
        if actor not in ACTORS:
            raise PermissionError('Unknown demo role')
        versions = Versions(self.database)
        try:
            versions.transition(body['id'],actor,ACTORS[actor],body['expected'],body['target'])
        finally:
            versions.close()
        return self.detail(body['id'])


def create_server(app, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body, content_type='application/json'):
            data = (json.dumps(body,allow_nan=False) if content_type=='application/json' else body).encode()
            self.send_response(status)
            self.send_header('Content-Type',content_type+'; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

        def valid_host(self):
            return self.headers.get('Host') in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port))

        def do_GET(self):
            if not self.valid_host():
                return self.respond(403,{'error':'Invalid host'})
            try:
                if self.path=='/api/bootstrap':
                    return self.respond(200,dict(token=app.token, actors=ACTORS, batch=app.batch, versions=app.list_versions()))
                if self.path=='/api/versions':
                    return self.respond(200,app.list_versions())
                if self.path.startswith('/api/versions/'):
                    return self.respond(200,app.detail(self.path[len('/api/versions/'):]))
                files={'/':'web.html','/app.js':'app.js','/app.css':'app.css'}
                if self.path in files:
                    name=files[self.path]
                    kind='text/html' if name.endswith('html') else 'text/javascript' if name.endswith('js') else 'text/css'
                    return self.respond(200,Path(__file__).with_name(name).read_text(),kind)
                self.respond(404,{'error':'Not found'})
            except KeyError:
                self.respond(404,{'error':'Unknown version'})

        def do_POST(self):
            origin=self.headers.get('Origin')
            expected_origin='http://'+self.headers.get('Host','')
            if not self.valid_host() or self.headers.get('X-Studio-Token') != app.token or (origin and origin!=expected_origin):
                return self.respond(403,{'error':'Invalid local request token or origin'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 16384 or self.headers.get('Content-Type')!='application/json':
                    raise ValueError('Expected a small JSON request')
                body=json.loads(self.rfile.read(length),parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite number')))
                if not isinstance(body,dict):
                    raise ValueError('Expected JSON object')
                if self.path=='/api/simulate':
                    result=app.simulate(body)
                elif self.path=='/api/transition':
                    result=app.transition(body)
                else:
                    return self.respond(404,{'error':'Not found'})
                self.respond(200,result)
            except PermissionError as e:
                self.respond(403,{'error':str(e)})
            except (ValueError,KeyError,TypeError) as e:
                self.respond(400,{'error':str(e)})
            except sqlite3.OperationalError:
                self.respond(409,{'error':'Database busy; refresh and retry'})

    return ThreadingHTTPServer(('127.0.0.1',port),Handler)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--source',type=Path,default=Path('studio-input'))
    parser.add_argument('--output',type=Path,default=Path('studio-web'))
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    if args.demo:
        demo(args.source)
    server=create_server(App(args.source,args.output),args.port)
    print('Enterprise Planning Studio: http://127.0.0.1:'+str(server.server_port),flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__=='__main__':
    main()
