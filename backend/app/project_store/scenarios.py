"""Owner-authorized, isolated ScopeTwin scenarios."""
import uuid
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import select, update
from app.config import get_settings
from app.project_store.database import create_schema, session_factory
from app.project_store.models import Project, ProjectVersion, Scenario
from app.project_store.routes import OwnerHeader, Snapshot, _owned, _response
from app.schemas.api import Graph, StrictModel
from app.schemas.scenario import AppliedScenario, Assumption, ScenarioInput
from app.schemas.readiness import validate_criteria
from app.services.scenario import apply_graph, graph_diff, scenario_report, validate_scenario

router = APIRouter(prefix='/api/projects/{project_id}/scenarios', tags=['ScopeTwin'])


class ApplyScenario(StrictModel):
    expected_version: int = Field(ge=1)


def _owner(request: Request, owner: str | None):
    return owner or request.cookies.get('scopepilot_owner')


def _mutation(request: Request, owner: str | None):
    if not owner and request.headers.get('origin') not in get_settings().get_cors_origins():
        raise HTTPException(status_code=403, detail='Origin not permitted.')


def _entry(session, project_id: str, scenario_id: str) -> Scenario:
    scenario = session.get(Scenario, scenario_id)
    if scenario is None or scenario.project_id != project_id:
        raise HTTPException(status_code=404, detail='Scenario not found.')
    return scenario


def _serialize(session, scenario: Scenario) -> dict:
    base = session.get(ProjectVersion, scenario.base_version_id)
    graph = Graph.model_validate(scenario.graph)
    assumptions = [Assumption.model_validate(a) for a in scenario.assumptions]
    analysis = Snapshot.model_validate(base.snapshot).analysis
    return {'id': scenario.id, 'name': scenario.name, 'base_version': base.number, 'created_at': scenario.created_at, 'assumptions': scenario.assumptions, 'graph': scenario.graph, 'report': scenario_report(analysis, graph, assumptions)}


@router.post('', status_code=201)
def create_scenario(project_id: str, payload: ScenarioInput, request: Request, response: Response, owner: OwnerHeader = None):
    _mutation(request, owner); create_schema()
    with session_factory().begin() as session:
        _owned(session, project_id, _owner(request, owner))
        base = session.scalar(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number == payload.base_version))
        if base is None:
            raise HTTPException(status_code=404, detail='Project version not found.')
        validate_scenario(Snapshot.model_validate(base.snapshot).analysis, payload.graph, payload.assumptions)
        scenario = Scenario(id=str(uuid.uuid4()), project_id=project_id, base_version_id=base.id, name=payload.name, assumptions=[a.model_dump(mode='json') for a in payload.assumptions], graph=payload.graph.model_dump(mode='json'))
        session.add(scenario); session.flush()
        result = _serialize(session, scenario)
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.get('')
def list_scenarios(project_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, _owner(request, owner))
        scenarios = session.scalars(select(Scenario).where(Scenario.project_id == project_id).order_by(Scenario.created_at.desc())).all()
        result = [_serialize(session, item) for item in scenarios]
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.get('/{scenario_id}/compare/{other_id}')
def compare_scenarios(project_id: str, scenario_id: str, other_id: str, request: Request, response: Response, owner: OwnerHeader = None):
    create_schema()
    with session_factory()() as session:
        _owned(session, project_id, _owner(request, owner))
        first, second = _entry(session, project_id, scenario_id), _entry(session, project_id, other_id)
        if first.base_version_id != second.base_version_id:
            raise HTTPException(status_code=409, detail='Compare scenarios created from the same project version.')
        left, right = _serialize(session, first), _serialize(session, second)
        result = {'left': left, 'right': right, 'changes': graph_diff(Graph.model_validate(first.graph), Graph.model_validate(second.graph))}
    response.headers['Cache-Control'] = 'no-store'
    return result


@router.post('/{scenario_id}/apply', status_code=201)
def apply_scenario(project_id: str, scenario_id: str, payload: ApplyScenario, request: Request, response: Response, owner: OwnerHeader = None):
    _mutation(request, owner); create_schema()
    with session_factory().begin() as session:
        _owned(session, project_id, _owner(request, owner))
        scenario = _entry(session, project_id, scenario_id)
        base = session.get(ProjectVersion, scenario.base_version_id)
        if base.number != payload.expected_version:
            raise HTTPException(status_code=409, detail='Scenario is based on a different version; create a new scenario from the current project.')
        changed = session.execute(update(Project).where(Project.id == project_id, Project.current_version == payload.expected_version).values(current_version=payload.expected_version + 1))
        if changed.rowcount != 1:
            raise HTTPException(status_code=409, detail='Project has changed; reload before applying this scenario.')
        snapshot = Snapshot.model_validate(base.snapshot)
        graph = Graph.model_validate(scenario.graph)
        assumptions = [Assumption.model_validate(a) for a in scenario.assumptions]
        validate_scenario(snapshot.analysis, graph, assumptions)
        snapshot.analysis = apply_graph(snapshot.analysis, graph)
        snapshot.applied_scenario = AppliedScenario(name=scenario.name, base_version=base.number, assumptions=assumptions)
        # Revalidate after assignment so strict snapshot guarantees remain intact.
        snapshot = Snapshot.model_validate(snapshot.model_dump(mode='json'))
        validate_criteria(snapshot.acceptance_criteria, snapshot.analysis)
        version = ProjectVersion(id=str(uuid.uuid4()), project_id=project_id, number=payload.expected_version + 1, snapshot=snapshot.model_dump(mode='json'))
        session.add(version); session.flush()
        result = _response(version)
    response.headers['Cache-Control'] = 'no-store'
    return result
