"""M7-owned analysis snapshots and indexed niche/card/month relationships."""

from sqlalchemy import JSON, Float, ForeignKey, Integer, MetaData, String
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from shared.niches import NicheAnalysis


class Base(DeclarativeBase):
    metadata = MetaData(schema="niche_analysis")


class AnalysisRow(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    payload: Mapped[dict[str, object]] = mapped_column(JSON)


class NicheRow(Base):
    __tablename__ = "niches"
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("niche_analysis.analyses.id"), primary_key=True
    )
    niche_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    size: Mapped[int] = mapped_column(Integer)
    trend_slope: Mapped[float] = mapped_column(Float)


class Membership(Base):
    __tablename__ = "memberships"
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("niche_analysis.analyses.id"), primary_key=True
    )
    niche_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    card_id: Mapped[str] = mapped_column(String(80), primary_key=True, index=True)


class MonthRow(Base):
    __tablename__ = "monthly_stats"
    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("niche_analysis.analyses.id"), primary_key=True
    )
    niche_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    month: Mapped[str] = mapped_column(String(7), primary_key=True)
    publications: Mapped[int] = mapped_column(Integer)
    sources: Mapped[dict[str, int]] = mapped_column(JSON)


def save(session: Session, result: NicheAnalysis) -> NicheAnalysis:
    existing = session.get(AnalysisRow, result.analysis_id)
    if existing:
        return NicheAnalysis.model_validate(existing.payload)
    session.add(AnalysisRow(id=result.analysis_id, payload=result.model_dump(mode="json")))
    session.flush()
    for group in result.niches:
        session.add(
            NicheRow(
                analysis_id=result.analysis_id,
                niche_id=group.id,
                name=group.name,
                size=group.count,
                trend_slope=group.trend.slope,
            )
        )
        session.add_all(
            Membership(analysis_id=result.analysis_id, niche_id=group.id, card_id=key)
            for key in group.card_ids
        )
        session.add_all(
            MonthRow(
                analysis_id=result.analysis_id,
                niche_id=group.id,
                month=p.month,
                publications=p.count,
                sources=p.sources,
            )
            for p in group.trend.monthly
        )
    session.flush()
    return result
