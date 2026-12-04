from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Place

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class PlaceSerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")

    class Meta:
        model = Place
        fields = (
            "id", "name", "description", "address",
            "latitude", "longitude", "formatted_address",
            "owner", "created_at", "updated_at",
        )
        read_only_fields = ("latitude", "longitude", "formatted_address")


class ShareSerializer(serializers.Serializer):
    username = serializers.CharField()
    can_edit = serializers.BooleanField(default=False)
