import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings, get_settings
from tests.conftest import (
    CSRF_HEADERS,
    ORIGIN,
    PASSWORD,
    add_member,
    bearer,
    make_client,
    signup,
    unique_email,
)

S = "/api/v1/auth"


async def _login(c: httpx.AsyncClient, email: str, password: str = PASSWORD) -> httpx.Response:
    return await c.post(f"{S}/login", json={"email": email, "password": password})


async def test_signup_creates_owner_and_sets_hardened_cookie(client: httpx.AsyncClient) -> None:
    r = await client.post(
        f"{S}/signup",
        json={
            "email": unique_email(),
            "password": PASSWORD,
            "full_name": "A",
            "org_name": "Acme Design",
        },
    )
    assert r.status_code == 201
    cookie = r.headers["set-cookie"].lower()
    for part in ("httponly", "secure", "samesite=strict", "path=/api/v1/auth"):
        assert part in cookie
    assert r.headers["cache-control"] == "no-store"
    me = (await client.get("/api/v1/me", headers=bearer(r.json()["access_token"]))).json()
    assert [(m["role"], m["org_name"]) for m in me["memberships"]] == [("owner", "Acme Design")]


async def test_access_token_claims_and_lifetime(
    client: httpx.AsyncClient, settings: Settings
) -> None:
    acct = await signup(client)
    claims = jwt.decode(acct.token, settings.jwt_secret, algorithms=["HS256"])
    assert set(claims) == {"sub", "iat", "exp", "jti"}  # no organization claim
    assert claims["exp"] - claims["iat"] == 15 * 60


async def test_password_rules_and_strict_bodies(client: httpx.AsyncClient) -> None:
    base = {"email": unique_email(), "full_name": "A", "org_name": "O"}
    short = await client.post(f"{S}/signup", json={**base, "password": "five5"})
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "validation_error"
    six = {**base, "email": unique_email(), "password": "six6ok"}
    assert (await client.post(f"{S}/signup", json=six)).status_code == 201
    extra = await client.post(f"{S}/signup", json={**base, "password": PASSWORD, "role": "owner"})
    assert extra.status_code == 422


async def test_duplicate_email_is_case_insensitive(client: httpx.AsyncClient) -> None:
    acct = await signup(client)
    r = await client.post(
        f"{S}/signup",
        json={"email": acct.email.upper(), "password": PASSWORD, "full_name": "A", "org_name": "O"},
    )
    assert r.status_code == 409


async def test_login_errors_are_generic(client: httpx.AsyncClient) -> None:
    acct = await signup(client)
    wrong_pw = await _login(client, acct.email, "not-the-password-1")
    no_user = await _login(client, unique_email("ghost"))
    assert wrong_pw.status_code == no_user.status_code == 401

    def strip(r: httpx.Response) -> dict[str, object]:
        return {k: v for k, v in r.json()["error"].items() if k != "request_id"}

    assert strip(wrong_pw) == strip(no_user)
    assert (await _login(client, acct.email.upper())).status_code == 200


async def test_deactivated_user_cannot_log_in_or_use_token(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    acct = await signup(client)
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE users SET is_active = false WHERE id = :i"), {"i": acct.user_id}
        )
    assert (await _login(client, acct.email)).status_code == 401
    assert (await client.get("/api/v1/me", headers=acct.headers)).status_code == 401


@pytest.mark.parametrize("kind", ["garbage", "wrong_secret", "expired", "none_alg", "missing_jti"])
async def test_bad_access_tokens_are_rejected(
    client: httpx.AsyncClient, settings: Settings, kind: str
) -> None:
    acct = await signup(client)
    now = datetime.now(UTC)
    claims = {"sub": str(acct.user_id), "iat": now, "exp": now + timedelta(minutes=5), "jti": "x"}
    token = {
        "garbage": "not.a.jwt",
        "wrong_secret": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "expired": jwt.encode(
            {**claims, "exp": now - timedelta(minutes=1)}, settings.jwt_secret, algorithm="HS256"
        ),
        "none_alg": jwt.encode(claims, None, algorithm="none"),
        "missing_jti": jwt.encode(
            {k: v for k, v in claims.items() if k != "jti"}, settings.jwt_secret, algorithm="HS256"
        ),
    }[kind]
    r = await client.get("/api/v1/me", headers=bearer(token))
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


async def _login_cookie(c: httpx.AsyncClient, email: str) -> str:
    r = await _login(c, email)
    assert r.status_code == 200
    return str(r.cookies["refresh_token"])


async def test_refresh_rotates_and_reuse_revokes_the_family(client: httpx.AsyncClient) -> None:
    acct = await signup(client)
    first = await _login_cookie(client, acct.email)
    client.cookies.clear()

    r1 = await client.post(f"{S}/refresh", cookies={"refresh_token": first}, headers=CSRF_HEADERS)
    assert r1.status_code == 200
    second = r1.cookies["refresh_token"]
    assert second != first

    r2 = await client.post(f"{S}/refresh", cookies={"refresh_token": second}, headers=CSRF_HEADERS)
    assert r2.status_code == 200
    third = r2.cookies["refresh_token"]

    # Replaying the first (already rotated) token is theft: the whole family dies.
    replay = await client.post(
        f"{S}/refresh", cookies={"refresh_token": first}, headers=CSRF_HEADERS
    )
    assert replay.status_code == 401
    live = await client.post(f"{S}/refresh", cookies={"refresh_token": third}, headers=CSRF_HEADERS)
    assert live.status_code == 401


async def test_refresh_tokens_are_stored_hashed(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    acct = await signup(client)
    raw = await _login_cookie(client, acct.email)
    async with engine.begin() as conn:
        hashes = (
            (
                await conn.execute(
                    text("SELECT token_hash FROM refresh_tokens WHERE user_id = :u"),
                    {"u": acct.user_id},
                )
            )
            .scalars()
            .all()
        )
    assert raw not in hashes and all(len(h) == 64 for h in hashes)


async def test_expired_refresh_token_is_rejected(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    acct = await signup(client)
    raw = await _login_cookie(client, acct.email)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE refresh_tokens SET expires_at = now() - interval '1 second' WHERE user_id = :u"
            ),
            {"u": acct.user_id},
        )
    client.cookies.clear()
    r = await client.post(f"{S}/refresh", cookies={"refresh_token": raw}, headers=CSRF_HEADERS)
    assert r.status_code == 401


async def test_refresh_requires_custom_header_and_matching_origin(
    client: httpx.AsyncClient,
) -> None:
    acct = await signup(client)
    raw = await _login_cookie(client, acct.email)
    client.cookies.clear()
    cases = [
        {},
        {"Origin": ORIGIN},
        {"X-Requested-With": "fetch"},
        {"Origin": "https://evil.example", "X-Requested-With": "fetch"},
    ]
    for headers in cases:
        r = await client.post(f"{S}/refresh", cookies={"refresh_token": raw}, headers=headers)
        assert r.status_code == 403, headers
        assert r.json()["error"]["code"] == "csrf_rejected"
    out = await client.post(
        f"{S}/logout", cookies={"refresh_token": raw}, headers={"Origin": "https://evil.example"}
    )
    assert out.status_code == 403


async def test_logout_revokes_the_session(client: httpx.AsyncClient) -> None:
    acct = await signup(client)
    raw = await _login_cookie(client, acct.email)
    client.cookies.clear()
    out = await client.post(f"{S}/logout", cookies={"refresh_token": raw}, headers=CSRF_HEADERS)
    assert out.status_code == 204
    r = await client.post(f"{S}/refresh", cookies={"refresh_token": raw}, headers=CSRF_HEADERS)
    assert r.status_code == 401


async def test_login_is_rate_limited_per_email_and_per_ip(app: FastAPI, settings: Settings) -> None:
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"rl_login_email": (3, 60), "rl_login_ip": (6, 60)}
    )
    async with make_client(app, ip="10.1.1.1") as c:
        email = unique_email("rl")
        codes = [(await _login(c, email)).status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]
        limited = await _login(c, email)
        assert limited.status_code == 429
        assert int(limited.headers["retry-after"]) > 0
        assert limited.json()["error"]["code"] == "rate_limited"
        # Different emails from one IP hit the IP limit instead.
        codes = [(await _login(c, unique_email("rl"))).status_code for _ in range(4)]
        assert codes[-1] == 429
    # Another IP is unaffected.
    async with make_client(app, ip="10.2.2.2") as other:
        assert (await _login(other, unique_email("rl"))).status_code == 401


async def test_signup_refresh_and_accept_are_rate_limited(app: FastAPI, settings: Settings) -> None:
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"rl_signup_ip": (1, 60), "rl_refresh_ip": (1, 60), "rl_accept_ip": (1, 60)}
    )
    async with make_client(app, ip="10.3.3.3") as c:
        body = {"email": unique_email(), "password": PASSWORD, "full_name": "A", "org_name": "O"}
        assert (await c.post(f"{S}/signup", json=body)).status_code == 201
        assert (
            await c.post(f"{S}/signup", json={**body, "email": unique_email()})
        ).status_code == 429
        for expected in (401, 429):
            r = await c.post(f"{S}/refresh", cookies={"refresh_token": "x"}, headers=CSRF_HEADERS)
            assert r.status_code == expected
        payload = {"token": f"{uuid.uuid4()}.{'a' * 30}", "password": PASSWORD, "full_name": "N"}
        assert (await c.post(f"{S}/accept-invite", json=payload)).status_code == 400
        assert (await c.post(f"{S}/accept-invite", json=payload)).status_code == 429


async def test_invitation_rate_limit_is_per_org_and_user(app: FastAPI, settings: Settings) -> None:
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"rl_invite_user": (2, 60)}
    )
    async with make_client(app) as c:
        owner = await signup(c)
        codes = []
        for _ in range(3):
            r = await c.post(
                f"/api/v1/orgs/{owner.org_id}/invitations",
                headers=owner.headers,
                json={"email": unique_email(), "role": "viewer"},
            )
            codes.append(r.status_code)
        assert codes == [201, 201, 429]


async def _invite(c: httpx.AsyncClient, owner, email: str, role: str = "viewer") -> str:  # type: ignore[no-untyped-def]
    r = await c.post(
        f"/api/v1/orgs/{owner.org_id}/invitations",
        headers=owner.headers,
        json={"email": email, "role": role},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["token"])


async def test_invitation_is_single_use_and_stored_hashed(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    owner = await signup(client)
    email = unique_email("inv")
    token = await _invite(client, owner, email, "finance")
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.current_org', :o, true)"), {"o": str(owner.org_id)}
        )
        stored = (await conn.execute(text("SELECT token_hash FROM invitations"))).scalars().all()
    assert token not in stored

    body = {"token": token, "password": PASSWORD, "full_name": "New Hire"}
    first = await client.post(f"{S}/accept-invite", json=body)
    assert first.status_code == 200
    second = await client.post(f"{S}/accept-invite", json=body)
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "invalid_invitation"
    me = (await client.get("/api/v1/me", headers=bearer(first.json()["access_token"]))).json()
    assert me["memberships"][0]["role"] == "finance"


async def test_concurrent_accepts_admit_exactly_one(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    owner = await signup(client)
    token = await _invite(client, owner, unique_email("race"))
    body = {"token": token, "password": PASSWORD, "full_name": "Racer"}

    async def go() -> int:
        async with make_client(app) as c:
            return (await c.post(f"{S}/accept-invite", json=body)).status_code

    codes = sorted(await asyncio.gather(go(), go(), go()))
    assert codes == [200, 400, 400]


async def test_expired_and_forged_invitations_are_rejected(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    owner = await signup(client)
    token = await _invite(client, owner, unique_email("old"))
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.current_org', :o, true)"), {"o": str(owner.org_id)}
        )
        await conn.execute(text("UPDATE invitations SET expires_at = now() - interval '1 second'"))
    body = {"password": PASSWORD, "full_name": "X"}
    assert (
        await client.post(f"{S}/accept-invite", json={**body, "token": token})
    ).status_code == 400
    forged = f"{owner.org_id}.{'z' * 43}"
    assert (
        await client.post(f"{S}/accept-invite", json={**body, "token": forged})
    ).status_code == 400
    assert (
        await client.post(f"{S}/accept-invite", json={**body, "token": "x" * 40})
    ).status_code == 400


async def test_wrong_password_for_existing_user_does_not_consume_the_invitation(
    client: httpx.AsyncClient,
) -> None:
    owner = await signup(client)
    other = await signup(client)
    token = await _invite(client, owner, other.email, "viewer")
    bad = await client.post(
        f"{S}/accept-invite", json={"token": token, "password": "wrong-password-123"}
    )
    assert bad.status_code == 401
    good = await client.post(f"{S}/accept-invite", json={"token": token, "password": PASSWORD})
    assert good.status_code == 200
    me = (await client.get("/api/v1/me", headers=bearer(good.json()["access_token"]))).json()
    assert {m["org_id"] for m in me["memberships"]} == {str(owner.org_id), str(other.org_id)}


async def test_reinvite_replaces_the_pending_token(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    email = unique_email("again")
    old = await _invite(client, owner, email)
    new = await _invite(client, owner, email)
    body = {"password": PASSWORD, "full_name": "X"}
    assert (await client.post(f"{S}/accept-invite", json={**body, "token": old})).status_code == 400
    assert (await client.post(f"{S}/accept-invite", json={**body, "token": new})).status_code == 200


async def test_suspended_member_loses_access_but_keeps_own_membership_listing(
    client: httpx.AsyncClient,
) -> None:
    owner = await signup(client)
    viewer = await add_member(client, owner, "viewer")
    members = (
        await client.get(f"/api/v1/orgs/{owner.org_id}/members", headers=owner.headers)
    ).json()["items"]
    mid = next(m["id"] for m in members if m["role"] == "viewer")
    r = await client.patch(
        f"/api/v1/orgs/{owner.org_id}/members/{mid}",
        headers=owner.headers,
        json={"status": "suspended"},
    )
    assert r.status_code == 200
    # The viewer could never read /members, so probe a route they can reach through the org gate.
    probe = await client.get(f"/api/v1/orgs/{owner.org_id}/members", headers=viewer.headers)
    assert probe.status_code == 404
    me = (await client.get("/api/v1/me", headers=viewer.headers)).json()
    assert me["memberships"][0]["status"] == "suspended"
