import uuid
from typing import Any

from sqlalchemy import Row, func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import TenantContext
from app.core.errors import AppError, not_found
from app.models.agency import Client, Project, ProjectCost
from app.schemas.common import Page
from app.schemas.projects import (
    CostCreate,
    CostOut,
    CostPatch,
    ProjectCreate,
    ProjectOut,
    ProjectPatch,
)
from app.services import audit
from app.services.common import escape_like, field_error, field_errors, order_by, paginate, violated

_SORTS = {
    "code": Project.code,
    "name": Project.name,
    "created_at": Project.created_at,
    "start_date": Project.start_date,
}
_COST_FIELDS = (
    "project_id",
    "vendor_name",
    "category",
    "description",
    "amount_paise",
    "incurred_on",
)


def _cost_totals() -> Any:
    return (
        select(ProjectCost.project_id, func.sum(ProjectCost.amount_paise).label("total"))
        .group_by(ProjectCost.project_id)
        .subquery()
    )


def _project_select(include_costs: bool) -> Any:
    stmt = select(Project, Client.name.label("client_name")).join(
        Client, (Client.id == Project.client_id) & (Client.org_id == Project.org_id)
    )
    if include_costs:
        totals = _cost_totals()
        stmt = stmt.add_columns(func.coalesce(totals.c.total, 0).label("cost_total")).outerjoin(
            totals, totals.c.project_id == Project.id
        )
    return stmt


def _out(row: Row[Any], include_costs: bool) -> ProjectOut:
    project: Project = row[0]
    data: dict[str, Any] = {
        "id": project.id,
        "client_id": project.client_id,
        "client_name": row.client_name,
        "code": project.code,
        "name": project.name,
        "billing_type": project.billing_type,
        "status": project.status,
        "budget_paise": project.budget_paise,
        "start_date": project.start_date,
        "end_date": project.end_date,
        "created_at": project.created_at,
    }
    # Only set for cost:read. Left unset, the field is omitted from the response entirely.
    if include_costs:
        data["cost_total_paise"] = int(row.cost_total)
    return ProjectOut(**data)


async def list_projects(
    ctx: TenantContext,
    *,
    include_costs: bool,
    q: str | None,
    client_id: uuid.UUID | None,
    status: str | None,
    billing_type: str | None,
    sort: str | None,
    page: int,
    limit: int,
) -> Page[ProjectOut]:
    cond = [Project.org_id == ctx.org_id]
    if client_id:
        cond.append(Project.client_id == client_id)
    if status:
        cond.append(Project.status == status)
    if billing_type:
        cond.append(Project.billing_type == billing_type)
    if q:
        like = f"%{escape_like(q.strip())}%"
        cond.append(Project.name.ilike(like) | Project.code.ilike(like))
    total = (
        await ctx.session.execute(select(func.count()).select_from(Project).where(*cond))
    ).scalar_one()
    rows = (
        await ctx.session.execute(
            paginate(
                _project_select(include_costs)
                .where(*cond)
                .order_by(*order_by(sort, _SORTS, "-created_at", Project.id)),
                page,
                limit,
            )
        )
    ).all()
    return Page(items=[_out(r, include_costs) for r in rows], total=total, page=page, limit=limit)


async def get_project(ctx: TenantContext, project_id: uuid.UUID, include_costs: bool) -> ProjectOut:
    row = (
        await ctx.session.execute(
            _project_select(include_costs).where(
                Project.id == project_id, Project.org_id == ctx.org_id
            )
        )
    ).first()
    if row is None:
        raise not_found()
    return _out(row, include_costs)


def _check_dates(start: Any, end: Any) -> None:
    if start is not None and end is not None and end < start:
        raise field_error("end_date", "End date cannot be before the start date")


async def create_project(
    ctx: TenantContext, body: ProjectCreate, include_costs: bool
) -> ProjectOut:
    _check_dates(body.start_date, body.end_date)
    client = (
        await ctx.session.execute(
            select(Client.status).where(Client.id == body.client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if client is None:
        raise field_error("client_id", "Client not found")
    if client == "archived":
        raise field_error("client_id", "Archived clients cannot get new projects")
    project = Project(org_id=ctx.org_id, **body.model_dump())
    ctx.session.add(project)
    try:
        await ctx.session.flush()
    except IntegrityError as exc:
        if violated(exc, "projects_org_id_code_key"):
            raise field_errors({"code": "This project code is already used"}) from exc
        raise
    out = await get_project(ctx, project.id, include_costs)
    await ctx.session.commit()  # last: commit ends the transaction and with it the tenant setting
    return out


async def update_project(
    ctx: TenantContext, project_id: uuid.UUID, body: ProjectPatch, include_costs: bool
) -> ProjectOut:
    project = (
        await ctx.session.execute(
            select(Project).where(Project.id == project_id, Project.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found()
    patch = body.model_dump(exclude_unset=True)
    for required in ("name", "billing_type", "status", "budget_paise"):
        if required in patch and patch[required] is None:
            raise field_error(required, "This field cannot be empty")
    _check_dates(
        patch.get("start_date", project.start_date), patch.get("end_date", project.end_date)
    )
    for key, value in patch.items():
        setattr(project, key, value)
    await ctx.session.flush()
    out = await get_project(ctx, project_id, include_costs)
    await ctx.session.commit()
    return out


async def delete_project(ctx: TenantContext, project_id: uuid.UUID) -> None:
    project = (
        await ctx.session.execute(
            select(Project).where(Project.id == project_id, Project.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found()
    try:
        await ctx.session.delete(project)
        await ctx.session.flush()
    except IntegrityError as exc:
        raise AppError(
            409, "has_dependents", "This project has costs. Mark it cancelled instead."
        ) from exc
    await ctx.session.commit()


# --- costs -----------------------------------------------------------------------------


async def _require_project(ctx: TenantContext, project_id: uuid.UUID) -> None:
    found = (
        await ctx.session.execute(
            select(Project.id).where(Project.id == project_id, Project.org_id == ctx.org_id)
        )
    ).first()
    if found is None:
        raise not_found()


async def list_costs(
    ctx: TenantContext, project_id: uuid.UUID, page: int, limit: int
) -> Page[CostOut]:
    await _require_project(ctx, project_id)
    cond = [ProjectCost.project_id == project_id, ProjectCost.org_id == ctx.org_id]
    total = (
        await ctx.session.execute(select(func.count()).select_from(ProjectCost).where(*cond))
    ).scalar_one()
    rows = (
        (
            await ctx.session.execute(
                paginate(
                    select(ProjectCost)
                    .where(*cond)
                    .order_by(ProjectCost.incurred_on.desc(), ProjectCost.id.desc()),
                    page,
                    limit,
                )
            )
        )
        .scalars()
        .all()
    )
    return Page(
        items=[CostOut.model_validate(c, from_attributes=True) for c in rows],
        total=total,
        page=page,
        limit=limit,
    )


def _cost_values(cost: ProjectCost) -> dict[str, Any]:
    return {f: getattr(cost, f) for f in _COST_FIELDS}


async def create_cost(ctx: TenantContext, project_id: uuid.UUID, body: CostCreate) -> CostOut:
    await _require_project(ctx, project_id)
    cost = ProjectCost(
        org_id=ctx.org_id, project_id=project_id, created_by=ctx.user_id, **body.model_dump()
    )
    ctx.session.add(cost)
    await ctx.session.flush()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="project_cost",
        entity_id=cost.id,
        action="create",
        changes=audit.snapshot(_cost_values(cost), _COST_FIELDS, "new"),
    )
    out = CostOut.model_validate(cost, from_attributes=True)
    await ctx.session.commit()
    return out


async def _get_cost(ctx: TenantContext, project_id: uuid.UUID, cost_id: uuid.UUID) -> ProjectCost:
    row = (
        await ctx.session.execute(
            select(ProjectCost)
            .where(
                ProjectCost.id == cost_id,
                ProjectCost.project_id == project_id,
                ProjectCost.org_id == ctx.org_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found()
    return row


async def update_cost(
    ctx: TenantContext, project_id: uuid.UUID, cost_id: uuid.UUID, body: CostPatch
) -> CostOut:
    cost = await _get_cost(ctx, project_id, cost_id)
    patch = body.model_dump(exclude_unset=True)
    for required in ("vendor_name", "category", "amount_paise", "incurred_on"):
        if required in patch and patch[required] is None:
            raise field_error(required, "This field cannot be empty")
    before = _cost_values(cost)
    for key, value in patch.items():
        setattr(cost, key, value)
    await ctx.session.flush()
    changes = audit.diff(before, _cost_values(cost), _COST_FIELDS)
    if changes:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="project_cost",
            entity_id=cost.id,
            action="update",
            changes=changes,
        )
    out = CostOut.model_validate(cost, from_attributes=True)
    await ctx.session.commit()
    return out


async def delete_cost(ctx: TenantContext, project_id: uuid.UUID, cost_id: uuid.UUID) -> None:
    cost = await _get_cost(ctx, project_id, cost_id)
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="project_cost",
        entity_id=cost.id,
        action="delete",
        changes=audit.snapshot(_cost_values(cost), _COST_FIELDS, "old"),
    )
    await ctx.session.delete(cost)
    await ctx.session.commit()
