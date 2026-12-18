from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import UserContext, user_context
from app.schemas.auth import MeResponse
from app.services import auth as svc

router = APIRouter(tags=["me"])


@router.get("/me", operation_id="getMe")
async def get_me(ctx: Annotated[UserContext, Depends(user_context)]) -> MeResponse:
    return await svc.me(ctx.session, ctx.user_id)
