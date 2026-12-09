from typing import Optional
from django.core import signing
from rest_framework.exceptions import AuthenticationFailed
from arcade.models import Player

_TOKEN_SALT = "freshbites-player-token-v1"
_TOKEN_MAX_AGE_SECONDS = 60 * 60 * 24 * 14  # 14 days


def issue_player_token(player: Player) -> str:
    payload = {"pid": player.pk, "code": player.player_code}
    return signing.dumps(payload, salt=_TOKEN_SALT)


def resolve_player_from_token(token: str) -> Player:
    if not token:
        raise AuthenticationFailed("Player session token is required.")
    try:
        payload = signing.loads(token, salt=_TOKEN_SALT, max_age=_TOKEN_MAX_AGE_SECONDS)
    except signing.SignatureExpired as exc:
        raise AuthenticationFailed("Player session expired. Please sign in with your mobile & Player ID.") from exc
    except signing.BadSignature as exc:
        raise AuthenticationFailed("Invalid player session token.") from exc

    player_id = payload.get("pid")
    player_code = payload.get("code")
    player = Player.objects.filter(pk=player_id, player_code=player_code, is_active=True).first()
    if not player:
        raise AuthenticationFailed("Player account not found or inactive.")
    return player


def get_request_player(request) -> Player:
    header_token = request.headers.get("X-Player-Token", "").strip()
    return resolve_player_from_token(header_token)


def get_optional_request_player(request) -> Optional[Player]:
    header_token = request.headers.get("X-Player-Token", "").strip()
    if not header_token:
        return None
    try:
        return resolve_player_from_token(header_token)
    except AuthenticationFailed:
        return None

