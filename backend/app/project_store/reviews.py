"""Version-bound reviewer capabilities and explicit scope baselines."""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import select, update

from app.config import get_settings
from app.project_store.database import create_schema, session_factory
from app.project_store.models import ApprovedBaseline, Project, ProjectVersion, ReviewAction, ReviewLink
from app.project_store.routes import OwnerHeader, _owned, _response
from app.project_store.security import capability_digest, new_capability, verify_capability
from app.schemas.api import StrictModel

router = APIRouter(tags=['ScopeLock'])
ReviewHeader = Annotated[str | None, Header(alias='X-Review-Token')]


class CreateReview(StrictModel):
    version_number: int = Field(ge=1)
    expires_in_hours: int = Field(default=72, ge=1, le=168)


class SubmitAction(StrictModel):
    requirement_id: str = Field(min_length=1, max_length=128)
    action: Literal['approve', 'request_revision']
    comment: str = Field(default='', max_length=4000)


def _owner_mutation(request: Request, owner: str | None):
    if not owner and request.headers.get('origin') not in get_settings().get_cors_origins():
        raise HTTPException(status_code=403, detail='Origin not permitted.')


def _review(session, link_id: str, token: str | None) -> ReviewLink:
    link = session.get(ReviewLink, link_id)
    now = datetime.now(timezone.utc)
    if link is None or not token or not verify_capability(token, link.token_digest):
        raise HTTPException(status_code=404, detail='Review not found or unavailable.')
    expires = link.expires_at.replace(tzinfo=timezone.utc) if link.expires_at.tzinfo is None else link.expires_at
    if link.revoked_at is not None or expires <= now:
        raise HTTPException(status_code=404, detail='Review not found or unavailable.')
    return link


def _action(action: ReviewAction) -> dict:
    return {'id': action.id, 'requirement_id': action.requirement_id, 'action': action.action, 'comment': action.comment, 'created_at': action.created_at}


def _lock_current(session, project_id: str, number: int):
    # A conditional write serializes review/baseline decisions with project updates.
    changed = session.execute(update(Project).where(Project.id == project_id, Project.current_version == number).values(current_version=number))
    if changed.rowcount != 1:
        raise HTTPException(status_code=409, detail='This review is for an older project version.')


@router.post('/api/projects/{project_id}/review-links', status_code=201)
def create_review(project_id: str, payload: CreateReview, request: Request, response: Response, owner: OwnerHeader = None):
    _owner_mutation(request, owner)
    create_schema()
    token, link_id = new_capability(), str(uuid.uuid4())
    with session_factory().begin() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        version = session.scalar(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number == payload.version_number))
        if not version:
            raise HTTPException(status_code=404, detail='Project version not found.')
        link = ReviewLink(id=link_id, project_id=project_id, version_id=version.id, token_digest=capability_digest(token), expires_at=datetime.now(timezone.utc) + timedelta(hours=payload.expires_in_hours))
        session.add(link)
        session.flush()
        result = {'id': link.id, 'version_number': version.number, 'expires_at': link.expires_at, 'token': token}
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.get('/api/projects/{project_id}/review-links')
def list_reviews(project_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        links = session.scalars(select(ReviewLink).where(ReviewLink.project_id == project_id).order_by(ReviewLink.created_at.desc())).all()
        result = [{'id': l.id, 'version_id': l.version_id, 'created_at': l.created_at, 'expires_at': l.expires_at, 'revoked_at': l.revoked_at, 'actions': [_action(a) for a in session.scalars(select(ReviewAction).where(ReviewAction.link_id == l.id)).all()]} for l in links]
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.get('/api/projects/{project_id}/baselines')
def list_baselines(project_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        rows = session.execute(select(ApprovedBaseline, ProjectVersion.number).join(ProjectVersion, ApprovedBaseline.version_id == ProjectVersion.id).where(ApprovedBaseline.project_id == project_id).order_by(ApprovedBaseline.created_at.desc())).all()
        result = [{'id': baseline.id, 'version_id': baseline.version_id, 'version_number': number, 'review_link_id': baseline.review_link_id, 'created_at': baseline.created_at} for baseline, number in rows]
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.post('/api/projects/{project_id}/review-links/{link_id}/revoke')
def revoke_review(project_id: str, link_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    _owner_mutation(request, owner)
    create_schema()
    with session_factory().begin() as session:
        project = _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        _lock_current(session, project_id, project.current_version)
        link = session.get(ReviewLink, link_id)
        if link is None or link.project_id != project_id:
            raise HTTPException(status_code=404, detail='Review not found.')
        if link.revoked_at is None:
            link.revoked_at = datetime.now(timezone.utc)
    response.headers['Cache-Control'] = 'no-store'
    return {'revoked': True}


@router.get('/api/reviews/{link_id}')
def get_review(link_id: str, response: Response, token: ReviewHeader = None):
    create_schema()
    with session_factory()() as session:
        link = _review(session, link_id, token)
        version = session.get(ProjectVersion, link.version_id)
        project = session.get(Project, link.project_id)
        actions = session.scalars(select(ReviewAction).where(ReviewAction.link_id == link.id)).all()
        result = {'version': _response(version), 'is_current': project.current_version == version.number, 'expires_at': link.expires_at, 'actions': [_action(a) for a in actions]}
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.post('/api/reviews/{link_id}/actions')
def submit_review_action(link_id: str, payload: SubmitAction, response: Response, token: ReviewHeader = None):
    create_schema()
    with session_factory().begin() as session:
        link = _review(session, link_id, token)
        version = session.get(ProjectVersion, link.version_id)
        _lock_current(session, link.project_id, version.number)
        session.refresh(link)
        _review(session, link_id, token)
        requirement = next((r for r in version.snapshot['analysis']['requirements'] if r['id'] == payload.requirement_id), None)
        if not requirement:
            raise HTTPException(status_code=422, detail='Requirement is not in the shared version.')
        if payload.action == 'approve' and requirement['status'] != 'confirmed':
            raise HTTPException(status_code=422, detail='Only confirmed requirements can be approved; request a revision instead.')
        if payload.action == 'request_revision' and not payload.comment.strip():
            raise HTTPException(status_code=422, detail='Explain the requested revision.')
        existing = session.scalar(select(ReviewAction).where(ReviewAction.link_id == link.id, ReviewAction.requirement_id == payload.requirement_id))
        if existing:
            if existing.action != payload.action or existing.comment != payload.comment:
                raise HTTPException(status_code=409, detail='A review action already exists for this requirement.')
            result = _action(existing)
        else:
            action = ReviewAction(id=str(uuid.uuid4()), link_id=link.id, requirement_id=payload.requirement_id, action=payload.action, comment=payload.comment)
            session.add(action); session.flush(); result = _action(action)
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.post('/api/projects/{project_id}/review-links/{link_id}/baseline')
def approve_baseline(project_id: str, link_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    _owner_mutation(request, owner)
    create_schema()
    with session_factory().begin() as session:
        _owned(session, project_id, owner or request.cookies.get('scopepilot_owner'))
        link = session.get(ReviewLink, link_id)
        if link is None or link.project_id != project_id:
            raise HTTPException(status_code=404, detail='Review not found.')
        version = session.get(ProjectVersion, link.version_id)
        _lock_current(session, project_id, version.number)
        session.refresh(link)
        expires = link.expires_at.replace(tzinfo=timezone.utc) if link.expires_at.tzinfo is None else link.expires_at
        if link.revoked_at is not None or expires <= datetime.now(timezone.utc):
            raise HTTPException(status_code=409, detail='Review link is revoked or expired; request a new review.')
        analysis = version.snapshot['analysis']
        requirements = analysis['requirements']
        if not requirements or any(r['status'] != 'confirmed' for r in requirements) or analysis['clarification_questions']:
            raise HTTPException(status_code=409, detail='Resolve outstanding requirements and questions before approving a baseline.')
        actions = session.scalars(select(ReviewAction).where(ReviewAction.link_id == link.id)).all()
        if any(a.action != 'approve' for a in actions) or {a.requirement_id for a in actions} != {r['id'] for r in requirements}:
            raise HTTPException(status_code=409, detail='Every confirmed requirement needs approval and no revision requests may remain.')
        baseline = session.scalar(select(ApprovedBaseline).where(ApprovedBaseline.project_id == project_id, ApprovedBaseline.version_id == version.id))
        if baseline is None:
            baseline = ApprovedBaseline(id=str(uuid.uuid4()), project_id=project_id, version_id=version.id, review_link_id=link.id)
            session.add(baseline); session.flush()
        result = {'id': baseline.id, 'version_id': baseline.version_id, 'review_link_id': baseline.review_link_id, 'created_at': baseline.created_at}
    response.headers['Cache-Control'] = 'no-store'
    return result
