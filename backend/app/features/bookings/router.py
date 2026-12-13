import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.pagination import Page, PageParams, page_params
from app.features.auth.dependencies import DbSession
from app.features.bookings import capacity, deliverables, labels, schemas, service, storage
from app.features.bookings import next_steps as next_steps_service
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
    crew_id: Annotated[uuid.UUID | None, Query(description="Bookings this crew member works on")] = None,
) -> Page[schemas.OrderSummary]:
    """`q` matches the title, booking number, couple's names and client name."""
    return await service.list_orders(
        db,
        studio,
        page,
        status=status_filter,
        q=q,
        date_from=date_from,
        date_to=date_to,
        client_id=client_id,
        crew_id=crew_id,
    )


@router.get("/bookings/totals", response_model=schemas.BookingTotals)
async def booking_totals(
    studio: CurrentStudio,
    db: DbSession,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    client_id: uuid.UUID | None = None,
    crew_id: uuid.UUID | None = None,
) -> schemas.BookingTotals:
    """Count, value, received and balance for the bookings the list's filters match."""
    return await service.booking_totals(
        db,
        studio,
        status=status_filter,
        q=q,
        date_from=date_from,
        date_to=date_to,
        client_id=client_id,
        crew_id=crew_id,
    )


@router.get("/bookings/numbering", response_model=schemas.NumberingOut)
async def get_numbering(studio: CurrentStudio, db: DbSession) -> schemas.NumberingOut:
    return await service.get_numbering(db, studio)


@router.put("/bookings/numbering", response_model=schemas.NumberingOut)
async def update_numbering(
    body: schemas.NumberingIn, studio: CurrentStudio, db: DbSession
) -> schemas.NumberingOut:
    """The prefix and next number for new bookings (Settings). Existing numbers don't change."""
    return await service.update_numbering(db, studio, body)


@router.post("/bookings", response_model=schemas.OrderOut, status_code=status.HTTP_201_CREATED)
async def create_booking(body: schemas.OrderCreate, studio: CurrentStudio, db: DbSession) -> schemas.OrderOut:
    return await service.create_order(db, studio, body)


@router.post("/bookings/availability", response_model=schemas.AvailabilityOut)
async def check_availability(
    body: schemas.AvailabilityCheck, studio: CurrentStudio, db: DbSession
) -> schemas.AvailabilityOut:
    clashes = await service.check_availability(db, studio, body)
    own = [f.function_id for f in body.functions if f.function_id]
    days = await capacity.day_warnings(
        db,
        studio,
        [f.event_date for f in body.functions if f.event_date],
        exclude_order_id=body.exclude_order_id,
        exclude_function_ids=own,
    )
    return schemas.AvailabilityOut(clashes=clashes, days=days)


@router.get("/bookings/next-steps", response_model=list[schemas.NextStep])
async def next_steps(studio: CurrentStudio, db: DbSession) -> list[schemas.NextStep]:
    """The next thing to do for every open booking, late ones first (Today view)."""
    return await next_steps_service.next_steps(db, studio)


@router.get("/bookings/{order_id}", response_model=schemas.OrderOut)
async def get_booking(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.OrderOut:
    return await service.get_order(db, studio, order_id)


@router.get(
    "/bookings/{order_id}/label.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def booking_label(
    order_id: uuid.UUID,
    studio: CurrentStudio,
    db: DbSession,
    size: labels.LabelSize = "4x6",
    width_mm: Annotated[float, Query(ge=50, le=300)] | None = None,
    height_mm: Annotated[float, Query(ge=50, le=420)] | None = None,
) -> Response:
    """A courier label: the client's address and the studio's return address."""
    data = await labels.booking_label(db, studio, order_id, size, width_mm, height_mm)
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="label.pdf"'},
    )


@router.get("/deliverables", response_model=list[deliverables.DeliverableOut])
async def deliverables_board(
    studio: CurrentStudio, db: DbSession, mine: bool = False, include_delivered: bool = False
) -> list[deliverables.DeliverableOut]:
    """Every booking's deliverables, late ones first (only your own when you edit for the studio)."""
    return await deliverables.board(db, studio, mine=mine, include_delivered=include_delivered)


@router.get("/bookings/{order_id}/deliverables", response_model=list[deliverables.DeliverableOut])
async def list_deliverables(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[deliverables.DeliverableOut]:
    return await deliverables.list_for_order(db, studio, order_id)


@router.post(
    "/bookings/{order_id}/deliverables",
    response_model=list[deliverables.DeliverableOut],
    status_code=status.HTTP_201_CREATED,
)
async def add_deliverable(
    order_id: uuid.UUID, body: deliverables.DeliverableIn, studio: CurrentStudio, db: DbSession
) -> list[deliverables.DeliverableOut]:
    return await deliverables.add(db, studio, order_id, body)


@router.post(
    "/bookings/{order_id}/deliverables/from-quotation", response_model=list[deliverables.DeliverableOut]
)
async def deliverables_from_quotation(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> list[deliverables.DeliverableOut]:
    """Adds the quotation's deliverables (album, film…) that aren't tracked yet."""
    return await deliverables.from_quotation(db, studio, order_id)


@router.put("/deliverables/{deliverable_id}", response_model=deliverables.DeliverableOut)
async def update_deliverable(
    deliverable_id: uuid.UUID, body: deliverables.DeliverableIn, studio: CurrentStudio, db: DbSession
) -> deliverables.DeliverableOut:
    return await deliverables.update(db, studio, deliverable_id, body)


@router.delete("/deliverables/{deliverable_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_deliverable(deliverable_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await deliverables.remove(db, studio, deliverable_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/bookings/{order_id}/editors", response_model=schemas.EditorsOut)
async def get_editors(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.EditorsOut:
    return schemas.EditorsOut(membership_ids=await service.get_editors(db, studio, order_id))


@router.put("/bookings/{order_id}/editors", response_model=schemas.EditorsOut)
async def set_editors(
    order_id: uuid.UUID, body: schemas.EditorsIn, studio: CurrentStudio, db: DbSession
) -> schemas.EditorsOut:
    """Team members who may open this booking's photos and gallery to edit."""
    return schemas.EditorsOut(
        membership_ids=await service.set_editors(db, studio, order_id, body.membership_ids)
    )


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


@router.patch("/bookings/{order_id}/functions/{function_id}/crew/{crew_id}", response_model=schemas.OrderOut)
async def update_crew_assignment(
    order_id: uuid.UUID,
    function_id: uuid.UUID,
    crew_id: uuid.UUID,
    body: schemas.CrewAssignmentUpdate,
    studio: CurrentStudio,
    db: DbSession,
) -> schemas.OrderOut:
    return await service.update_crew_assignment(db, studio, order_id, function_id, crew_id, body)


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


@router.get("/bookings/{order_id}/storage", response_model=storage.StorageOut)
async def get_storage(order_id: uuid.UUID, ctx: CurrentStudio, db: DbSession) -> storage.StorageOut:
    return await storage.get_storage(db, ctx, order_id)


@router.patch("/bookings/{order_id}/storage", response_model=storage.StorageOut)
async def set_storage(
    order_id: uuid.UUID, body: storage.StorageIn, ctx: CurrentStudio, db: DbSession
) -> storage.StorageOut:
    return await storage.set_storage(db, ctx, order_id, body)
