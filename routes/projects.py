from datetime import datetime, timezone, date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth_deps import verify_token
from db import get_db
from models import ProjectPlace, TravelProject, User

router = APIRouter(
    prefix="/projects",
    tags=["travel-projects"],
    dependencies=[Depends(verify_token)],
)


class TravelProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10_000)
    start_date: date | None = None


class TravelProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10_000)
    start_date: date | None = None


def _serialize_project(project: TravelProject) -> dict[str, Any]:
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "start_date": project.start_date,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


def _require_any_user(db: Session) -> User:
    user = db.query(User).order_by(User.id.asc()).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No users in database. Create one via POST /auth/register.",
        )
    return user


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    data: TravelProjectCreateRequest,
    db: Session = Depends(get_db),
):
    user = _require_any_user(db)
    project = TravelProject(
        user_id=user.id,
        name=data.name,
        description=data.description,
        start_date=data.start_date,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _serialize_project(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(TravelProject).filter(TravelProject.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    # Prevent deletion if any place is already visited.
    any_visited = (
        db.query(ProjectPlace)
        .filter(
            ProjectPlace.project_id == project_id,
            ProjectPlace.visited == True,  # noqa: E712
        )
        .first()
        is not None
    )
    if any_visited:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete project: at least one place is visited",
        )

    db.delete(project)
    db.commit()
    return None


@router.patch("/{project_id}")
async def update_project(
    project_id: int,
    data: TravelProjectUpdateRequest,
    db: Session = Depends(get_db),
):
    project = db.query(TravelProject).filter(TravelProject.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    # model_fields_set lets us distinguish "field omitted" vs "field set to null".
    fields_set = data.model_fields_set
    if "name" in fields_set:
        project.name = data.name  # type: ignore[assignment]
    if "description" in fields_set:
        project.description = data.description
    if "start_date" in fields_set:
        project.start_date = data.start_date

    project.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(project)
    return _serialize_project(project)


@router.get("", response_model=list[dict[str, Any]])
async def list_projects(db: Session = Depends(get_db)):
    projects = db.query(TravelProject).order_by(TravelProject.created_at.desc()).all()
    return [_serialize_project(p) for p in projects]


@router.get("/{project_id}")
async def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.query(TravelProject).filter(TravelProject.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return _serialize_project(project)
