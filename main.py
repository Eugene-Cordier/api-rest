
import requests
import os
import secrets

from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import Response
from pydantic import BaseModel, Field

from docker_service import (
    get_managed_containers,
    get_managed_container,
    create_container,
    stop_container,
    start_container,
    delete_container
)  
from netbox_service import (
    create_virtual_machine,
    update_virtual_machine,
    delete_virtual_machine
)

from dotenv import load_dotenv


load_dotenv()
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

app = FastAPI(
    title="Micro API Administration",
    description="API de gestion des conteneurs Docker",
    version="1.0.0"
)

remediations_total = 0

#-------------------------------------------------------------------------- #
#             TOKENS Verification        #

def check_token(authorization: str | None, write: bool = False):
    admin_token = os.getenv("API_TOKEN_ADMIN")
    reader_token = os.getenv("API_TOKEN_READER")

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant")

    token = authorization.removeprefix("Bearer ").strip()

    if not admin_token or not reader_token:
        raise HTTPException(status_code=500, detail="Configuration des tokens manquante")

    if token == admin_token:
        return

    if token == reader_token:
        if write:
            raise HTTPException(status_code=403, detail="Accès réservé à l'administrateur")
        return

    raise HTTPException(status_code=401, detail="Token invalide")


#-------------------------------------------------------------------------- #

class ContainerCreate(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{1,30}$")
    image: str

ALLOWED_IMAGES = {
    "nginx:alpine",
    "redis:alpine",
    "httpd:alpine"
}

class Alert(BaseModel):
    alert: str = Field(pattern="^container_down$")
    container: str = Field(pattern="^[a-z][a-z0-9-]{1,30}$")
#-------------------------------------------------------------------------- #
#        ROUTES        #

@app.get("/health", summary="Vérifier l'état de l'API")
def health():
    return {"status": "ok"}


@app.get(
    "/containers",
    summary="Lister les conteneurs gérés",
    responses={401: {"description": "Non authentifié"}}
)
def list_containers(
    authorization: str | None = Header(default=None)
):
    check_token(authorization)
    return get_managed_containers()

@app.get(
    "/containers/{container_id}",
    summary="Consulter un conteneur géré",
    responses={
        401: {"description": "Non authentifié"},
        404: {"description": "Conteneur introuvable"}
    }
)
def read_container(
    container_id: str,
    authorization: str | None = Header(default=None)
    ):
    check_token(authorization)
    container = get_managed_container(container_id)

    if container is None:
        raise HTTPException(
            status_code=404,
            detail="Conteneur introuvable"
        )

    return container

@app.post(
    "/containers",
    status_code=201,
    summary="Créer un conteneur géré",
    responses={
        201: {"description": "Conteneur créé"},
        401: {"description": "Token absent ou invalide"},
        403: {"description": "Droits insuffisants"},
        409: {"description": "Nom déjà utilisé"},
        422: {"description": "Données invalides"}
    }
)
def create_new_container(
    data: ContainerCreate,
    authorization: str | None = Header(default=None)
    ):
    check_token(authorization, write=True)
    if data.image not in ALLOWED_IMAGES:
        raise HTTPException(
            status_code=422,
            detail="Image non autorisée"
        )

    if any(c["name"] == data.name for c in get_managed_containers()):
        raise HTTPException(
            status_code=409,
            detail="Nom déjà utilisé"
        )

    try:
        container = create_container(data.name, data.image)
        create_virtual_machine(data.name)
        return container
    except requests.exceptions.HTTPError as error:
        if error.response is not None and error.response.status_code == 409:
            raise HTTPException(status_code=409, detail="Nom déjà utilisé")
        raise    

@app.post(
    "/containers/{container_id}/stop",
    summary="Arrêter un conteneur géré",
    responses={
        200: {"description": "Conteneur arrêté"},
        401: {"description": "Token absent ou invalide"},
        403: {"description": "Droits insuffisants"},
        404: {"description": "Conteneur introuvable"},
        409: {"description": "Conteneur déjà arrêté"}
    }
)
def stop_managed_container(
    container_id: str,
    authorization: str | None = Header(default=None)
    ):
    check_token(authorization, write=True)
    container = get_managed_container(container_id)

    if container is None:
        raise HTTPException(status_code=404, detail="Conteneur introuvable")

    if container["state"] != "running":
        raise HTTPException(status_code=409, detail="Conteneur déjà arrêté")

    stop_container(container_id)
    update_virtual_machine(container["name"], "offline")
    return get_managed_container(container_id)       

@app.post(
    "/containers/{container_id}/start",
    summary="Démarrer un conteneur géré",
    responses={
        200: {"description": "Conteneur démarré"},
        401: {"description": "Token absent ou invalide"},
        403: {"description": "Droits insuffisants"},
        404: {"description": "Conteneur introuvable"},
        409: {"description": "Conteneur déjà démarré"}
    }
)
def start_managed_container(
    container_id: str,
    authorization: str | None = Header(default=None)
    ):
    check_token(authorization, write=True)
    container = get_managed_container(container_id)

    if container is None:
        raise HTTPException(status_code=404, detail="Conteneur introuvable")

    if container["state"] == "running":
        raise HTTPException(status_code=409, detail="Conteneur déjà démarré")

    start_container(container_id)
    update_virtual_machine(container["name"], "active")
    return get_managed_container(container_id)

@app.delete(
    "/containers/{container_id}",
    status_code=204,
    summary="Supprimer un conteneur géré",
    responses={
        204: {"description": "Conteneur supprimé"},
        401: {"description": "Token absent ou invalide"},
        403: {"description": "Droits insuffisants"},
        404: {"description": "Conteneur introuvable"}

    }
)
def delete_managed_container(
    container_id: str,
    authorization: str | None = Header(default=None)
    ):
    check_token(authorization, write=True)
    container = get_managed_container(container_id)

    if container is None:
        raise HTTPException(status_code=404, detail="Conteneur introuvable")

    delete_container(container_id)
    delete_virtual_machine(container["name"])

    return None        

@app.post(
    "/webhooks/alerts",
    status_code=202,
    summary="Reçoit une alerte et redémarre le conteneur visé",
    responses={
        202: {"description": "Alerte acceptée"},
        401: {"description": "Secret absent ou invalide"},
        404: {"description": "Conteneur inconnu ou non géré"},
        422: {"description": "Alerte invalide"}
    }
    )
def receive_alert(
    data: Alert,
    x_webhook_secret: str | None = Header(
        default=None,
        alias="X-Webhook-Secret"
    )
):
    global remediations_total

    # Vérifier le secret du webhook
    if (
        not WEBHOOK_SECRET
        or not x_webhook_secret
        or not secrets.compare_digest(x_webhook_secret, WEBHOOK_SECRET)
    ):
        raise HTTPException(
            status_code=401,
            detail="Secret de webhook absent ou invalide"
        )

    # Chercher le conteneur parmi les conteneurs gérés
    container = next(
        (
            item for item in get_managed_containers()
            if item["name"] == data.container
        ),
        None
    )

    if container is None:
        raise HTTPException(
            status_code=404,
            detail="Conteneur inconnu ou non géré"
        )

    # Redémarrer uniquement s'il n'est pas déjà en fonctionnement
    if container["state"] != "running":
        start_container(container["id"])
        update_virtual_machine(container["name"], "active")
        remediations_total += 1

    return {
        "status": "accepted",
        "container": container["name"]
    }    

@app.get("/metrics", summary="Expose les métriques Prometheus")
def metrics():
    containers = get_managed_containers()

    running = sum(
        1 for container in containers
        if container["state"] == "running"
    )

    exited = sum(
        1 for container in containers
        if container["state"] == "exited"
    )

    content = f"""# HELP adminapi_containers Nombre de conteneurs gérés par état
# TYPE adminapi_containers gauge
adminapi_containers{{state="running"}} {running}
adminapi_containers{{state="exited"}} {exited}
# HELP adminapi_remediations_total Nombre de remédiations effectuées
# TYPE adminapi_remediations_total counter
adminapi_remediations_total {remediations_total}
"""

    return Response(
        content=content,
        media_type="text/plain; version=0.0.4"
    )    