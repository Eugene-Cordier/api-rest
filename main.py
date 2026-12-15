
import requests
import os
import secrets

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

from docker_service import (
    get_managed_containers,
    get_managed_container,
    create_container,
    stop_container,
    start_container,
    delete_container
)  
from dotenv import load_dotenv


load_dotenv()

app = FastAPI(
    title="Micro API Administration",
    description="API de gestion des conteneurs Docker",
    version="1.0.0"
)

#-------------------------------------------------------------------------- #
#             TKOENS Verification        #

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
#      Headers Authentication          #

def require_reader_or_admin(
    authorization: str | None = Header(default=None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant ou invalide")

    token = authorization.replace("Bearer ", "", 1)

    admin_token = os.getenv("API_TOKEN_ADMIN", "")
    reader_token = os.getenv("API_TOKEN_READER", "")

    if (
        not secrets.compare_digest(token, admin_token)
        and not secrets.compare_digest(token, reader_token)
    ):
        raise HTTPException(status_code=401, detail="Token invalide")


def require_admin(
    authorization: str | None = Header(default=None)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant ou invalide")

    token = authorization.replace("Bearer ", "", 1)
    admin_token = os.getenv("API_TOKEN_ADMIN", "")

    if not secrets.compare_digest(token, admin_token):
        if secrets.compare_digest(token, os.getenv("API_TOKEN_READER", "")):
            raise HTTPException(status_code=403, detail="Droits insuffisants")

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
    return get_managed_container(container_id)       

@app.post(
    "/containers/{container_id}/start",
    summary="Démarrer un conteneur géré",
    responses={
        200: {"description": "Conteneur démarré"},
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
    return get_managed_container(container_id)

@app.delete(
    "/containers/{container_id}",
    status_code=204,
    summary="Supprimer un conteneur géré",
    responses={
        204: {"description": "Conteneur supprimé"},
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

    return None        