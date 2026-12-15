import os
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

url = os.getenv("NETBOX_URL", "").rstrip("/")
token = os.getenv("NETBOX_TOKEN", "").strip()

print("Début du token :", repr(token[:4]))
print("Contient un point :", "." in token)
print("Longueur :", len(token))

response = requests.get(
    f"{url}/api/status/",
    headers={"Authorization": f"Bearer {token}"},
    timeout=10
)

print("Code HTTP :", response.status_code)
print(response.text[:300])