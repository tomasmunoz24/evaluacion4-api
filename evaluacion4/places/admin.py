from django.contrib import admin
from guardian.admin import GuardedModelAdmin

from .models import Place


@admin.register(Place)
class PlaceAdmin(GuardedModelAdmin):
    list_display = ("name", "owner", "address", "created_at")
