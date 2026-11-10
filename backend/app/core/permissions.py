"""Roles and capabilities. Code checks capabilities, never raw roles (ADR 0008)."""

from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    PHOTOGRAPHER = "photographer"
    EDITOR = "editor"


class Capability(StrEnum):
    STUDIO_MANAGE = "studio.manage"  # profile, branding, settings
    TEAM_MANAGE = "team.manage"  # invite, change roles, remove
    CLIENTS_READ = "clients.read"
    CLIENTS_WRITE = "clients.write"
    CREW_READ = "crew.read"
    CREW_WRITE = "crew.write"
    BOOKINGS_READ_ALL = "bookings.read_all"  # every booking in the studio
    BOOKINGS_READ_ASSIGNED = "bookings.read_assigned"  # only functions the member is assigned to
    BOOKINGS_WRITE = "bookings.write"
    MEDIA_MANAGE = "media.manage"  # every booking's photos, folders, Drive connection, galleries
    MEDIA_UPLOAD = "media.upload"  # upload to bookings the member is assigned to
    BILLING_MANAGE = "billing.manage"  # invoices, payments, expenses, quotations, letterheads
    FINANCE_READ = "finance.read"  # package amounts, advances, crew rates


_STAFF_ASSIGNED_ONLY = frozenset(
    {Capability.BOOKINGS_READ_ASSIGNED, Capability.CREW_READ, Capability.MEDIA_UPLOAD}
)
ROLE_CAPABILITIES: dict[Role, frozenset[Capability]] = {
    Role.OWNER: frozenset(Capability),
    # Managers hold every V1 capability; services still stop them from touching owners.
    Role.MANAGER: frozenset(Capability),
    Role.PHOTOGRAPHER: _STAFF_ASSIGNED_ONLY,
    Role.EDITOR: _STAFF_ASSIGNED_ONLY,
}

# Roles a member with TEAM_MANAGE may grant. Ownership transfer is a 1.1 feature.
ASSIGNABLE_ROLES = frozenset({Role.MANAGER, Role.PHOTOGRAPHER, Role.EDITOR})


def has_capability(role: Role, capability: Capability) -> bool:
    return capability in ROLE_CAPABILITIES[role]


def capabilities_for(role: Role) -> list[str]:
    return sorted(c.value for c in ROLE_CAPABILITIES[role])
