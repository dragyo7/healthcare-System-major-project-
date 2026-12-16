import requests
import xml.etree.ElementTree as ET
import re

url = 'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/119de26f-cce5-401c-81fa-775ebebf6c6f.xml'
res = requests.get(url, timeout=15)
root = ET.fromstring(res.content)
ns = {'hl7': 'urn:hl7-org:v3'}

for s in root.findall('.//hl7:section', ns):
    c = s.find('hl7:code', ns)
    t = s.find('hl7:title', ns)
    code = c.get('code') if c is not None else 'no-code'
    title = ''.join(t.itertext()).strip() if t is not None else 'no-title'
    txt = re.sub(r'\s+', ' ', ''.join(s.itertext())).strip()
    if any(k in txt.lower() for k in ['reye', 'warning', 'chicken pox', 'bleeding']):
        print(f"=== Section Code: {code} | Title: {title} ===")
        print(txt[:600])
        print("...\n")
