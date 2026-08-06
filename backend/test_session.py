import requests

BASE_URL = "http://localhost:5000/api"

print("1. Testing GET session...")
resp = requests.get(f"{BASE_URL}/admin/settings/session")
print(resp.json())

print("2. Testing PUT session to 2026-Even...")
resp = requests.put(f"{BASE_URL}/admin/settings/session", json={"active_session": "2026-Even"})
print(resp.json())

print("3. Fetching session again...")
resp = requests.get(f"{BASE_URL}/admin/settings/session")
print(resp.json())

print("4. Restoring back to 2026-Odd...")
resp = requests.put(f"{BASE_URL}/admin/settings/session", json={"active_session": "2026-Odd"})
print(resp.json())
