import sqlite3
from datetime import datetime, timezone

def connect_audit(path="audit.db"):
    log = sqlite3.connect(path, check_same_thread=False)
    log.execute("CREATE TABLE IF NOT EXISTS audit(time_utc, order_id, problem, invoice, action)")
    return log

def record(log, x, action):
    log.execute("INSERT INTO audit VALUES (?,?,?,?,?)",
                (datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M:%S"),
                 x["order_id"], x["type"], x["ref"], action))
    log.commit()

def history(log):
    cur = log.execute("SELECT * FROM audit ORDER BY rowid DESC")
    return [dict(zip([c[0] for c in cur.description], row)) for row in cur]