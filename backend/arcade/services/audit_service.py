from typing import Optional
from arcade.models import AdminAuditLog


def get_client_ip(request) -> Optional[str]:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_admin_action(
    request,
    action: str,
    target_model: str,
    target_id: str = "",
    details: Optional[dict] = None,
    user=None,
) -> AdminAuditLog:
    actor = user or (request.user if getattr(request, "user", None) and request.user.is_authenticated else None)
    return AdminAuditLog.objects.create(
        admin_user=actor,
        action=action,
        target_model=target_model,
        target_id=str(target_id),
        details=details or {},
        ip_address=get_client_ip(request),
    )

