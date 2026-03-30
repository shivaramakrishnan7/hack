import requests, time

# Step 1: Submit pipeline request (minimal data → triggers denial)
data = {
    'patient_id': 'P-APPEAL-TEST',
    'patient_name': 'Priya Sharma',
    'age': '38',
    'gender': 'Female',
    'payer_id': 'BLUE_CROSS',
    'notes': 'Back pain'
}
print('=== Step 1: Submitting request ===')
r = requests.post('http://localhost:8010/orchestrator/run', data=data, timeout=40)
j = r.json()
req_id = j.get('request_id')
print('HTTP:', r.status_code)
print('Patient:', j.get('patient_name'), '| ID:', req_id)
print('Payer Decision:', j.get('payer_decision'))
print('Appeal from pipeline:', j.get('appeal_triggered'))
print('Files saved:', len(j.get('uploaded_file_urls', [])))

# Step 2: Manually deny to trigger appeal
print('\n=== Step 2: Manually deny to trigger appeal ===')
r2 = requests.post('http://localhost:8020/payer/deny/' + req_id, timeout=10)
print('Deny:', r2.status_code, r2.json().get('final_decision'))
print('Waiting 5s for appeal generation...')
time.sleep(5)

# Step 3: Fetch appeal
print('\n=== Step 3: Fetching appeal letter ===')
r3 = requests.get('http://localhost:8020/payer/appeals/' + req_id, timeout=10)
if r3.status_code == 200:
    ap = r3.json()
    print('Patient:', ap.get('patient_name'))
    print('Denial categories:', ap.get('denial_categories', []))
    print('Evidence gaps:', len(ap.get('evidence_gaps', [])))
    print('Reversal prob:', ap.get('estimated_reversal_probability'))
    letter = ap.get('appeal_letter', '')
    print('\n--- LETTER PREVIEW ---')
    print(letter[:500])
else:
    print('Appeal not found:', r3.status_code, r3.text[:300])

# Step 4: Payer detail
print('\n=== Step 4: Payer request detail ===')
r4 = requests.get('http://localhost:8020/payer/request/' + req_id, timeout=10)
d = r4.json()
print('uploaded_files:', len(d.get('uploaded_files', [])))
print('appeal_triggered:', d.get('appeal_triggered'))
print('final_decision:', d.get('final_decision'))
print('patient_name on payer side:', d.get('patient_name'))

# Step 5: Payer appeals list
print('\n=== Step 5: All appeals on payer ===')
r5 = requests.get('http://localhost:8020/payer/appeals', timeout=10)
print('Total appeals:', r5.json().get('count', 0))

print('\n=== DONE ===')
