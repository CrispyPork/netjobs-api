from rest_framework.permissions import BasePermission, IsAuthenticated

class HasModelPerm(BasePermission):
    def __init__(self, perm): self.perm = perm
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.has_perm(self.perm))

class AnyOf(BasePermission):
    def __init__(self, *perms): self.perms = perms
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and any(u.has_perm(p) for p in self.perms))

class PermByActionMixin:
    permission_classes_by_action = {}
    def get_permissions(self):
        classes = self.permission_classes_by_action.get(self.action, self.permission_classes)
        return [c() if isinstance(c, type) else c for c in classes]
