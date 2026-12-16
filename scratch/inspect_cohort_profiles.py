import zipfile
import json

zip_path = r'C:\Users\ABHYUDAYA\OneDrive\Desktop\synthea_sample_data_fhir_r4_nov2021.zip'
cohort_files = [
    'fhir/Terrilyn343_Murphy561_9ef4db86-c427-ddfe-a607-737f08ffb0c1.json',
    'fhir/Trinh357_Sanford861_ce54be47-1a8f-e1eb-9b4d-ca61378d9f41.json',
    'fhir/Brain142_Wuckert783_153c68e6-08e5-a751-1f6b-4439d279681d.json',
    'fhir/Jospeh459_Gerhold939_55c5b8d3-99d0-58ad-8444-e42bb81bd5c7.json',
    'fhir/Chauncey770_Jones311_1293efbb-72dc-8b15-3bd6-916f96ed54f4.json'
]

with zipfile.ZipFile(zip_path, 'r') as z:
    for fname in cohort_files:
        with z.open(fname) as f:
            data = json.load(f)
            entries = data.get('entry', [])
            
            p_res = None
            allergies = []
            conditions = []
            active_meds = []
            historical_meds = []
            encounters = []
            careplans = []
            observations = []
            
            for e in entries:
                res = e['resource']
                rt = res.get('resourceType')
                if rt == 'Patient':
                    p_res = res
                elif rt == 'AllergyIntolerance':
                    c = res.get('code', {})
                    txt = c.get('text') or c.get('coding', [{}])[0].get('display')
                    if txt: allergies.append(txt)
                elif rt == 'Condition':
                    c = res.get('code', {})
                    txt = c.get('text') or c.get('coding', [{}])[0].get('display')
                    onset = res.get('onsetDateTime', '')[:10]
                    clinical_status = res.get('clinicalStatus', {}).get('coding', [{}])[0].get('code', 'active')
                    if txt: conditions.append({'condition': txt, 'onset': onset, 'status': clinical_status})
                elif rt == 'MedicationRequest':
                    c = res.get('medicationCodeableConcept', {})
                    txt = c.get('text') or c.get('coding', [{}])[0].get('display')
                    st = res.get('status')
                    authored = res.get('authoredOn', '')[:10]
                    if st == 'active':
                        active_meds.append({'name': txt, 'date': authored})
                    else:
                        historical_meds.append({'name': txt, 'date': authored, 'status': st})
                elif rt == 'Encounter':
                    enc_type = res.get('type', [{}])[0].get('text', 'Encounter')
                    period = res.get('period', {})
                    encounters.append({'type': enc_type, 'start': period.get('start', '')[:10]})
                elif rt == 'CarePlan':
                    cat = res.get('category', [{}])[0].get('coding', [{}])[0].get('display', 'Care Plan')
                    careplans.append(cat)
                elif rt == 'Observation':
                    c = res.get('code', {})
                    txt = c.get('text') or c.get('coding', [{}])[0].get('display')
                    val = res.get('valueQuantity', {})
                    val_str = f"{val.get('value')} {val.get('unit')}" if 'value' in val else ''
                    obs_date = res.get('effectiveDateTime', '')[:10]
                    if txt in ['Blood Pressure', 'Body Mass Index', 'Glucose', 'Hemoglobin A1c/Hemoglobin.total in Blood']:
                        observations.append({'test': txt, 'val': val_str, 'date': obs_date})
            
            print('========================================')
            print('FILE:', fname.split('/')[-1])
            name_obj = p_res.get('name', [{}])[0]
            first_name = name_obj.get('given', [''])[0]
            last_name = name_obj.get('family', '')
            display_name = f"{first_name} {last_name}"
            print('PATIENT:', display_name, '| DOB:', p_res.get('birthDate'), '| Gender:', p_res.get('gender'))
            print('ALLERGIES:', allergies)
            print('ACTIVE CONDITIONS:', [c['condition'] for c in conditions if c['status'] == 'active'][:4])
            print('ACTIVE MEDS:', [m['name'] for m in active_meds])
            print('HISTORICAL MEDS COUNT:', len(historical_meds))
            print('ENCOUNTERS COUNT:', len(encounters), '| CARE PLANS:', careplans[:3])
            print('OBSERVATIONS COUNT:', len(observations))
