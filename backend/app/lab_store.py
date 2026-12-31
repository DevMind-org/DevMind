"""Local demo projects contain an immutable source snapshot and its run history."""

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException


class LabStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS runs(
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    agent TEXT NOT NULL, option TEXT NOT NULL, parents TEXT NOT NULL, status TEXT NOT NULL,
                    output TEXT, error TEXT, started REAL NOT NULL, finished REAL);
                CREATE UNIQUE INDEX IF NOT EXISTS active_run ON runs(project_id) WHERE status='running';
            """)
            db.execute(
                "UPDATE runs SET status='failed', error='Demo server restarted', finished=? WHERE status='running'",
                (time.time(),),
            )

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def projects(self):
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute("SELECT id,name FROM projects ORDER BY rowid DESC")]

    def create(self, name, source):
        project_id = uuid4().hex
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO projects VALUES(?,?,?)", (project_id, name, json.dumps(source)))
        return {"id": project_id, "name": name}

    def source(self, project_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT source FROM projects WHERE id=?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Project unavailable")
        return json.loads(row["source"])

    def history(self, project_id):
        self.source(project_id)
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT * FROM runs WHERE project_id=? ORDER BY rowid DESC", (project_id,)
            )
            return [self.decode(row) for row in rows]

    @staticmethod
    def decode(row):
        result = dict(row)
        result["parents"] = json.loads(result["parents"])
        result["output"] = json.loads(result["output"]) if result["output"] is not None else None
        return result

    def begin(self, project_id, agent, option, parent_ids):
        run_id = uuid4().hex
        previous = []
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for parent_id in parent_ids:
                row = db.execute(
                    "SELECT id,agent,option,status,output FROM runs WHERE id=? AND project_id=?",
                    (parent_id, project_id),
                ).fetchone()
                if not row:
                    raise HTTPException(404, "Selected result is unavailable in this project")
                if row["status"] not in {"completed", "approved"}:
                    raise HTTPException(409, "Only completed or approved results can be reused")
                previous.append(
                    {
                        "run_id": row["id"],
                        "agent": row["agent"],
                        "option": row["option"],
                        "output": json.loads(row["output"]),
                    }
                )
            try:
                db.execute(
                    "INSERT INTO runs(id, project_id, agent, option, parents, status, started) VALUES(?,?,?,?,?,'running',?)",
                    (run_id, project_id, agent, option, json.dumps(parent_ids), time.time()),
                )
            except sqlite3.IntegrityError:
                raise HTTPException(409, "An agent is already running for this project") from None
        return run_id, previous

    def finish(self, run_id, status, output=None, error=None):
        with closing(self.connect()) as db, db:
            db.execute(
                "UPDATE runs SET status=?,output=?,error=?,finished=? WHERE id=? AND status='running'",
                (status, json.dumps(output), error, time.time(), run_id),
            )

    def review(self, project_id, run_id, decision):
        with closing(self.connect()) as db, db:
            updated = db.execute(
                "UPDATE runs SET status=? WHERE project_id=? AND id=? AND status='awaiting_approval'",
                (decision, project_id, run_id),
            )
            if not updated.rowcount:
                raise HTTPException(409, "No pending proposal for this project and run")
