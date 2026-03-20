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
