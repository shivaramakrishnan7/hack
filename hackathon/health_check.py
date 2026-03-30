import urllib.request
import json

ports = {
    "8000": "Clinical Agent",
    "8001": "Policy Agent",
    "8002": "Compliance Agent",
    "8003": "Risk Agent",
    "8004": "Debate System",
    "8005": "Appeal Agent",
    "8006": "Submission Agent",
    "8010": "Orchestrator",
    "8020": "Payer System"
}

print("=== BACKEND SERVICE STATUS ===")
all_up = True
for port, name in sorted(ports.items()):
    try:
        r = urllib.request.urlopen("http://localhost:" + port + "/health", timeout=2)
        d = json.loads(r.read())
        status = d.get("status", "ok")
        print("  OK   port " + port + " - " + name + " [" + status + "]")
    except Exception as e:
        all_up = False
        print("  DOWN port " + port + " - " + name + " | " + str(e)[:60])

print()
print("=== FRONTEND STATUS ===")
for port, name in [("5173", "EHR Dashboard"), ("5174", "Payer Dashboard")]:
    try:
        r = urllib.request.urlopen("http://localhost:" + port, timeout=3)
        print("  OK   port " + port + " - " + name + " HTTP " + str(r.status))
    except Exception as e:
        print("  DOWN port " + port + " - " + name + " | " + str(e)[:60])

print()
print("All backends OK:" if all_up else "Some backends DOWN - check logs above")
