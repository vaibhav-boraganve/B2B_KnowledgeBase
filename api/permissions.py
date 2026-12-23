from rest_framework.permissions import BasePermission

from .models import Company


class IsAdminUser(BasePermission):
    """Allow only users whose Company has the ADMIN role.

    Deliberately ignores Django's is_staff / is_superuser flags.
    """

    message = 'Only platform admins can access this resource.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        # A user can lack a Company if it was deleted; treat that as "not admin".
        company = getattr(request.user, 'company', None)
        return company is not None and company.role == Company.Role.ADMIN
