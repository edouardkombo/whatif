from pathlib import Path
import sqlite3, json, time

DDL = '''
CREATE TABLE IF NOT EXISTS runs(
  run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT,
  project_hash TEXT,
  config_hash TEXT,
  cli_args_json TEXT
);
CREATE TABLE IF NOT EXISTS logic_maps(
  lmh TEXT PRIMARY KEY,
  file_path TEXT,
  payload_json TEXT,
  created_at TEXT
);
'''
def init_db(path: str):
  p = Path(path)
  conn = sqlite3.connect(p)
  c = conn.cursor()
  c.executescript(DDL)
  conn.commit()
  return conn

def save_logic_map(conn, lmh: str, file_path: str, payload: dict):
  c = conn.cursor()
  c.execute("INSERT OR REPLACE INTO logic_maps(lmh,file_path,payload_json,created_at) VALUES (?,?,?,?)",
            (lmh, file_path, json.dumps(payload), time.strftime("%Y-%m-%dT%H:%M:%SZ")))
  conn.commit()
