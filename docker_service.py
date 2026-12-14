import os
import requests

DOCKER_API_URL = os.getenv("DOCKER_API_URL", "http://127.0.0.1:2375")

MANAGED_LABEL = "adminapi.managed"


def get_managed_containers():
    response = requests.get(
        f"{DOCKER_API_URL}/containers/json",
        params={"all": "true"},
        timeout=10
    )
    response.raise_for_status()

    containers = response.json()
    managed = []

    for container in containers:
        labels = container.get("Labels") or {}

        if labels.get(MANAGED_LABEL) == "true":
            managed.append({
                "id": container["Id"],
                "name": container["Names"][0].lstrip("/"),
                "image": container["Image"],
                "state": container["State"]
            })

    return managed


def get_managed_container(container_id):
    for container in get_managed_containers():
        if container["id"] == container_id:
            return container

    return None

def create_container(name, image):
    response = requests.post(
        f"{DOCKER_API_URL}/containers/create",
        params={"name": name},
        json={
            "Image": image,
            "Labels": {
                MANAGED_LABEL: "true"
            }
        },
        timeout=10
    )

    response.raise_for_status()
    container_id = response.json()["Id"]

    requests.post(
        f"{DOCKER_API_URL}/containers/{container_id}/start",
        timeout=10
    ).raise_for_status()

    return get_managed_container(container_id)

def start_container(container_id):
    response = requests.post(
        f"{DOCKER_API_URL}/containers/{container_id}/start",
        timeout=10
    )
    response.raise_for_status()


def delete_container(container_id):
    response = requests.delete(
        f"{DOCKER_API_URL}/containers/{container_id}",
        params={"force": "true"},
        timeout=10
    )
    response.raise_for_status()  

def stop_container(container_id):
    response = requests.post(
        f"{DOCKER_API_URL}/containers/{container_id}/stop",
        timeout=10
    )
    response.raise_for_status()        