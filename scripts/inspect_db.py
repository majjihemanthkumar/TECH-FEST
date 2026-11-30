import sqlite3

conn = sqlite3.connect('poly_techfest.db')
c = conn.cursor()
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
for t in sorted(tables):
    cnt = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"{t:32}: {cnt} rows")

print("\nEditions:")
for row in c.execute("SELECT id, code, name, is_active FROM editions").fetchall():
    print(" ", row)

print("\nZones:")
for row in c.execute("SELECT id, edition_id, code, name FROM zones").fetchall():
    print(" ", row)

print("\nInstitutions:")
for row in c.execute("SELECT id, code, name, district_id FROM institutions").fetchall():
    print(" ", row)

print("\nUsers:")
for row in c.execute("SELECT id, email, full_name, role, is_active, institution_id FROM users").fetchall():
    print(" ", row)

print("\nProjects:")
for row in c.execute("SELECT id, project_code, title, status FROM projects").fetchall():
    print(" ", row)
