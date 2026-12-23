from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from .serializers import LoginSerializer, RegisterSerializer


class RegisterView(APIView):
    """POST /api/auth/register/ (public)"""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data['username'],
                    email=data['email'],
                    password=data['password'],
                )
                # The post_save signal has already created the Company + api_key.
                company = user.company
                company.company_name = data['company_name']
                company.save(update_fields=['company_name'])
        except IntegrityError:
            # Two simultaneous requests can both pass the serializer's check.
            return Response(
                {'username': ['A user with that username already exists.']},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'username': user.username,
                'company_name': company.company_name,
                'api_key': company.api_key,
                'access': str(AccessToken.for_user(user)),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """POST /api/auth/login/ (public)"""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(request, **serializer.validated_data)
        if user is None:
            # Returned directly: with no authentication_classes, DRF would turn
            # a raised AuthenticationFailed into a 403.
            return Response(
                {'detail': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                'access': str(AccessToken.for_user(user)),
                'company_name': user.company.company_name,
                'api_key': user.company.api_key,
            }
        )
