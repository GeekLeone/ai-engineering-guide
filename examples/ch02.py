import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE ticket(id INTEGER PRIMARY KEY, op TEXT UNIQUE NOT NULL, project TEXT NOT NULL)")

def create(op, project):
    with db:
        cur = db.execute(
            "INSERT INTO ticket(op, project) VALUES (?, ?) ON CONFLICT(op) DO NOTHING",
            (op, project),
        )
        number, old_project = db.execute(
            "SELECT id, project FROM ticket WHERE op = ?", (op,)
        ).fetchone()
        if old_project != project:
            return 409, "参数冲突"
        return (201 if cur.rowcount == 1 else 200), number

for key, project in [("K1", "B"), ("K1", "B"), ("K1", "C"), ("K2", "B")]:
    print(key, project, *create(key, project))
print("总行数", db.execute("SELECT count(*) FROM ticket").fetchone()[0])
db.close()
