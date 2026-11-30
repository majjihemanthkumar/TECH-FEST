"""Development Database Seed & Onboarding Script for Poly Techfest 2026-27.
NON-PRODUCTION SEED DATA ONLY.

This script is fully idempotent and safe to run multiple times:
- Ensures the active competition edition '2026-27' exists and is active.
- Configures the 6 administrative zones and 26 Andhra Pradesh districts.
- Configures sample development institutions and departments (GPT01, GPT02).
- Prepares development demo accounts for all 8 application roles with documented development credentials.
- Configures ValidatorZone mappings and sample zonal events.
- Never deletes existing user projects, evaluations, or audit records.
"""
from datetime import datetime, timezone, date
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.database import SessionLocal
from app.core.security import hash_password, RoleEnum
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.event import Event, EventTypeEnum
from app.models.validator import ValidatorZone


# Documented development passwords (unique per role, high entropy, dev-only)
DEV_PASSWORDS = {
    "superadmin@polytechfest.in": "SuperAdmin@Dev2026!",
    "nikhilvidhyadhar14@gmail.com": "asdfghjkl;'",
    "admin@polytechfest.in": "Admin@Dev2026!",
    "director@polytechfest.in": "Director@Dev2026!",
    "hos.cs@gpt01.ac.in": "Hos@Dev2026!",
    "principal@gpt01.ac.in": "Principal@Dev2026!",
    "zonal.bc@polytechfest.in": "Zonal@Dev2026!",
    "validator1@polytechfest.in": "Validator@Dev2026!",
    "jury.verma@polytechfest.in": "Jury@Dev2026!",
}


def seed_dev_data():
    db = SessionLocal()
    try:
        print("=" * 70)
        print("POLYTECHFEST 2026–27: IDEMPOTENT DEVELOPMENT DATABASE SEEDING")
        print("=" * 70)

        # 1. Active Edition: '2026-27'
        edition = db.query(Edition).filter(Edition.code == "2026-27").first()
        if not edition:
            print("[+] Creating primary edition: '2026-27'...")
            # Ensure no other edition is currently active
            db.query(Edition).filter(Edition.is_active == True).update({"is_active": False})
            db.flush()
            edition = Edition(code="2026-27", name="Poly Techfest 2026-27", is_active=True)
            db.add(edition)
            db.flush()
        else:
            print("[*] Found existing edition '2026-27'; ensuring is_active=True...")
            if not edition.is_active:
                # Deactivate others before activating this one
                db.query(Edition).filter(Edition.id != edition.id, Edition.is_active == True).update({"is_active": False})
                db.flush()
                edition.is_active = True
                db.flush()

        # 2. Six Administrative Zones of Andhra Pradesh
        zones_data = [
            ("BC", "Vijayawada Central Zone"),
            ("BN", "Kakinada / Godavari Zone"),
            ("BS", "Tirupati Zone"),
            ("MY", "Rayalaseema / Kurnool Zone"),
            ("NZ", "Visakhapatnam Zone"),
            ("CZ", "Guntur Zone"),
        ]
        zones = {}
        for code, name in zones_data:
            z = db.query(Zone).filter(Zone.code == code).first()
            if not z:
                z = Zone(code=code, name=name)
                db.add(z)
                db.flush()
                print(f"[+] Created zone: {code} - {name}")
            zones[code] = z

        # 3. Districts: All 26 Official Districts of Andhra Pradesh mapped across the 6 Zones
        districts_data = [
            # Zone BC: Vijayawada Central Zone
            ("NTR", zones["BC"].id),
            ("Krishna", zones["BC"].id),
            # Zone BN: Kakinada / Godavari Zone
            ("Kakinada", zones["BN"].id),
            ("East Godavari", zones["BN"].id),
            ("Dr. B.R. Ambedkar Konaseema", zones["BN"].id),
            ("West Godavari", zones["BN"].id),
            ("Eluru", zones["BN"].id),
            # Zone BS: Tirupati Zone
            ("Tirupati", zones["BS"].id),
            ("Chittoor", zones["BS"].id),
            ("Sri Potti Sriramulu Nellore", zones["BS"].id),
            ("Annamayya", zones["BS"].id),
            # Zone MY: Rayalaseema / Kurnool Zone
            ("Kurnool", zones["MY"].id),
            ("Nandyal", zones["MY"].id),
            ("Ananthapuramu", zones["MY"].id),
            ("Sri Sathya Sai", zones["MY"].id),
            ("YSR Kadapa", zones["MY"].id),
            # Zone NZ: Visakhapatnam Zone
            ("Visakhapatnam", zones["NZ"].id),
            ("Vizianagaram", zones["NZ"].id),
            ("Srikakulam", zones["NZ"].id),
            ("Anakapalli", zones["NZ"].id),
            ("Parvathipuram Manyam", zones["NZ"].id),
            ("Alluri Sitharama Raju", zones["NZ"].id),
            # Zone CZ: Guntur Zone
            ("Guntur", zones["CZ"].id),
            ("Bapatla", zones["CZ"].id),
            ("Palnadu", zones["CZ"].id),
            ("Prakasam", zones["CZ"].id),
        ]
        districts = {}
        for d_name, z_id in districts_data:
            dist = db.query(District).filter(District.name == d_name).first()
            if not dist:
                dist = District(zone_id=z_id, name=d_name, state="Andhra Pradesh")
                db.add(dist)
                db.flush()
            districts[d_name] = dist

            # Authoritative Seasonal Mapping (ADR-02 / MDM-PHASE-03)
            dzm = db.query(DistrictZoneMapping).filter(
                DistrictZoneMapping.edition_id == edition.id,
                DistrictZoneMapping.district_id == dist.id
            ).first()
            if not dzm:
                dzm = DistrictZoneMapping(
                    edition_id=edition.id,
                    district_id=dist.id,
                    zone_id=z_id
                )
                db.add(dzm)
                db.flush()


        # 4. Institutions: Primary Demo Polytechnics
        inst_1 = db.query(Institution).filter(Institution.code == "GPT01").first()
        if not inst_1:
            inst_1 = Institution(
                edition_id=edition.id,
                district_id=districts["NTR"].id,
                code="GPT01",
                name="Government Polytechnic, Vijayawada",
                address="Near Benz Circle, Vijayawada - 520008"
            )
            db.add(inst_1)
            db.flush()
            print("[+] Created institution: GPT01 - Government Polytechnic, Vijayawada")

        inst_2 = db.query(Institution).filter(Institution.code == "GPT02").first()
        if not inst_2:
            inst_2 = Institution(
                edition_id=edition.id,
                district_id=districts["Visakhapatnam"].id,
                code="GPT02",
                name="Government Polytechnic, Visakhapatnam",
                address="Kancharapalem, Visakhapatnam - 530007"
            )
            db.add(inst_2)
            db.flush()
            print("[+] Created institution: GPT02 - Government Polytechnic, Visakhapatnam")

        # 5. Departments for GPT01
        depts_data = [
            ("CS", "Computer Science & Engineering"),
            ("ME", "Mechanical Engineering"),
            ("CE", "Civil Engineering"),
            ("EC", "Electronics & Communication Engineering"),
        ]
        depts = {}
        for d_code, d_name in depts_data:
            dept = db.query(Department).filter(
                Department.institution_id == inst_1.id,
                Department.code == d_code
            ).first()
            if not dept:
                dept = Department(institution_id=inst_1.id, code=d_code, name=d_name)
                db.add(dept)
                db.flush()
            depts[d_code] = dept

        # 6. Seed/Update User Accounts for all 8 Authenticated Roles
        accounts_to_seed = [
            {
                "email": "superadmin@polytechfest.in",
                "full_name": "State Super Administrator",
                "role": RoleEnum.SUPER_ADMIN.value,
                "password": DEV_PASSWORDS["superadmin@polytechfest.in"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "nikhilvidhyadhar14@gmail.com",
                "full_name": "Nikhil Vidhyadhar",
                "role": RoleEnum.SUPER_ADMIN.value,
                "password": DEV_PASSWORDS["nikhilvidhyadhar14@gmail.com"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "admin@polytechfest.in",
                "full_name": "Techfest Operations Admin",
                "role": RoleEnum.ADMIN.value,
                "password": DEV_PASSWORDS["admin@polytechfest.in"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "director@polytechfest.in",
                "full_name": "State Director [PROVISIONAL DEV-ONLY] (Directorate of Technical Education)",
                "role": RoleEnum.STATE_DIRECTOR.value,
                "password": DEV_PASSWORDS["director@polytechfest.in"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "hos.cs@gpt01.ac.in",
                "full_name": "Dr. S. K. Narayan (HoS Computer Engineering)",
                "role": RoleEnum.HOS.value,
                "password": DEV_PASSWORDS["hos.cs@gpt01.ac.in"],
                "institution_id": inst_1.id,
                "department_id": depts["CS"].id,
                "assigned_zone_id": None,
            },
            {
                "email": "principal@gpt01.ac.in",
                "full_name": "Dr. K. V. Ramana (Principal - GPT01)",
                "role": RoleEnum.PRINCIPAL.value,
                "password": DEV_PASSWORDS["principal@gpt01.ac.in"],
                "institution_id": inst_1.id,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "zonal.bc@polytechfest.in",
                "full_name": "Dr. M. Venkata Rao (Hosting Principal - Central Zone)",
                "role": RoleEnum.ZONAL_PRINCIPAL.value,
                "password": DEV_PASSWORDS["zonal.bc@polytechfest.in"],
                "institution_id": inst_1.id,
                "department_id": None,
                "assigned_zone_id": zones["BC"].id,
            },
            {
                "email": "validator1@polytechfest.in",
                "full_name": "Prof. M. S. Rao (Validator Central)",
                "role": RoleEnum.VALIDATOR.value,
                "password": DEV_PASSWORDS["validator1@polytechfest.in"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
            {
                "email": "jury.verma@polytechfest.in",
                "full_name": "Dr. Anand Verma (External Jury Evaluator)",
                "role": RoleEnum.JURY.value,
                "password": DEV_PASSWORDS["jury.verma@polytechfest.in"],
                "institution_id": None,
                "department_id": None,
                "assigned_zone_id": None,
            },
        ]

        print("\n[*] Synchronizing development demo accounts across 8 roles...")
        seeded_users = {}
        for acc in accounts_to_seed:
            user = db.query(User).filter(User.email == acc["email"]).first()
            p_hash = hash_password(acc["password"])
            if not user:
                user = User(
                    edition_id=edition.id,
                    email=acc["email"],
                    full_name=acc["full_name"],
                    role=acc["role"],
                    password_hash=p_hash,
                    institution_id=acc["institution_id"],
                    department_id=acc["department_id"],
                    assigned_zone_id=acc["assigned_zone_id"],
                    is_active=True,
                )
                db.add(user)
                db.flush()
                print(f"  [+] Created account: {acc['email']} ({acc['role']})")
            else:
                user.password_hash = p_hash
                user.role = acc["role"]
                user.full_name = acc["full_name"]
                user.is_active = True
                if acc["institution_id"] is not None:
                    user.institution_id = acc["institution_id"]
                if acc["department_id"] is not None:
                    user.department_id = acc["department_id"]
                if acc["assigned_zone_id"] is not None:
                    user.assigned_zone_id = acc["assigned_zone_id"]
                db.flush()
                print(f"  [*] Updated account: {acc['email']} ({acc['role']}) with verified dev credentials")
            seeded_users[acc["email"]] = user

        # 7. Validator Zone Mapping for validator1
        val_user = seeded_users["validator1@polytechfest.in"]
        for z_code in ["BC", "BN", "BS"]:
            existing_vz = db.query(ValidatorZone).filter(
                ValidatorZone.user_id == val_user.id,
                ValidatorZone.zone_id == zones[z_code].id
            ).first()
            if not existing_vz:
                vz = ValidatorZone(user_id=val_user.id, zone_id=zones[z_code].id)
                db.add(vz)
                db.flush()
                print(f"  [+] Mapped validator1 to zone {z_code}")

        # 8. Sample Zonal Event (BC Zone)
        sample_event = db.query(Event).filter(
            Event.edition_id == edition.id,
            Event.zone_id == zones["BC"].id,
            Event.event_type == EventTypeEnum.ZONAL.value
        ).first()
        if not sample_event:
            sample_event = Event(
                edition_id=edition.id,
                zone_id=zones["BC"].id,
                event_type=EventTypeEnum.ZONAL.value,
                name="Vijayawada Central Zonal Poly Techfest 2026",
                event_date=date(2026, 11, 20),
                registration_opens_at=datetime(2026, 11, 13, 0, 0, 0, tzinfo=timezone.utc),
                registration_closes_at=datetime(2026, 11, 18, 23, 59, 59, tzinfo=timezone.utc),
                required_jury_count=2
            )
            db.add(sample_event)
            db.flush()
            print("[+] Created sample zonal event: Vijayawada Central Zonal Poly Techfest 2026")

        db.commit()
        print("\n" + "=" * 70)
        print("SEEDING COMPLETED SUCCESSFULLY. ALL 8 DEMO ROLES ARE READY FOR LOGIN.")
        print("=" * 70)
        for email, pwd in DEV_PASSWORDS.items():
            u = seeded_users.get(email)
            role_name = u.role if u else "UNKNOWN"
            print(f"  {role_name:16} | {email:28} | {pwd}")
        print("=" * 70)
    except Exception as e:
        db.rollback()
        print(f"[-] ERROR during database seeding: {e}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_dev_data()
