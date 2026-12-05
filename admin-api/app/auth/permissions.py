"""Who may do what. Services call require(); roles can be narrowed here later."""

from enum import StrEnum

from app.auth.models import Role, User
from app.core.errors import AppError


class Permission(StrEnum):
    CLINICAL_READ = "clinical.read"
    CLINICAL_WRITE = "clinical.write"
    MANAGE_USERS = "users.manage"
    READ_AUDIT = "audit.read"
    HARD_DELETE = "records.delete"


CLINICAL = frozenset({Permission.CLINICAL_READ, Permission.CLINICAL_WRITE})
GRANTS: dict[str, frozenset[Permission]] = {
    Role.ADMIN: frozenset(Permission),
    Role.COUNSELLOR: CLINICAL,
}


def require(user: User, permission: Permission) -> None:
    if permission not in GRANTS.get(user.role, frozenset()):
        raise AppError(403, "You do not have access to this.")
