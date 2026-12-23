from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Company, KBEntry, QueryLog


class RegisterSerializer(serializers.ModelSerializer):
    """Validates registration input.

    `role` and `api_key` are not declared, so sending them has no effect.
    Username uniqueness is checked by the validator ModelSerializer derives
    from the User model.
    """

    company_name = serializers.CharField(
        max_length=Company._meta.get_field('company_name').max_length,
    )
    email = serializers.EmailField(
        max_length=User._meta.get_field('email').max_length,
    )

    class Meta:
        model = User
        fields = ['username', 'password', 'company_name', 'email']
        extra_kwargs = {
            'password': {'write_only': True, 'trim_whitespace': False},
        }

    def validate(self, attrs):
        user = User(username=attrs['username'], email=attrs['email'])
        try:
            validate_password(attrs['password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': exc.messages})
        return attrs


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class KBQuerySerializer(serializers.Serializer):
    search = serializers.CharField(
        max_length=QueryLog._meta.get_field('search_term').max_length,
    )


class KBEntrySerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)  # the API contract uses string ids

    class Meta:
        model = KBEntry
        fields = ['id', 'question', 'answer', 'category']
