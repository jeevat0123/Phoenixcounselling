"""/api/auth. Thin: the rules live in service.py."""

import uuid

from fastapi import APIRouter, Request, Response

from app.auth import cookies, schemas, service
from app.auth.dependencies import ActiveSession, AnySession, AppSettings, CurrentUser, Db, Info
from app.auth.models import SessionState

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    body: schemas.LoginIn,
    request: Request,
    response: Response,
    db: Db,
    settings: AppSettings,
    info: Info,
) -> schemas.LoginOut:
    result = await service.login(
        db,
        settings,
        email=body.email,
        password=body.password,
        request=info,
        old_token=request.cookies.get(cookies.SESSION_COOKIE),
        device_token=request.cookies.get(cookies.DEVICE_COOKIE),
    )
    cookies.set_session(response, settings, result.session)
    return schemas.LoginOut(
        mfa_required=result.session.state is SessionState.MFA_PENDING,
        mfa_setup_required=result.mfa_setup_required,
    )


@router.post("/mfa/verify", status_code=204)
async def verify(
    body: schemas.VerifyIn,
    response: Response,
    db: Db,
    settings: AppSettings,
    info: Info,
    signed_in: AnySession,
) -> None:
    issued, device_token = await service.verify_mfa(
        db, settings, signed_in, code=body.code, trust_device=body.trust_device, request=info
    )
    cookies.set_session(response, settings, issued)
    if device_token:
        cookies.set_device(response, settings, device_token)


@router.post("/mfa/setup")
async def setup(db: Db, signed_in: AnySession) -> schemas.SetupOut:
    return schemas.SetupOut(otpauth_uri=await service.start_mfa_setup(db, signed_in))


@router.post("/mfa/confirm")
async def confirm(
    body: schemas.CodeIn,
    response: Response,
    db: Db,
    settings: AppSettings,
    info: Info,
    signed_in: AnySession,
) -> schemas.RecoveryCodesOut:
    issued, codes = await service.confirm_mfa_setup(
        db, settings, signed_in, code=body.code, request=info
    )
    cookies.set_session(response, settings, issued)
    return schemas.RecoveryCodesOut(recovery_codes=codes)


@router.post("/logout", status_code=204)
async def logout(
    response: Response, db: Db, settings: AppSettings, info: Info, signed_in: ActiveSession
) -> None:
    await service.logout(db, signed_in, info)
    cookies.clear(response, settings, cookies.SESSION_COOKIE, cookies.CSRF_COOKIE)


@router.get("/me")
async def me(db: Db, settings: AppSettings, signed_in: ActiveSession) -> schemas.MeOut:
    # Open to a temporary password too: this is how the app learns that it must be changed.
    user = signed_in.user
    return schemas.MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        mfa_enabled=user.mfa_enabled,
        must_change_password=user.must_change_password,
        recovery_codes_left=await service.recovery_codes_left(db, user),
        # This request counted as activity, so the whole idle period is ahead.
        idle_seconds_left=settings.session_idle_minutes * 60,
    )


@router.get("/devices")
async def devices(db: Db, user: CurrentUser) -> schemas.DeviceList:
    items = [schemas.DeviceOut.model_validate(d) for d in await service.list_devices(db, user)]
    return schemas.DeviceList(items=items, total=len(items))


@router.delete("/devices/{device_id}", status_code=204)
async def revoke_device(device_id: uuid.UUID, db: Db, info: Info, user: CurrentUser) -> None:
    await service.revoke_device(db, user, device_id, info)


@router.post("/password", status_code=204)
async def change_password(
    body: schemas.PasswordIn,
    response: Response,
    db: Db,
    settings: AppSettings,
    info: Info,
    signed_in: ActiveSession,
) -> None:
    issued = await service.change_password(
        db,
        settings,
        signed_in,
        current=body.current_password,
        new=body.new_password,
        request=info,
    )
    cookies.set_session(response, settings, issued)
    cookies.clear(response, settings, cookies.DEVICE_COOKIE)
