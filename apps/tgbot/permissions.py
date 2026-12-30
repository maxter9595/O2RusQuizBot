"""RBAC permissions for the REST API.

Roles are modelled as Django auth groups:
- ``ADMIN``    — full access (equivalent to superuser for the API);
- ``OPERATOR`` — can manage quiz content (questions/tournaments) and read results;
- ``VIEWER``   — read-only access.

Assign groups to the API user (``auth.User``) via the admin panel or a
management command.
"""

from rest_framework.permissions import BasePermission


class HasGroupPermission(BasePermission):
    """Allow access when the user belongs to one of ``allowed_groups``."""

    allowed_groups: frozenset = frozenset()

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser:
            return True
        user_groups = set(user.groups.values_list("name", flat=True))
        return bool(user_groups & set(self.allowed_groups))


class IsAdmin(BasePermission):
    """ADMIN group only (or superuser)."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return user.is_superuser or user.groups.filter(name="ADMIN").exists()


class IsOperatorOrAdmin(BasePermission):
    """OPERATOR or ADMIN group (or superuser)."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser:
            return True
        return user.groups.filter(name__in=["ADMIN", "OPERATOR"]).exists()


class IsViewerOrAbove(BasePermission):
    """VIEWER, OPERATOR or ADMIN group (or superuser)."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser:
            return True
        return user.groups.filter(name__in=["ADMIN", "OPERATOR", "VIEWER"]).exists()
