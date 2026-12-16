import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='bhumi', database='rag_healthcare_test')
cur = conn.cursor(dictionary=True)
tables = ['users', 'patients', 'medical_history', 'prescriptions', 'prescription_medicines', 'medical_reports', 'appointments', 'discharges']
for t in tables:
    cur.execute(f'DESCRIBE {t}')
    print(f'=== {t} ===')
    for col in cur.fetchall():
        print(f"  {col['Field']}: {col['Type']} (Null: {col['Null']}, Key: {col['Key']})")
cur.execute("SELECT user_id, full_name, email, role, staff_status FROM users WHERE role = 'patient' LIMIT 3")
print("Sample patients in users:", cur.fetchall())
conn.close()
