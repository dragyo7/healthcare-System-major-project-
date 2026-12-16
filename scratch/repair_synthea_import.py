"""Preview or repair only legacy facts invented by the old Synthea importer."""

import argparse
import json
import os

import mysql.connector


def repair(manifest_path: str, db_config: dict, apply: bool = False):
    with open(manifest_path, encoding="utf-8") as handle:
        patients = json.load(handle).get("patients") or []
    conn = mysql.connector.connect(**db_config)
    cur = conn.cursor(dictionary=True)
    targets = []

    for source in patients:
        destination = source.get("destination") or {}
        user_id, patient_id = destination.get("user_id"), destination.get("patient_id")
        if not user_id or not patient_id:
            raise RuntimeError(f"Missing destination ownership mapping for {source.get('account_email')}")
        cur.execute(
            "SELECT u.email, p.blood_group, p.emergency_contact FROM users u JOIN patients p ON p.user_id = u.user_id WHERE u.user_id = %s AND p.patient_id = %s AND u.email = %s",
            (user_id, patient_id, source["account_email"]),
        )
        identity = cur.fetchone()
        if not identity:
            raise RuntimeError(f"Ownership mismatch for {source['account_email']}")

        cur.execute(
            "SELECT prescription_id FROM prescriptions WHERE patient_id = %s AND notes LIKE '[Synthea FHIR R4 Active Maintenance Regimen;%%'",
            (patient_id,),
        )
        prescription_ids = [row["prescription_id"] for row in cur.fetchall()]
        cur.execute(
            "SELECT appointment_id FROM appointments WHERE patient_id = %s AND doctor_id = 1 AND appointment_date = '2026-10-24' AND reason = 'Chronic disease maintenance and medication therapy review'",
            (patient_id,),
        )
        appointment_ids = [row["appointment_id"] for row in cur.fetchall()]
        cur.execute(
            "SELECT discharge_id FROM discharges WHERE patient_id = %s AND discharge_summary = '[Doctor-Authored Demonstration Discharge Plan for Teacher Evaluation - Labeled Demo Care Plan]'",
            (patient_id,),
        )
        discharge_ids = [row["discharge_id"] for row in cur.fetchall()]
        targets.append({
            "email": source["account_email"],
            "patient_id": patient_id,
            "prescription_ids": prescription_ids,
            "appointment_ids": appointment_ids,
            "discharge_ids": discharge_ids,
            "clear_blood_group": identity["blood_group"] == "O+",
            "clear_emergency_contact": identity["emergency_contact"] == "555-0199",
        })

    print(json.dumps(targets, indent=2, default=str))
    if not apply:
        conn.close()
        print("Preview only; no database records changed.")
        return targets

    try:
        conn.commit()
        conn.start_transaction()
        for target in targets:
            for prescription_id in target["prescription_ids"]:
                cur.execute("DELETE FROM prescription_medicines WHERE prescription_id = %s", (prescription_id,))
                cur.execute("DELETE FROM prescriptions WHERE prescription_id = %s AND patient_id = %s", (prescription_id, target["patient_id"]))
            for appointment_id in target["appointment_ids"]:
                cur.execute("DELETE FROM appointments WHERE appointment_id = %s AND patient_id = %s", (appointment_id, target["patient_id"]))
            for discharge_id in target["discharge_ids"]:
                cur.execute("DELETE FROM discharges WHERE discharge_id = %s AND patient_id = %s", (discharge_id, target["patient_id"]))
            if target["clear_blood_group"]:
                cur.execute("UPDATE patients SET blood_group = NULL WHERE patient_id = %s AND blood_group = 'O+'", (target["patient_id"],))
            if target["clear_emergency_contact"]:
                cur.execute("UPDATE patients SET emergency_contact = NULL WHERE patient_id = %s AND emergency_contact = '555-0199'", (target["patient_id"],))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    print("Focused legacy Synthea repair committed.")
    return targets


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default=os.getenv("SYNTHEA_MANIFEST"), required=os.getenv("SYNTHEA_MANIFEST") is None)
    parser.add_argument("--db-host", default=os.getenv("DB_HOST", "127.0.0.1"))
    parser.add_argument("--db-port", type=int, default=int(os.getenv("DB_PORT", "3306")))
    parser.add_argument("--db-user", default=os.getenv("DB_USER", "root"))
    parser.add_argument("--db-password", default=os.getenv("DB_PASSWORD"))
    parser.add_argument("--db-name", default=os.getenv("DB_NAME", "rag_healthcare_test"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    repair(args.manifest, {"host": args.db_host, "port": args.db_port, "user": args.db_user, "password": args.db_password, "database": args.db_name}, apply=args.apply)
