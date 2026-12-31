from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth import get_current_user
from ..database import get_db
from ..limiter import limiter
from ..models import InvitationToken, ProjectCreate, MemberCreate, ProjectResponse
from ..services import project_service


def ready_db(db=Depends(get_db)):
    if db is None:
        raise HTTPException(503, "Cơ sở dữ liệu chưa sẵn sàng")
    return db


router = APIRouter(prefix="/api/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectResponse])
async def projects(user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.list_projects(db, user["id"])


@router.post("", response_model=ProjectResponse, status_code=201)
async def create(payload: ProjectCreate, user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.create_project(db, user["id"], payload)


@router.post("/{project_id}/members", response_model=ProjectResponse)
@limiter.limit("10/minute")
async def invite(request: Request, project_id: str, payload: MemberCreate, user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.invite_member(db, user["id"], project_id, payload)


@router.post("/{project_id}/invitations/cancel", response_model=ProjectResponse)
async def cancel(project_id: str, payload: MemberCreate, user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.cancel_invitation(db, user["id"], project_id, payload)


@router.post("/invitations/preview")
async def preview(payload: InvitationToken, user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.respond_to_invitation(db, user, payload.token, accept=False)


@router.post("/invitations/accept", response_model=ProjectResponse)
async def accept(payload: InvitationToken, user=Depends(get_current_user), db=Depends(ready_db)):
    return await project_service.respond_to_invitation(db, user, payload.token, accept=True)
