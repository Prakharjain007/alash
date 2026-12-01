"""The studio context every tenant-scoped endpoint depends on (ADR 0008)."""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select

from app.core.errors import ForbiddenError
from app.core.permissions import Capability, Role, has_capability
from app.core.region import request_country
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.auth.models import User
from app.features.studios.models import Membership, MembershipStatus, Studio


@dataclass
class StudioContext:
    user: User
    studio: Studio
    membership: Membership

    @property
    def studio_id(self) -> uuid.UUID:
        return self.studio.id

    @property
    def role(self) -> Role:
        return Role(self.membership.role)

    def can(self, capability: Capability) -> bool:
        return has_capability(self.role, capability, self.membership.capabilities)

    def require(self, capability: Capability) -> None:
        if not self.can(capability):
            raise ForbiddenError()


async def studio_context(ctx: CurrentSession, db: DbSession) -> StudioContext:
    studio_id = ctx.session.active_studio_id
    if studio_id is None:
        raise ForbiddenError("Create or join a studio first.", code="studio_required")
    row = (
        await db.execute(
            select(Studio, Membership)
            .join(Membership, Membership.studio_id == Studio.id)
            .where(
                Studio.id == studio_id,
                Membership.user_id == ctx.user.id,
                Membership.status == MembershipStatus.ACTIVE,
            )
        )
    ).one_or_none()
    if row is None:
        raise ForbiddenError("You are no longer a member of this studio.", code="studio_required")
    studio, membership = row
    request_country.set(studio.country)
    return StudioContext(user=ctx.user, studio=studio, membership=membership)


CurrentStudio = Annotated[StudioContext, Depends(studio_context)]
