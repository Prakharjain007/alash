"""Roles and capabilities. Code checks capabilities, never raw roles (ADR 0008)."""

from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    PHOTOGRAPHER = "photographer"
    EDITOR = "editor"
    SALES = "sales"  # front desk: enquiries, clients, bookings and quotations
    ACCOUNTANT = "accountant"  # money: invoices, payments, expenses, reports
    VIEWER = "viewer"  # sees bookings, clients and money, changes nothing (e.g. a partner)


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
    Role.SALES: frozenset(
        {
            Capability.CLIENTS_READ,
            Capability.CLIENTS_WRITE,
            Capability.CREW_READ,
            Capability.BOOKINGS_READ_ALL,
            Capability.BOOKINGS_WRITE,
            Capability.FINANCE_READ,
            Capability.BILLING_MANAGE,
        }
    ),
    Role.ACCOUNTANT: frozenset(
        {
            Capability.CLIENTS_READ,
            Capability.CREW_READ,
            Capability.BOOKINGS_READ_ALL,
            Capability.FINANCE_READ,
            Capability.BILLING_MANAGE,
        }
    ),
    Role.VIEWER: frozenset(
        {Capability.CLIENTS_READ, Capability.CREW_READ, Capability.BOOKINGS_READ_ALL, Capability.FINANCE_READ}
    ),
}

# Roles a member with TEAM_MANAGE may grant. Ownership transfer is a 1.1 feature.
ASSIGNABLE_ROLES = frozenset(
    {Role.MANAGER, Role.PHOTOGRAPHER, Role.EDITOR, Role.SALES, Role.ACCOUNTANT, Role.VIEWER}
)


def capability_set(role: Role, custom: list[str] | None = None) -> frozenset[Capability]:
    """What a member may do: their own access list when the studio set one, else their role's."""
    if role == Role.OWNER or custom is None:
        return ROLE_CAPABILITIES[role]
    return frozenset(Capability(c) for c in custom if c in Capability._value2member_map_)


def has_capability(role: Role, capability: Capability, custom: list[str] | None = None) -> bool:
    return capability in capability_set(role, custom)


def capabilities_for(role: Role, custom: list[str] | None = None) -> list[str]:
    return sorted(c.value for c in capability_set(role, custom))
