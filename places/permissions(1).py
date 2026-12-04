from rest_framework.permissions import BasePermission

SAFE = ("GET", "HEAD", "OPTIONS")


class PlaceObjectPermission(BasePermission):
    """Autorización por objeto con Django Guardian.

    - Lectura: requiere permiso `view_place` sobre el objeto.
    - Escritura: requiere `change_place`.
    - Borrado: requiere `delete_place`.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE:
            perm = "places.view_place"
        elif request.method == "DELETE":
            perm = "places.delete_place"
        else:
            perm = "places.change_place"
        return request.user.has_perm(perm, obj)
