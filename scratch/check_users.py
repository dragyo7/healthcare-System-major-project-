import mysql.connector

conn = mysql.connector.connect(host='127.0.0.1', port=3306, user='cdss_test_user', password='5xzNAdunneycICRIO7xS1amix0xgH70Q', database='rag_healthcare_test')
cursor = conn.cursor(dictionary=True)
cursor.execute("SELECT * FROM users")
print("Users:", cursor.fetchall())
cursor.execute("SELECT * FROM doctors")
print("Doctors:", cursor.fetchall())
cursor.execute("SELECT * FROM patients")
print("Patients:", cursor.fetchall())
conn.close()
