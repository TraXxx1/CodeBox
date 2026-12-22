import sqlite3
import threading
import os
from pathlib import Path
from contextlib import contextmanager


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Database:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = os.environ.get("CODESANDBOX_DB", PROJECT_ROOT / "codesandbox.db")
        self.db_path = str(db_path)
        self.local = threading.local()
        self.init_db()

    def init_db(self):
        with self.get_connection() as conn:
            schema_path = PROJECT_ROOT / "db" / "schema.sql"
            with schema_path.open(encoding="utf-8") as f:
                conn.executescript(f.read())
            columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(submissions)")
            }
            if "public_id" not in columns:
                conn.execute("ALTER TABLE submissions ADD COLUMN public_id TEXT")
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_submissions_public_id "
                "ON submissions(public_id)"
            )
            conn.commit()
    
    @contextmanager
    def get_connection(self):   
        if not hasattr(self.local, 'conn'):
            self.local.conn = sqlite3.connect(self.db_path)
            self.local.conn.row_factory = sqlite3.Row 
        try:
            yield self.local.conn
        except Exception:
            self.local.conn.rollback()
            raise
    
    def execute(self, query, params=()):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query,params)
            conn.commit()
            return cursor
    
    def fetchone(self, query, params=()):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            row = cursor.fetchone()
            if row:
                return dict(row)  
            return None
    
    def fetchall(self, query, params=()):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
         
