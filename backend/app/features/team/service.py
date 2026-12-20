"""Team members, roles and invitations.

Invitations are bearer links sent to the invitee's email: whoever opens the link while signed
in can accept it once. Owners can't be changed or removed here (ownership transfer is 1.1).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import Capability, Role, capabilities_for, capability_set
from app.features.audit import service as audit
from app.features.auth.models import AuthSession, User
from app.features.auth.service import SessionContext
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Invitation, Membership, MembershipStatus, Studio
from app.features.subscriptions import entitlements
from app.features.subscriptions.entitlements import Feature
from app.features.team import schemas
from app.integrations.messaging import get_email_sender

INVITATION_TTL = timedelta(days=7)


def _now() -> datetime:
    return datetime.now(UTC)


async def list_members(db: AsyncSession, ctx: StudioContext) -> list[schemas.MemberOut]:
    rows = await db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.studio_id == ctx.studio_id, Membership.status == MembershipStatus.ACTIVE)
        .order_by(Membership.created_at)
    )
    return [
        schemas.MemberOut(
            id=m.id,
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            phone=u.phone,
            role=Role(m.role),
            joined_at=m.created_at,
            capabilities=capabilities_for(Role(m.role), m.capabilities),
            custom_access=m.capabilities is not None and m.role != Role.OWNER,
        )
        for m, u in rows
    ]


async def _get_member(db: AsyncSession, ctx: StudioContext, membership_id: uuid.UUID) -> Membership:
    member = await db.scalar(
        select(Membership).where(
            Membership.id == membership_id,
            Membership.studio_id == ctx.studio_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    )
    if member is None:
        raise NotFoundError("Team member not found.")
    return member


def _guard_target(ctx: StudioContext, member: Membership) -> None:
    ctx.require(Capability.TEAM_MANAGE)
    if member.role == Role.OWNER:
        raise ForbiddenError("The studio owner can't be changed or removed.", code="owner_protected")
    if member.user_id == ctx.user.id:
        raise ForbiddenError("You can't change your own role.", code="self_change")


async def _check_role_in_plan(db: AsyncSession, ctx: StudioContext, role: Role, *, inviting: bool) -> None:
    """Free is owner only; Starter adds managers; other roles need a plan with team roles."""
    if inviting:
        await entitlements.require(db, ctx.studio_id, Feature.TEAM_LOGINS)
    if role not in (Role.OWNER, Role.MANAGER):
        await entitlements.require(db, ctx.studio_id, Feature.TEAM_ROLES)


async def change_role(
    db: AsyncSession, ctx: StudioContext, membership_id: uuid.UUID, role: str
) -> schemas.MemberOut:
    member = await _get_member(db, ctx, membership_id)
    _guard_target(ctx, member)
    await _check_role_in_plan(db, ctx, Role(role), inviting=False)
    old = member.role
    member.role = Role(role)
    member.capabilities = None  # a new role starts from its own defaults
    audit.record(
        db,
        "team.role_changed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="membership",
        entity_id=member.id,
        data={"from": old, "to": role},
    )
    await db.commit()
    return next(m for m in await list_members(db, ctx) if m.id == member.id)


async def set_access(
    db: AsyncSession, ctx: StudioContext, membership_id: uuid.UUID, data: schemas.AccessUpdate
) -> schemas.MemberOut:
    """Sets which sections a member may see and change, or (None) goes back to their role's defaults.
    Nobody can grant what they can't do themselves."""
    member = await _get_member(db, ctx, membership_id)
    _guard_target(ctx, member)
    if data.capabilities is None:
        member.capabilities = None
    else:
        mine = capability_set(ctx.role, ctx.membership.capabilities)
        if not set(data.capabilities) <= mine:
            raise ForbiddenError("You can only give access you have yourself.", code="access_exceeds_own")
        member.capabilities = sorted(c.value for c in set(data.capabilities))
    audit.record(
        db,
        "team.access_changed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="membership",
        entity_id=member.id,
        data={"capabilities": member.capabilities},
    )
    await db.commit()
    return next(m for m in await list_members(db, ctx) if m.id == member.id)


async def remove_member(db: AsyncSession, ctx: StudioContext, membership_id: uuid.UUID) -> None:
    member = await _get_member(db, ctx, membership_id)
    _guard_target(ctx, member)
    member.status = MembershipStatus.REMOVED
    # Detach the removed user's sessions from this studio immediately.
    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == member.user_id, AuthSession.active_studio_id == ctx.studio_id)
        .values(active_studio_id=None)
    )
    audit.record(
        db,
        "team.member_removed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="membership",
        entity_id=member.id,
    )
    await db.commit()


async def list_invitations(db: AsyncSession, ctx: StudioContext) -> list[schemas.InvitationOut]:
    ctx.require(Capability.TEAM_MANAGE)
    rows = await db.scalars(
        select(Invitation)
        .where(
            Invitation.studio_id == ctx.studio_id,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
            Invitation.expires_at > _now(),
        )
        .order_by(Invitation.created_at.desc())
    )
    return [
        schemas.InvitationOut(
            id=i.id,
            email=i.email,
            role=Role(i.role),
            created_at=i.created_at,
            expires_at=i.expires_at,
        )
        for i in rows
    ]


async def invite(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvitationCreate
) -> schemas.InvitationOut:
    ctx.require(Capability.TEAM_MANAGE)
    await _check_role_in_plan(db, ctx, Role(data.role), inviting=True)
    await rate_limit.hit(f"invite:studio:{ctx.studio_id}", limit=50, window_seconds=86_400)
    already_member = await db.scalar(
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.studio_id == ctx.studio_id,
            Membership.status == MembershipStatus.ACTIVE,
            User.email == data.email,
        )
    )
    if already_member:
        raise ConflictError("This person is already on your team.", code="already_member")
    # Re-inviting replaces any open invitation for the same email.
    await db.execute(
        update(Invitation)
        .where(
            Invitation.studio_id == ctx.studio_id,
            Invitation.email == data.email,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        .values(revoked_at=_now())
    )
    token = security.new_token()
    invitation = Invitation(
        studio_id=ctx.studio_id,
        email=data.email,
        role=Role(data.role),
        token_hash=security.hash_token(token),
        invited_by=ctx.user.id,
        expires_at=_now() + INVITATION_TTL,
    )
    db.add(invitation)
    await db.flush()
    audit.record(
        db,
        "team.invited",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invitation",
        entity_id=invitation.id,
        data={"role": data.role},
    )
    await db.commit()
    await db.refresh(invitation)
    link = f"{get_settings().frontend_url}/invite/{token}"
    inviter = ctx.user.full_name or "A colleague"
    await get_email_sender().send(
        to=data.email,
        subject=f"Join {ctx.studio.name}",
        text=(
            f"{inviter} invited you to join {ctx.studio.name} as {data.role}.\n\n"
            f"Accept within 7 days:\n{link}\n"
        ),
    )
    return schemas.InvitationOut(
        id=invitation.id,
        email=invitation.email,
        role=Role(invitation.role),
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
    )


async def revoke_invitation(db: AsyncSession, ctx: StudioContext, invitation_id: uuid.UUID) -> None:
    ctx.require(Capability.TEAM_MANAGE)
    invitation = await db.scalar(
        select(Invitation).where(
            Invitation.id == invitation_id,
            Invitation.studio_id == ctx.studio_id,
            Invitation.accepted_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.")
    invitation.revoked_at = _now()
    audit.record(
        db,
        "team.invitation_revoked",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invitation",
        entity_id=invitation.id,
    )
    await db.commit()


async def _open_invitation(db: AsyncSession, token: str) -> tuple[Invitation, Studio]:
    row = (
        await db.execute(
            select(Invitation, Studio)
            .join(Studio, Studio.id == Invitation.studio_id)
            .where(
                Invitation.token_hash == security.hash_token(token),
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
                Invitation.expires_at > _now(),
            )
            .with_for_update(of=Invitation)
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError("This invitation is invalid or has expired.", code="invalid_invitation")
    return row[0], row[1]


async def preview_invitation(db: AsyncSession, token: str) -> schemas.InvitationPreview:
    invitation, studio = await _open_invitation(db, token)
    return schemas.InvitationPreview(
        studio_name=studio.name,
        role=Role(invitation.role),
        email=invitation.email,
        expires_at=invitation.expires_at,
    )


async def accept_invitation(db: AsyncSession, ctx: SessionContext, token: str) -> schemas.InvitationAccepted:
    invitation, studio = await _open_invitation(db, token)
    existing = await db.scalar(
        select(Membership).where(Membership.studio_id == studio.id, Membership.user_id == ctx.user.id)
    )
    if existing is not None and existing.status == MembershipStatus.ACTIVE:
        raise ConflictError("You're already a member of this studio.", code="already_member")
    if existing is not None:
        existing.status = MembershipStatus.ACTIVE
        existing.role = Role(invitation.role)
    else:
        db.add(Membership(studio_id=studio.id, user_id=ctx.user.id, role=Role(invitation.role)))
    invitation.accepted_at = _now()
    invitation.accepted_by = ctx.user.id
    studio.solo_mode = False  # someone joined: show the team tools
    if ctx.user.email is None:
        # The invite link was delivered to this address, which proves control of it.
        taken = await db.scalar(select(User.id).where(User.email == invitation.email))
        if taken is None:
            ctx.user.email = invitation.email
            ctx.user.email_verified_at = _now()
    ctx.session.active_studio_id = studio.id
    audit.record(
        db,
        "team.invitation_accepted",
        actor_user_id=ctx.user.id,
        studio_id=studio.id,
        entity_type="invitation",
        entity_id=invitation.id,
    )
    await db.commit()
    return schemas.InvitationAccepted(
        studio_id=studio.id, studio_name=studio.name, role=Role(invitation.role)
    )
