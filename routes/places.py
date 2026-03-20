import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_deps import verify_token
from db import get_db
from models import ProjectPlace, TravelProject, User

router = APIRouter(
    prefix="/projects",
    tags=["places"],
    dependencies=[Depends(verify_token)],
)


class PlaceInProjectRequest(BaseModel):
    external_id: str = Field(..., min_length=1, max_length=255)
    notes: str | None = Field(default=None, max_length=10_000)


class ProjectCreateWithPlacesRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10_000)
    start_date: date | None = None
    places: list[PlaceInProjectRequest] = Field(default_factory=list)


class PlaceAddRequest(BaseModel):
    external_id: str = Field(..., min_length=1, max_length=255)
    notes: str | None = Field(default=None, max_length=10_000)


class PlaceUpdateRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=10_000)
    visited: bool | None = None


ARTIC_API_BASE_URL = "https://api.artic.edu/api/v1"


def _serialize_project(project: TravelProject) -> dict[str, Any]:
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "start_date": project.start_date,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }


def _serialize_place(place: ProjectPlace) -> dict[str, Any]:
    return {
        "id": place.id,
        "project_id": place.project_id,
        "external_id": place.external_id,
        "name": place.name,
        "address": place.address,
        "notes": place.notes,
        "visited": place.visited,
        "visited_at": place.visited_at,
        "created_at": place.created_at,
        "updated_at": place.updated_at,
    }


def _require_any_user(db: Session) -> User:
    user = db.query(User).order_by(User.id.asc()).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No users in database. Create one via POST /auth/register.",
        )
    return user


def _fetch_place_from_artic(external_id: str) -> tuple[str | None, str | None]:
    """
    Validate that an artwork exists in Art Institute API and extract cached
    metadata.
    """
    safe_id = urllib.parse.quote(external_id, safe="")
    url = f"{ARTIC_API_BASE_URL}/artworks/{safe_id}"

    req = urllib.request.Request(
        url,
        headers={
            # Server headers for external API to use
            "User-Agent": "travel-planner/1.0",
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Place not found in Art Institute API",
            ) from None
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Art Institute API request failed",
        ) from None
    except urllib.error.URLError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Art Institute API request failed",
        ) from None

    data = payload.get("data")
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Place not found in Art Institute API",
        )

    title = data.get("title")
    location = data.get("location") or {}
    if not isinstance(location, dict):
        location = {}

    # The API might not contain an "address" field for artworks. We store
    # best-effort metadata.
    place_of_origin = data.get("place_of_origin")
    address = (
        place_of_origin
        or location.get("name")
        or location.get("label")
        or location.get("country")
    )
    if address is not None and not isinstance(address, str):
        address = str(address)

    if title is not None and not isinstance(title, str):
        title = str(title)

    return title, address


def _ensure_capacity(db: Session, project_id: int) -> None:
    place_count = (
        db.query(ProjectPlace).filter(ProjectPlace.project_id == project_id).count()
    )
    if place_count >= 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 10 places per project",
        )


def _ensure_not_duplicate_external_id(
    db: Session,
    project_id: int,
    external_id: str,
) -> None:
    existing = (
        db.query(ProjectPlace)
        .filter(
            ProjectPlace.project_id == project_id,
            ProjectPlace.external_id == external_id,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This external place already exists in the project",
        )


@router.post(
    "/with-places",
    status_code=status.HTTP_201_CREATED,
)
async def create_project_with_places(
    data: ProjectCreateWithPlacesRequest,
    db: Session = Depends(get_db),
):
    if len(data.places) > 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 10 places per project",
        )

    # Prevent duplicates in the request.
    ext_ids = [p.external_id for p in data.places]
    if len(ext_ids) != len(set(ext_ids)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate external places in request",
        )

    user = _require_any_user(db)

    project = TravelProject(
        user_id=user.id,
        name=data.name,
        description=data.description,
        start_date=data.start_date,
    )
    db.add(project)

    try:
        db.flush()  # get project.id without committing

        created_places: list[ProjectPlace] = []
        for p in data.places:
            title, address = _fetch_place_from_artic(p.external_id)
            place = ProjectPlace(
                project_id=project.id,
                external_id=p.external_id,
                name=title,
                address=address,
                notes=p.notes,
                visited=False,
                visited_at=None,
            )
            db.add(place)
            created_places.append(place)

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This external place already exists in the project",
        ) from None

    for place in created_places:
        db.refresh(place)
    db.refresh(project)

    return {
        "project": _serialize_project(project),
        "places": [_serialize_place(pl) for pl in created_places],
    }


@router.post(
    "/{project_id}/places",
    status_code=status.HTTP_201_CREATED,
)
async def add_place_to_project(
    project_id: int,
    data: PlaceAddRequest,
    db: Session = Depends(get_db),
):
    project = db.query(TravelProject).filter(TravelProject.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    _ensure_capacity(db, project_id)
    _ensure_not_duplicate_external_id(db, project_id, data.external_id)

    title, address = _fetch_place_from_artic(data.external_id)

    place = ProjectPlace(
        project_id=project_id,
        external_id=data.external_id,
        name=title,
        address=address,
        notes=data.notes,
        visited=False,
        visited_at=None,
    )
    db.add(place)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This external place already exists in the project",
        ) from None

    db.refresh(place)
    return _serialize_place(place)


@router.get("/{project_id}/places", response_model=list[dict[str, Any]])
async def list_places_for_project(
    project_id: int,
    db: Session = Depends(get_db),
):
    project = db.query(TravelProject).filter(TravelProject.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    places = (
        db.query(ProjectPlace)
        .filter(ProjectPlace.project_id == project_id)
        .order_by(ProjectPlace.created_at.asc())
        .all()
    )
    return [_serialize_place(p) for p in places]


@router.get(
    "/{project_id}/places/{place_id}",
)
async def get_place_in_project(
    project_id: int,
    place_id: int,
    db: Session = Depends(get_db),
):
    place = (
        db.query(ProjectPlace)
        .filter(
            ProjectPlace.project_id == project_id,
            ProjectPlace.id == place_id,
        )
        .first()
    )
    if place is None:
        raise HTTPException(status_code=404, detail="Place not found")
    return _serialize_place(place)


@router.patch(
    "/{project_id}/places/{place_id}",
)
async def update_place_in_project(
    project_id: int,
    place_id: int,
    data: PlaceUpdateRequest,
    db: Session = Depends(get_db),
):
    place = (
        db.query(ProjectPlace)
        .filter(
            ProjectPlace.project_id == project_id,
            ProjectPlace.id == place_id,
        )
        .first()
    )
    if place is None:
        raise HTTPException(status_code=404, detail="Place not found")

    # model_fields_set lets us distinguish "field omitted" vs "field set to null".
    fields_set = data.model_fields_set
    if "notes" in fields_set:
        place.notes = data.notes

    if "visited" in fields_set:
        place.visited = data.visited if data.visited is not None else False
        if place.visited:
            place.visited_at = datetime.now(timezone.utc)
        else:
            place.visited_at = None

    db.commit()
    db.refresh(place)
    return _serialize_place(place)
