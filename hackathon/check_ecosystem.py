import requests
import sys

agents = {
    "Clinical": "http://localhost:8000/health",
    "Policy": "http://localhost:8001/health",
    "Compliance": "http://localhost:8002/health",
    "Risk": "http://localhost:8003/health",
    "Debate": "http://localhost:8004/health",
    "Appeal": "http://localhost:8005/health",
    "Submission": "http://localhost:8006/health",
    "Orchestrator": "http://localhost:8010/health",
    "Payer Gateway": "http://localhost:8020/health"
}

print("Checking Agent Ecosystem Health...")
all_ok = True
for name, url in agents.items():
    try:
        r = requests.get(url, timeout=2)
        if r.status_code == 200:
            print(f"  [OK]     {name}: {r.json()}")
        else:
            print(f"  [ALRT]   {name}: HTTP {r.status_code}")
            all_ok = False
    except Exception as e:
        print(f"  [FAIL]   {name}: Not reachable ({e})")
        all_ok = False

if all_ok:
    print("\n✅ All systems online and responsive.")
else:
    print("\n❌ System health check failed. Some agents are offline.")
    sys.exit(1)
