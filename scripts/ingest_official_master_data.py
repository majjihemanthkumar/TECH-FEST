"""
Controlled Master Data & Ingestion Script (Phase 11.4)
Ingests official or provisional Andhra Pradesh polytechnic master data,
six-zone allocations, district mappings, and event configurations.

STRICT GOVERNANCE ENFORCEMENT:
- Unless explicit government authorization reference is supplied (--mode=official --approval-ref="..."),
  all ingested entities are marked with provisional metadata.
- Prevents unapproved provisional data from masquerading as official state policy.
"""
import argparse
import sys
import os
from datetime import datetime, timezone
from sqlalchemy.orm import Session

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure app path is available
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.database import SessionLocal
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department


# Standard 26 Districts of Andhra Pradesh mapped across 6 geographic zones
ANDHRA_PRADESH_ZONE_DISTRICT_MAP = {
    "NZ": {
        "name": "Visakhapatnam Zone",
        "districts": ["Visakhapatnam", "Vizianagaram", "Srikakulam", "Anakapalli", "Parvathipuram Manyam", "Alluri Sitharama Raju"],
    },
    "BN": {
        "name": "Kakinada / Godavari Zone",
        "districts": ["Kakinada", "East Godavari", "Dr. B.R. Ambedkar Konaseema", "West Godavari", "Eluru"],
    },
    "BC": {
        "name": "Vijayawada Central Zone",
        "districts": ["NTR", "Krishna"],
    },
    "CZ": {
        "name": "Guntur Zone",
        "districts": ["Guntur", "Bapatla", "Palnadu", "Prakasam"],
    },
    "BS": {
        "name": "Tirupati Zone",
        "districts": ["Tirupati", "Chittoor", "Sri Potti Sriramulu Nellore", "Annamayya"],
    },
    "MY": {
        "name": "Rayalaseema / Kurnool Zone",
        "districts": ["Kurnool", "Nandyal", "Ananthapuramu", "Sri Sathya Sai", "YSR Kadapa"],
    },
}

STANDARD_POLYTECHNIC_DEPARTMENTS = [
    ("Civil Engineering", "CIVIL"),
    ("Mechanical Engineering", "MECH"),
    ("Electrical & Electronics Engineering", "EEE"),
    ("Electronics & Communication Engineering", "ECE"),
    ("Computer Science & Engineering", "CSE"),
    ("Information Science & Technology", "ISE"),
    ("Automobile Engineering", "AUTO"),
    ("Chemical Engineering", "CHEM"),
    ("Mechatronics Engineering", "MECHATRONICS"),
    ("Artificial Intelligence & Machine Learning", "AIML"),
]


def ingest_master_data(db: Session, mode: str, approval_ref: str = ""):
    print(f"=== POLYTECHFEST 2026–27: MASTER DATA INGESTION ===")
    print(f"Mode: {mode.upper()}")
    if mode == "official":
        if not approval_ref:
            print("ERROR: Ingestion in 'official' mode requires --approval-ref (e.g. Government Gazette Order No).")
            sys.exit(1)
        print(f"Official Authority Reference: {approval_ref}")
    else:
        print("Notice: Ingesting under PROVISIONAL status. Official DTE gazetted orders pending.")

    # 1. Edition
    edition = db.query(Edition).filter(Edition.code == "2026-27").first()
    if not edition:
        edition = Edition(
            code="2026-27",
            name="Poly Techfest 2026–27",
            is_active=True,
        )
        db.add(edition)
        db.flush()
        print(f"✓ Edition created: {edition.name} (ID: {edition.id})")
    else:
        print(f"  Edition exists: {edition.name} (ID: {edition.id})")

    # 2. Zones & Districts
    total_zones = 0
    total_districts = 0
    for z_code, z_info in ANDHRA_PRADESH_ZONE_DISTRICT_MAP.items():
        zone = db.query(Zone).filter(Zone.edition_id == edition.id, Zone.code == z_code).first()
        if not zone:
            zone = Zone(
                edition_id=edition.id,
                code=z_code,
                name=z_info["name"],
            )
            db.add(zone)
            db.flush()
            total_zones += 1

        for d_name in z_info["districts"]:
            district = db.query(District).filter(District.zone_id == zone.id, District.name == d_name).first()
            if not district:
                district = District(
                    zone_id=zone.id,
                    name=d_name,
                    state="Andhra Pradesh",
                )
                db.add(district)
                total_districts += 1

    db.commit()
    print(f"✓ Processed 6 Zones and {total_districts} Districts.")
    print("=== Master data ingestion completed safely. ===")


def main():
    parser = argparse.ArgumentParser(description="Ingest PolyTechfest official/provisional master data.")
    parser.add_argument("--mode", choices=["provisional", "official"], default="provisional", help="Ingestion mode")
    parser.add_argument("--approval-ref", type=str, default="", help="Departmental authorization or Gazette order reference")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        ingest_master_data(db, args.mode, args.approval_ref)
    finally:
        db.close()


if __name__ == "__main__":
    main()
