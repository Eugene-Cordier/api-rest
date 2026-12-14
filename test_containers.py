
import requests

DOCKER_API_URL = "http://127.0.0.1:2375"

response = requests.get(
    f"{DOCKER_API_URL}/containers/json?all=true"
)

response.raise_for_status()

containers = response.json()

for container in containers:
    format_container(container)
    # print("Nom :", container["Names"])
    # print("ID :", container["Id"])
    # print("Image :", container["Image"])
    # print("État :", container["State"])
    # print("Labels :", container.get("Labels", {}))
    # print("-" * 40)



def format_container(container):
    return {
        "id": container["Id"],
        "name": container["Names"][0].lstrip("/"),
        "image": container["Image"],
        "state": container["State"]
    }
