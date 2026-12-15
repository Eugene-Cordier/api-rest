import os
import requests
from dotenv import load_dotenv

load_dotenv()

NETBOX_URL = os.getenv("NETBOX_URL", "").rstrip("/")
NETBOX_TOKEN = os.getenv("NETBOX_TOKEN", "")

HEADERS = {
    "Authorization": f"Bearer {NETBOX_TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}

CLUSTER_NAME = "docker-local"


def get_cluster_id():
    response = requests.get(
        f"{NETBOX_URL}/api/virtualization/clusters/",
        headers=HEADERS,
        params={"name": CLUSTER_NAME},
        timeout=10
    )
    response.raise_for_status()

    clusters = response.json()["results"]

    if not clusters:
        raise RuntimeError(f"Cluster {CLUSTER_NAME} introuvable dans NetBox")

    return clusters[0]["id"]


def get_virtual_machine(name):
    response = requests.get(
        f"{NETBOX_URL}/api/virtualization/virtual-machines/",
        headers=HEADERS,
        params={"name": name},
        timeout=10
    )
    response.raise_for_status()

    for vm in response.json()["results"]:
        if vm["name"] == name:
            return vm

    return None


def create_virtual_machine(name):
    cluster_id = get_cluster_id()

    existing_vm = get_virtual_machine(name)

    if existing_vm:
        update_virtual_machine(name, "active")
        return existing_vm

    response = requests.post(
        f"{NETBOX_URL}/api/virtualization/virtual-machines/",
        headers=HEADERS,
        json={
            "name": name,
            "cluster": cluster_id,
            "status": "active"
        },
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def update_virtual_machine(name, status):
    vm = get_virtual_machine(name)

    if vm is None:
        return None

    response = requests.patch(
        f"{NETBOX_URL}/api/virtualization/virtual-machines/{vm['id']}/",
        headers=HEADERS,
        json={"status": status},
        timeout=10
    )
    response.raise_for_status()
    return response.json()


def delete_virtual_machine(name):
    vm = get_virtual_machine(name)

    if vm is None:
        return

    response = requests.delete(
        f"{NETBOX_URL}/api/virtualization/virtual-machines/{vm['id']}/",
        headers=HEADERS,
        timeout=10
    )
    response.raise_for_status()