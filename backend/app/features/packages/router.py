import uuid

from fastapi import APIRouter, Response, status

from app.features.auth.dependencies import DbSession
from app.features.packages import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/packages", tags=["packages"])


@router.get("", response_model=list[schemas.PackageOut])
async def list_packages(studio: CurrentStudio, db: DbSession) -> list[schemas.PackageOut]:
    return await service.list_packages(db, studio)


@router.post("", response_model=schemas.PackageOut, status_code=status.HTTP_201_CREATED)
async def create_package(body: schemas.PackageIn, studio: CurrentStudio, db: DbSession) -> schemas.PackageOut:
    return await service.save_package(db, studio, body)


@router.put("/{package_id}", response_model=schemas.PackageOut)
async def update_package(
    package_id: uuid.UUID, body: schemas.PackageIn, studio: CurrentStudio, db: DbSession
) -> schemas.PackageOut:
    return await service.save_package(db, studio, body, package_id)


@router.delete("/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_package(package_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.archive_package(db, studio, package_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


services_router = APIRouter(prefix="/services", tags=["packages"])


@services_router.get("", response_model=list[schemas.ServiceOut])
async def list_services(studio: CurrentStudio, db: DbSession) -> list[schemas.ServiceOut]:
    """The studio's price list: services, deliverables and add-ons with cost and usual price."""
    return await service.list_services(db, studio)


@services_router.post("", response_model=schemas.ServiceOut, status_code=status.HTTP_201_CREATED)
async def create_service(body: schemas.ServiceIn, studio: CurrentStudio, db: DbSession) -> schemas.ServiceOut:
    return await service.save_service(db, studio, body)


@services_router.put("/{service_id}", response_model=schemas.ServiceOut)
async def update_service(
    service_id: uuid.UUID, body: schemas.ServiceIn, studio: CurrentStudio, db: DbSession
) -> schemas.ServiceOut:
    return await service.save_service(db, studio, body, service_id)


@services_router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(service_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.archive_service(db, studio, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
