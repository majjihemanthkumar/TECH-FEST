"""Migration script to cleanly update poly_techfest.db with Andhra Pradesh master data,
replacing old Karnataka zones, districts, institutions, events, and user profiles.
"""
import sqlite3
import shutil
import os
from datetime import datetime

DB_PATH = "poly_techfest.db"
BACKUP_PATH = f"backups/poly_techfest_backup_before_ap_migration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"

def run_migration():
    if not os.path.exists("backups"):
        os.makedirs("backups")

    print(f"Creating backup of {DB_PATH} to {BACKUP_PATH}...")
    shutil.copy2(DB_PATH, BACKUP_PATH)
    print("Backup created successfully.")

    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    # 1. Update the 6 Zones for Edition 1
    # Standard AP Competition Zones
    ap_zones = [
        (1, "BC", "Vijayawada Central Zone"),
        (2, "BN", "Kakinada / Godavari Zone"),
        (3, "BS", "Tirupati Zone"),
        (4, "MY", "Rayalaseema / Kurnool Zone"),
        (5, "NZ", "Visakhapatnam Zone"),
        (6, "CZ", "Guntur Zone"),
    ]

    for z_id, code, name in ap_zones:
        cur.execute(
            "UPDATE zones SET code = ?, name = ? WHERE id = ?",
            (code, name, z_id)
        )
        print(f"Updated Zone {z_id}: {code} - {name}")

    # Remove obsolete Karnataka zones (IDs 7, 8, 9, 10)
    cur.execute("DELETE FROM zones WHERE id IN (7, 8, 9, 10)")
    print("Deleted obsolete Karnataka zones 7, 8, 9, 10.")

    # 2. Districts: 26 Official Districts of Andhra Pradesh mapped across the 6 Zones
    # Define mapping: (name, zone_id, state)
    ap_districts = [
        # Zone 1 (BC - Vijayawada Central Zone)
        ("NTR", 1),
        ("Krishna", 1),
        # Zone 2 (BN - Kakinada / Godavari Zone)
        ("Kakinada", 2),
        ("East Godavari", 2),
        ("Dr. B.R. Ambedkar Konaseema", 2),
        ("West Godavari", 2),
        ("Eluru", 2),
        # Zone 3 (BS - Tirupati Zone)
        ("Tirupati", 3),
        ("Chittoor", 3),
        ("Sri Potti Sriramulu Nellore", 3),
        ("Annamayya", 3),
        # Zone 4 (MY - Rayalaseema / Kurnool Zone)
        ("Kurnool", 4),
        ("Nandyal", 4),
        ("Ananthapuramu", 4),
        ("Sri Sathya Sai", 4),
        ("YSR Kadapa", 4),
        # Zone 5 (NZ - Visakhapatnam Zone)
        ("Visakhapatnam", 5),
        ("Vizianagaram", 5),
        ("Srikakulam", 5),
        ("Anakapalli", 5),
        ("Parvathipuram Manyam", 5),
        ("Alluri Sitharama Raju", 5),
        # Zone 6 (CZ - Guntur Zone)
        ("Guntur", 6),
        ("Bapatla", 6),
        ("Palnadu", 6),
        ("Prakasam", 6),
    ]

    # Delete existing non-staging districts
    cur.execute("DELETE FROM districts WHERE id != 36")
    print("Cleaned up old non-staging districts.")

    # Re-insert the 26 AP districts
    district_map = {}
    for idx, (dist_name, z_id) in enumerate(ap_districts, start=1):
        cur.execute(
            "INSERT INTO districts (id, zone_id, name, state) VALUES (?, ?, ?, ?)",
            (idx, z_id, dist_name, "Andhra Pradesh")
        )
        district_map[dist_name] = idx
        print(f"Inserted District {idx}: {dist_name} -> Zone {z_id}")

    # Ensure staging district (ID 36) has state='Andhra Pradesh'
    cur.execute("UPDATE districts SET state = 'Andhra Pradesh' WHERE id = 36")

    # 3. Institutions: Update to authentic Andhra Pradesh Polytechnics
    # GPT01: Government Polytechnic, Vijayawada (District: NTR, Zone: BC)
    ntr_id = district_map["NTR"]
    cur.execute(
        """
        UPDATE institutions
        SET name = 'Government Polytechnic, Vijayawada',
            address = 'Near Benz Circle, Vijayawada - 520008',
            district_id = ?
        WHERE id = 1
        """,
        (ntr_id,)
    )
    print("Updated Institution 1: Government Polytechnic, Vijayawada")

    # GPT02: Government Polytechnic, Visakhapatnam (District: Visakhapatnam, Zone: NZ)
    vizag_id = district_map["Visakhapatnam"]
    cur.execute(
        """
        UPDATE institutions
        SET name = 'Government Polytechnic, Visakhapatnam',
            address = 'Kancharapalem, Visakhapatnam - 530007',
            district_id = ?
        WHERE id = 2
        """,
        (vizag_id,)
    )
    print("Updated Institution 2: Government Polytechnic, Visakhapatnam")

    # Add other AP polytechnics if not already present
    extra_polytechnics = [
        (5, 1, district_map["Guntur"], "GPT03", "Government Polytechnic, Guntur", "Nallapadu, Guntur - 522005", 1),
        (6, 1, district_map["Tirupati"], "GPT04", "Government Polytechnic, Tirupati", "Chandragiri Road, Tirupati - 517502", 1),
        (7, 1, district_map["Kurnool"], "GPT05", "Government Polytechnic, Kurnool", "B. Camp, Kurnool - 518002", 1),
        (8, 1, district_map["Kakinada"], "GPT06", "Government Polytechnic, Kakinada", "Main Road, Kakinada - 533003", 1),
    ]

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    for p_id, ed_id, d_id, code, name, addr, active in extra_polytechnics:
        existing = cur.execute("SELECT id FROM institutions WHERE id = ?", (p_id,)).fetchone()
        if not existing:
            cur.execute(
                """
                INSERT INTO institutions (id, edition_id, district_id, code, name, address, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (p_id, ed_id, d_id, code, name, addr, active, now_str)
            )
            print(f"Inserted Institution {code}: {name}")

    # Ensure departments for GPT02 exist
    dept_cs_2 = cur.execute("SELECT id FROM departments WHERE institution_id = 2 AND code = 'CS'").fetchone()
    if not dept_cs_2:
        cur.execute(
            "INSERT INTO departments (institution_id, code, name) VALUES (2, 'CS', 'Computer Science & Engineering')"
        )
        cur.execute(
            "INSERT INTO departments (institution_id, code, name) VALUES (2, 'EC', 'Electronics & Communication Engineering')"
        )
        cur.execute(
            "INSERT INTO departments (institution_id, code, name) VALUES (2, 'ME', 'Mechanical Engineering')"
        )
        cur.execute(
            "INSERT INTO departments (institution_id, code, name) VALUES (2, 'CE', 'Civil Engineering')"
        )
        print("Created departments for GPT02 (Visakhapatnam).")

    # 4. Events: Update event names
    cur.execute(
        "UPDATE events SET name = 'Vijayawada Central Zonal Poly Techfest 2026' WHERE id = 1"
    )
    print("Updated Event 1: Vijayawada Central Zonal Poly Techfest 2026")

    # 5. Users: Update Karnataka references to Andhra Pradesh
    cur.execute(
        "UPDATE users SET full_name = 'Dr. K. V. Ramana (Principal)' WHERE id = 4"
    )
    cur.execute(
        "UPDATE users SET full_name = 'Dr. M. Venkata Rao (Hosting Principal)' WHERE id = 5"
    )
    print("Updated User 4 & User 5 names.")

    # 6. Notifications: Clean up any old Karnataka text & email references
    cur.execute(
        """
        UPDATE notifications
        SET body = REPLACE(body, 'Government Polytechnic, Bangalore', 'Government Polytechnic, Vijayawada')
        WHERE body LIKE '%Government Polytechnic, Bangalore%'
        """
    )
    cur.execute(
        """
        UPDATE notifications
        SET recipient_email = REPLACE(recipient_email, '@karnataka.gov.in', '@dte.ap.gov.in')
        WHERE recipient_email LIKE '%@karnataka.gov.in%'
        """
    )
    print("Cleaned up notifications table.")

    con.commit()
    con.close()
    print("=== Database Migration to Andhra Pradesh Complete! ===")

if __name__ == "__main__":
    run_migration()
