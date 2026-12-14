import requests

url = "http://127.0.0.1:2375/version"

response = requests.get(url)

print(response.status_code)
print(response.json())