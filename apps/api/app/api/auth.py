from typing import Annotated

from fastapi import APIRouter, Cookie, Header, Request, Response

from app.api.deps import LimiterDep, SessionDep, SettingsDep, client_ip
from app.core.config import Settings
from app.core.ratelimit import email_key
from app.core.security import require_csrf
from app.schemas.auth import (
    AcceptInviteRequest,
    AuthResponse,
    LoginRequest,
    SignupRequest,
)
from app.services import auth as svc

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _respond(response: Response, settings: Settings, tokens: svc.Tokens) -> AuthResponse:
    response.set_cookie(
        COOKIE,
        tokens.refresh_token,
        max_age=settings.refresh_token_ttl_days * 86400,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/signup", operation_id="signup", status_code=201)
async def signup(
    body: SignupRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    limiter: LimiterDep,
) -> AuthResponse:
    await limiter.hit(f"rl:signup:ip:{client_ip(request)}", settings.rl_signup_ip)
    await limiter.hit(f"rl:signup:email:{email_key(body.email)}", settings.rl_signup_email)
    tokens = await svc.signup(
        session,
        settings,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        org_name=body.org_name,
    )
    return _respond(response, settings, tokens)


@router.post("/login", operation_id="login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    limiter: LimiterDep,
) -> AuthResponse:
    await limiter.hit(f"rl:login:ip:{client_ip(request)}", settings.rl_login_ip)
    await limiter.hit(f"rl:login:email:{email_key(body.email)}", settings.rl_login_email)
    tokens = await svc.login(session, settings, email=body.email, password=body.password)
    return _respond(response, settings, tokens)


@router.post("/refresh", operation_id="refresh")
async def refresh(
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    limiter: LimiterDep,
    refresh_token: Annotated[str | None, Cookie()] = None,
    origin: Annotated[str | None, Header()] = None,
    x_requested_with: Annotated[str | None, Header()] = None,
) -> AuthResponse:
    require_csrf(origin, x_requested_with, settings.origins)
    await limiter.hit(f"rl:refresh:ip:{client_ip(request)}", settings.rl_refresh_ip)
    tokens = await svc.refresh(session, settings, refresh_token)
    return _respond(response, settings, tokens)


@router.post("/logout", operation_id="logout", status_code=204)
async def logout(
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    refresh_token: Annotated[str | None, Cookie()] = None,
    origin: Annotated[str | None, Header()] = None,
    x_requested_with: Annotated[str | None, Header()] = None,
) -> None:
    require_csrf(origin, x_requested_with, settings.origins)
    await svc.logout(session, refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/accept-invite", operation_id="acceptInvite")
async def accept_invite(
    body: AcceptInviteRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    limiter: LimiterDep,
) -> AuthResponse:
    await limiter.hit(f"rl:accept:ip:{client_ip(request)}", settings.rl_accept_ip)
    tokens = await svc.accept_invite(
        session, settings, token=body.token, password=body.password, full_name=body.full_name
    )
    return _respond(response, settings, tokens)
