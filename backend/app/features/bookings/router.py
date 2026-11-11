import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import Page, PageParams, page_params
from app.features.auth.dependencies import DbSession
from app.features.bookings import schemas, service
from app.features.bookings.models import OrderStatus
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(tags=["bookings"])


@router.get("/bookings", response_model=Page[schemas.OrderSummary])
async def list_bookings(
    studio: CurrentStudio,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    client_id: uuid.UUID | None = None,
) -> Page[schemas.OrderSummary]:
    return await service.list_orders(
        db,
        studio,
        page,
        status=status_filter,
        q=q,
        date_from=date_from,
        date_to=date_to,
        client_id=client_id,
    )


@router.post("/bookings", response_model=schemas.OrderOut, status_code=status.HTTP_201_CREATED)
async def create_booking(body: schemas.OrderCreate, studio: CurrentStudio, db: DbSession) -> schemas.OrderOut:
    return await service.create_order(db, studio, body)


@router.post("/bookings/availability", response_model=schemas.AvailabilityOut)
async def check_availability(
    body: schemas.AvailabilityCheck, studio: CurrentStudio, db: DbSession
) -> schemas.AvailabilityOut:
    return schemas.AvailabilityOut(clashes=await service.check_availability(db, studio, body))


@router.get("/bookings/{order_id}", response_model=schemas.OrderOut)
async def get_booking(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.OrderOut:
    return await service.get_order(db, studio, order_id)


@router.patch("/bookings/{order_id}", response_model=schemas.OrderOut)
async def update_booking(
    order_id: uuid.UUID, body: schemas.OrderUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.OrderOut:
    return await service.update_order(db, studio, order_id, body)


@router.post("/bookings/{order_id}/confirm", response_model=schemas.OrderOut)
async def confirm_booking(
    order_id: uuid.UUID, body: schemas.ConfirmIn, studio: CurrentStudio, db: DbSession
) -> schemas.OrderOut:
    return await service.confirm_order(db, studio, order_id, body)


@router.put("/bookings/{order_id}/contacts", response_model=schemas.OrderOut)
async def replace_contacts(
    order_id: uuid.UUID, body: schemas.ContactsReplace, studio: CurrentStudio, db: DbSession
) -> schemas.OrderOut:
    return await service.replace_contacts(db, studio, order_id, body)


@router.post(
    "/bookings/{order_id}/functions",
    response_model=schemas.OrderOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_function(
    order_id: uuid.UUID, body: schemas.FunctionCreate, studio: CurrentStudio, db: DbSession
) -> schemas.OrderOut:
    return await service.add_function(db, studio, order_id, body)


@router.patch("/bookings/{order_id}/functions/{function_id}", response_model=schemas.OrderOut)
async def update_function(
    order_id: uuid.UUID,
    function_id: uuid.UUID,
    body: schemas.FunctionUpdate,
    studio: CurrentStudio,
    db: DbSession,
) -> schemas.OrderOut:
    return await service.update_function(db, studio, order_id, function_id, body)


@router.delete("/bookings/{order_id}/functions/{function_id}", response_model=schemas.OrderOut)
async def delete_function(
    order_id: uuid.UUID, function_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> schemas.OrderOut:
    return await service.delete_function(db, studio, order_id, function_id)


@router.get("/calendar", response_model=list[schemas.CalendarEntry])
async def calendar(
    studio: CurrentStudio, db: DbSession, start: date, end: date
) -> list[schemas.CalendarEntry]:
    return await service.calendar(db, studio, start, end)
