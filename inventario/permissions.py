from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_store_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.is_superuser)
    )


class IsStoreAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_store_admin(request.user)


class IsStoreAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return is_store_admin(request.user)


class StoreSalesPermission(BasePermission):
    def has_permission(self, request, view):
        if is_store_admin(request.user):
            return True
        return bool(
            request.user
            and request.user.is_authenticated
            and request.method in (*SAFE_METHODS, 'POST')
        )
