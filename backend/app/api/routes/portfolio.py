from dataclasses import asdict
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.broker.base import BrokerAdapter
from app.broker.factory import get_broker
from app.db import TargetAllocation, get_session
from app.engines.portfolio import Target, analyze

DbSession = Annotated[Session, Depends(get_session)]

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


class TargetIn(BaseModel):
    kind: Literal["sector", "symbol"]
    name: str = Field(min_length=1, max_length=64)
    target_pct: float = Field(ge=0, le=100)


def _load_targets(session: Session) -> list[Target]:
    rows = session.scalars(select(TargetAllocation).order_by(TargetAllocation.kind, TargetAllocation.name))
    return [Target(kind=r.kind, name=r.name, target_pct=r.target_pct) for r in rows]


@router.get("")
def get_portfolio(
    broker: Annotated[BrokerAdapter, Depends(get_broker)],
    session: DbSession,
):
    report = analyze(broker.get_account(), today=date.today(), targets=_load_targets(session))
    data = asdict(report)
    data["drift"] = [{**asdict(d), "drift_pct": d.drift_pct} for d in report.drift]
    data["broker"] = broker.name
    return data


@router.get("/targets", response_model=list[TargetIn])
def get_targets(session: DbSession):
    return [TargetIn(**asdict(t)) for t in _load_targets(session)]


@router.put("/targets", response_model=list[TargetIn])
def replace_targets(targets: list[TargetIn], session: DbSession):
    session.execute(delete(TargetAllocation))
    session.add_all(TargetAllocation(**t.model_dump()) for t in targets)
    session.commit()
    return [TargetIn(**asdict(t)) for t in _load_targets(session)]
