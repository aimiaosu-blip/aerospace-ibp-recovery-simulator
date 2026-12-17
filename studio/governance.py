"""Local workflow demonstration; role arguments are not authentication."""
import json
import sqlite3


class Versions:
    def __init__(self, path):
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS versions(id TEXT PRIMARY KEY,state TEXT,owner TEXT,payload TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,version TEXT,actor TEXT,action TEXT)')
        self.db.commit()

    def save(self, run, actor):
        key, payload=run['run_id'],json.dumps(run,sort_keys=True)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old=self.db.execute('SELECT payload FROM versions WHERE id=?',(key,)).fetchone()
            if old:
                if old[0]!=payload:
                    raise ValueError('Existing snapshot cannot be overwritten')
                return key
            self.db.execute('INSERT INTO versions VALUES (?,?,?,?)',(key,'Draft',actor,payload))
            self.db.execute('INSERT INTO audit(version,actor,action) VALUES (?,?,?)',(key,actor,'created'))
        return key

    def transition(self,key,actor,role,expected,target):
        allowed={('Draft','Submitted'):'planner',('Submitted','Approved'):'approver',('Submitted','Rejected'):'approver',('Approved','Locked'):'approver'}
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row=self.db.execute('SELECT state,owner FROM versions WHERE id=?',(key,)).fetchone()
            if not row or row[0]!=expected:
                raise ValueError('Stale or unknown version')
            if allowed.get((expected,target))!=role or (role=='approver' and row[1]==actor) or (role=='planner' and row[1]!=actor):
                raise PermissionError('Role or separation-of-duties violation')
            if self.db.execute('UPDATE versions SET state=? WHERE id=? AND state=?',(target,key,expected)).rowcount!=1:
                raise ValueError('Concurrent transition')
            self.db.execute('INSERT INTO audit(version,actor,action) VALUES (?,?,?)',(key,actor,target))

    def close(self):
        self.db.close()
