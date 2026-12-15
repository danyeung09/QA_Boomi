"""Access control for the API.

- APP_PASSWORD set: every request must send it as a bearer token.
- APP_PASSWORD not set: only requests from this machine are accepted, so exposing
  the server without a password fails closed instead of leaving it open.
"""

import ipaddress
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

_bearer = HTTPBearer(auto_error=False, description="The server's APP_PASSWORD")


def _is_loopback(host: str | None) -> bool:
    try:
        address = ipaddress.ip_address(host or "")
    except ValueError:
        return False
    return (getattr(address, "ipv4_mapped", None) or address).is_loopback


def _is_local(request: Request) -> bool:
    # The Host check stops a website from reaching us by pointing its own domain
    # name at 127.0.0.1 (DNS rebinding).
    host = request.url.hostname
    return (
        request.client is not None
        and _is_loopback(request.client.host)
        and (host == "localhost" or _is_loopback(host))
    )


def require_access(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)
) -> None:
    password = get_settings().app_password
    if not password:
        if not _is_local(request):
            raise HTTPException(
                403, "This server only accepts local connections until APP_PASSWORD is set."
            )
        return

    supplied = credentials.credentials if credentials else ""
    if not secrets.compare_digest(supplied.encode(), password.encode()):
        raise HTTPException(401, "Password required", headers={"WWW-Authenticate": "Bearer"})


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/check", dependencies=[Depends(require_access)])
def check():
    return {"ok": True}
