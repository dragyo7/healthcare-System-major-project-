with open('frontend/src/pages/Receptionist/Patients.jsx', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add password to initial formData
t1 = """  const [formData, setFormData] = useState({
    full_name: "",
    email: "",
    phone: "",
    date_of_birth: "",
    gender: "Male",
    blood_group: "O+",
    address: "",
    emergency_contact: "",
    allergies: "No known drug allergies",
  });"""

r1 = """  const [formData, setFormData] = useState({
    full_name: "",
    email: "",
    password: "",
    phone: "",
    date_of_birth: "",
    gender: "Male",
    blood_group: "O+",
    address: "",
    emergency_contact: "",
    allergies: "No known drug allergies",
  });"""

content = content.replace(t1, r1)

# 2. Add validation in handleRegister
t2 = """    if (!formData.phone.trim() || formData.phone.trim().length < 7) {
      setFormError("Please enter a valid phone number (at least 7 digits).");
      return;
    }"""

r2 = """    if (!formData.phone.trim() || formData.phone.trim().length < 7) {
      setFormError("Please enter a valid phone number (at least 7 digits).");
      return;
    }
    if (!formData.password || formData.password.trim().length < 8) {
      setFormError("Please enter a secure initial password for the patient (at least 8 characters).");
      return;
    }"""

content = content.replace(t2, r2)

# 3. Add password reset
t3 = """      setFormData({
        full_name: "",
        email: "",
        phone: "",
        date_of_birth: "",
        gender: "Male",
        blood_group: "O+",
        address: "",
        emergency_contact: "",
        allergies: "No known drug allergies",
      });"""

r3 = """      setFormData({
        full_name: "",
        email: "",
        password: "",
        phone: "",
        date_of_birth: "",
        gender: "Male",
        blood_group: "O+",
        address: "",
        emergency_contact: "",
        allergies: "No known drug allergies",
      });"""

content = content.replace(t3, r3)

# 4. Add password field in modal form UI
t4 = """                <div>
                  <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    Mobile Phone *
                  </label>
                  <input
                    type="tel"
                    required
                    name="phone"
                    placeholder="+91 98765 43210"
                    value={formData.phone}
                    onChange={handleInputChange}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                  />
                </div>"""

r4 = """                <div>
                  <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    Initial Password * (Min 8 chars)
                  </label>
                  <input
                    type="password"
                    required
                    name="password"
                    placeholder="••••••••"
                    value={formData.password}
                    onChange={handleInputChange}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                  />
                </div>

                <div>
                  <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    Mobile Phone *
                  </label>
                  <input
                    type="tel"
                    required
                    name="phone"
                    placeholder="+91 98765 43210"
                    value={formData.phone}
                    onChange={handleInputChange}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                  />
                </div>"""

content = content.replace(t4, r4)

with open('frontend/src/pages/Receptionist/Patients.jsx', 'w', encoding='utf-8') as f:
    f.write(content)

print("Successfully updated frontend/src/pages/Receptionist/Patients.jsx with password field")
