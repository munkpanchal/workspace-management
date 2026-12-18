import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import TenantContext, require
from app.core.permissions import has_permission
from app.schemas.common import Page
from app.schemas.projects import (
    CostCreate,
    CostOut,
    CostPatch,
    ProjectCreate,
    ProjectOut,
    ProjectPatch,
)
from app.services import projects as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["projects"])
Read = Annotated[TenantContext, require("project:read")]
Write = Annotated[TenantContext, require("project:write")]
CostRead = Annotated[TenantContext, require("cost:read")]
CostWrite = Annotated[TenantContext, require("cost:write")]

# Cost totals are a cost field: they are queried and returned only for roles with cost:read,
# and exclude_unset drops the key itself so other roles never see even a null.


def _sees_costs(ctx: TenantContext) -> bool:
    return has_permission(ctx.role, "cost:read")


@router.get("/projects", operation_id="listProjects", response_model_exclude_unset=True)
async def list_projects(
    ctx: Read,
    q: Annotated[str | None, Query(max_length=100)] = None,
    client_id: uuid.UUID | None = None,
    status: Literal["active", "on_hold", "completed", "cancelled"] | None = None,
    billing_type: Literal["fixed", "retainer"] | None = None,
    sort: Annotated[str | None, Query(max_length=30)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[ProjectOut]:
    return await svc.list_projects(
        ctx,
        include_costs=_sees_costs(ctx),
        q=q,
        client_id=client_id,
        status=status,
        billing_type=billing_type,
        sort=sort,
        page=page,
        limit=limit,
    )


@router.post(
    "/projects", operation_id="createProject", status_code=201, response_model_exclude_unset=True
)
async def create_project(body: ProjectCreate, ctx: Write) -> ProjectOut:
    return await svc.create_project(ctx, body, _sees_costs(ctx))


@router.get("/projects/{project_id}", operation_id="getProject", response_model_exclude_unset=True)
async def get_project(project_id: uuid.UUID, ctx: Read) -> ProjectOut:
    return await svc.get_project(ctx, project_id, _sees_costs(ctx))


@router.patch(
    "/projects/{project_id}", operation_id="updateProject", response_model_exclude_unset=True
)
async def update_project(project_id: uuid.UUID, body: ProjectPatch, ctx: Write) -> ProjectOut:
    return await svc.update_project(ctx, project_id, body, _sees_costs(ctx))


@router.delete("/projects/{project_id}", operation_id="deleteProject", status_code=204)
async def delete_project(project_id: uuid.UUID, ctx: Write) -> Response:
    await svc.delete_project(ctx, project_id)
    return Response(status_code=204)


@router.get("/projects/{project_id}/costs", operation_id="listProjectCosts")
async def list_costs(
    project_id: uuid.UUID,
    ctx: CostRead,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[CostOut]:
    return await svc.list_costs(ctx, project_id, page, limit)


@router.post("/projects/{project_id}/costs", operation_id="createProjectCost", status_code=201)
async def create_cost(project_id: uuid.UUID, body: CostCreate, ctx: CostWrite) -> CostOut:
    return await svc.create_cost(ctx, project_id, body)


@router.patch("/projects/{project_id}/costs/{cost_id}", operation_id="updateProjectCost")
async def update_cost(
    project_id: uuid.UUID, cost_id: uuid.UUID, body: CostPatch, ctx: CostWrite
) -> CostOut:
    return await svc.update_cost(ctx, project_id, cost_id, body)


@router.delete(
    "/projects/{project_id}/costs/{cost_id}", operation_id="deleteProjectCost", status_code=204
)
async def delete_cost(project_id: uuid.UUID, cost_id: uuid.UUID, ctx: CostWrite) -> Response:
    await svc.delete_cost(ctx, project_id, cost_id)
    return Response(status_code=204)
