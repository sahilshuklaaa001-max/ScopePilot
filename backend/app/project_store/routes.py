"""Owner-authorized, optimistic project snapshot API."""
import uuid
from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pydantic import Field
from sqlalchemy import select, update
from app.project_store.database import create_schema, session_factory
from app.project_store.models import Project, ProjectVersion
from app.project_store.security import capability_digest, new_capability, verify_capability
from app.schemas.api import AnalysisResponse, StrictModel
from app.schemas.readiness import AcceptanceCriterion, validate_criteria
from app.schemas.scenario import AppliedScenario
from app.schemas.validation import validate_analysis_semantics
from app.config import get_settings

router = APIRouter(prefix='/api/projects', tags=['projects'])
OwnerHeader = Annotated[str | None, Header(alias='X-Project-Owner')]


class Snapshot(StrictModel):
    analysis: AnalysisResponse
    editable_brief: str = Field(max_length=200000)
    is_demo: bool = False
    question_labels: dict[str, str] = Field(default_factory=dict)
    request_draft: str | None = Field(default=None, max_length=200000)
    acceptance_criteria: list[AcceptanceCriterion] = Field(default_factory=list, max_length=1000)
    applied_scenario: AppliedScenario | None = None


class SaveVersion(StrictModel):
    expected_version: int = Field(ge=1)
    snapshot: Snapshot


class ReopenDecision(StrictModel):
    expected_version: int = Field(ge=1)
    source_version: int = Field(ge=1)
    question_id: str = Field(min_length=1, max_length=128)


class VersionResponse(StrictModel):
    id: str
    project_id: str
    number: int
    created_at: datetime
    snapshot: Snapshot


def _owned(session, project_id: str, token: str | None) -> Project:
    project = session.get(Project, project_id)
    if project is None or not token or not verify_capability(token, project.owner_digest):
        raise HTTPException(status_code=404, detail='Project not found.')
    return project


def _response(version: ProjectVersion) -> VersionResponse:
    return VersionResponse(id=version.id, project_id=version.project_id, number=version.number, created_at=version.created_at, snapshot=Snapshot.model_validate(version.snapshot))


@router.post('', status_code=201)
def create_project(snapshot: Snapshot, response: Response):
    validate_analysis_semantics(snapshot.analysis)
    validate_criteria(snapshot.acceptance_criteria, snapshot.analysis)
    create_schema()
    token = new_capability()
    project_id = str(uuid.uuid4())
    version = ProjectVersion(id=str(uuid.uuid4()), project_id=project_id, number=1, snapshot=snapshot.model_dump(mode='json'))
    with session_factory().begin() as session:
        session.add(Project(id=project_id, owner_digest=capability_digest(token), original_request=snapshot.analysis.original_request, is_demo=snapshot.is_demo, current_version=1))
        session.flush()
        session.add(version)
        session.flush()
        result = _response(version)
    secure = get_settings().cookie_secure
    response.set_cookie('scopepilot_owner', token, httponly=True, secure=secure, samesite=get_settings().cookie_samesite, path=f'/api/projects/{project_id}', max_age=31536000)
    response.headers['Cache-Control'] = 'no-store'
    return {'version': result}


@router.get('/{project_id}', response_model=VersionResponse)
def get_project(project_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        project = _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        version = session.scalar(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number == project.current_version))
        if version is None:
            raise HTTPException(status_code=500, detail='Project version unavailable.')
        response.headers['Cache-Control'] = 'no-store'
        return _response(version)


@router.get('/{project_id}/versions', response_model=list[VersionResponse])
def list_project_versions(project_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        versions = session.scalars(select(ProjectVersion).where(ProjectVersion.project_id == project_id).order_by(ProjectVersion.number)).all()
        response.headers['Cache-Control'] = 'no-store'
        return [_response(version) for version in versions]


@router.get('/{project_id}/compare')
def compare_versions(project_id: str, request: Request, response: Response, from_version: int = Query(ge=1), to_version: int = Query(ge=1), owner: OwnerHeader = None):
    from app.project_store.version_ops import compare_snapshots
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        versions = session.scalars(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number.in_([from_version, to_version]))).all()
        by_number = {v.number: v for v in versions}
        if from_version not in by_number or to_version not in by_number:
            raise HTTPException(status_code=404, detail='Project version not found.')
        result = compare_snapshots(Snapshot.model_validate(by_number[from_version].snapshot), Snapshot.model_validate(by_number[to_version].snapshot))
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.post('/{project_id}/reopen-decision', response_model=VersionResponse, status_code=201)
def reopen_decision(project_id: str, payload: ReopenDecision, request: Request, response: Response, owner: OwnerHeader = None):
    from app.project_store.version_ops import VersionConflict, reopen_question
    if not owner and request.headers.get('origin') not in get_settings().get_cors_origins():
        raise HTTPException(status_code=403, detail='Origin not permitted.')
    create_schema()
    with session_factory().begin() as session:
        project = _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        if project.current_version != payload.expected_version:
            raise HTTPException(status_code=409, detail='Project has changed; reload before reopening a decision.')
        versions = session.scalars(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number.in_([payload.source_version, payload.expected_version]))).all()
        by_number = {v.number: v for v in versions}
        if payload.source_version not in by_number or payload.expected_version not in by_number:
            raise HTTPException(status_code=404, detail='Project version not found.')
        try:
            snapshot = reopen_question(Snapshot.model_validate(by_number[payload.expected_version].snapshot), Snapshot.model_validate(by_number[payload.source_version].snapshot), payload.question_id)
        except VersionConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        changed = session.execute(update(Project).where(Project.id == project_id, Project.current_version == payload.expected_version).values(current_version=payload.expected_version + 1))
        if changed.rowcount != 1:
            raise HTTPException(status_code=409, detail='Project has changed; reload before reopening a decision.')
        version = ProjectVersion(id=str(uuid.uuid4()), project_id=project_id, number=payload.expected_version + 1, snapshot=snapshot.model_dump(mode='json'))
        session.add(version); session.flush()
        response.headers['Cache-Control'] = 'no-store'
        return _response(version)


@router.post('/{project_id}/versions', response_model=VersionResponse, status_code=201)
def save_project_version(project_id: str, payload: SaveVersion, request: Request, response: Response, owner: OwnerHeader = None):
    validate_analysis_semantics(payload.snapshot.analysis)
    validate_criteria(payload.snapshot.acceptance_criteria, payload.snapshot.analysis)
    if not owner and request.headers.get('origin') not in get_settings().get_cors_origins():
        raise HTTPException(status_code=403, detail='Origin not permitted.')
    create_schema()
    with session_factory().begin() as session:
        project = _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        if payload.snapshot.analysis.original_request != project.original_request:
            raise HTTPException(status_code=422, detail='Original request cannot be changed.')
        if payload.snapshot.is_demo != project.is_demo:
            raise HTTPException(status_code=422, detail='Project demo status cannot be changed.')
        changed = session.execute(update(Project).where(Project.id == project_id, Project.current_version == payload.expected_version).values(current_version=payload.expected_version + 1))
        if changed.rowcount != 1:
            raise HTTPException(status_code=409, detail='Project has changed; reload before saving.')
        version = ProjectVersion(id=str(uuid.uuid4()), project_id=project_id, number=payload.expected_version + 1, snapshot=payload.snapshot.model_dump(mode='json'))
        session.add(version)
        session.flush()
        response.headers['Cache-Control'] = 'no-store'
        return _response(version)
