
from fastapi import FastAPI, HTTPException
from docker_service import (
    get_managed_containers,
    get_managed_container
)

app = FastAPI(
    title="Micro API Administration",
    description="API de gestion des conteneurs Docker",
    version="1.0.0"
)


@app.get("/health", summary="Vérifier l'état de l'API")
def health():
    return {"status": "ok"}


@app.get(
    "/containers",
    summary="Lister les conteneurs gérés",
    responses={401: {"description": "Non authentifié"}}
)
def list_containers():
    return get_managed_containers()


@app.get(
    "/containers/{container_id}",
    summary="Consulter un conteneur géré",
    responses={
        401: {"description": "Non authentifié"},
        404: {"description": "Conteneur introuvable"}
    }
)

def read_container(container_id: str):
    container = get_managed_container(container_id)

    if container is None:
        raise HTTPException(
            status_code=404,
            detail="Conteneur introuvable"
        )

    return container
