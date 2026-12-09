from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from arcade.services.audit_service import log_admin_action


class AdminLoginThrottle(ScopedRateThrottle):
    scope = "admin_login"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AdminLoginThrottle])
def admin_login(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    if not username or not password:
        return Response(
            {"detail": "Username and password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(request=request, username=username, password=password)
    if not user or not user.is_active or not user.is_staff:
        return Response(
            {"detail": "Invalid administrator credentials."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    log_admin_action(
        request,
        action="ADMIN_LOGIN",
        target_model="User",
        target_id=str(user.pk),
        details={"username": user.username},
        user=user,
    )
    return Response(
        {
            "token": token.key,
            "user": {
                "id": user.pk,
                "username": user.username,
                "is_superuser": user.is_superuser,
            },
        }
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_logout(request):
    Token.objects.filter(user=request.user).delete()
    log_admin_action(
        request,
        action="ADMIN_LOGOUT",
        target_model="User",
        target_id=str(request.user.pk),
    )
    return Response({"detail": "Logged out successfully."})


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_me(request):
    return Response(
        {
            "id": request.user.pk,
            "username": request.user.username,
            "is_superuser": request.user.is_superuser,
        }
    )

