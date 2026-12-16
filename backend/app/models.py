"""SQLAlchemy ORM models for ChartSense."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    asset_type: Mapped[str] = mapped_column(String(32), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    primary_timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    timeframes_json: Mapped[str] = mapped_column(Text, nullable=False)
    account_size: Mapped[float] = mapped_column(Float, nullable=False)
    risk_percent: Mapped[float] = mapped_column(Float, nullable=False)
    min_rr: Mapped[float] = mapped_column(Float, nullable=False, default=1.5)
    provider_name: Mapped[str] = mapped_column(String(32), nullable=False)

    signal: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    trend: Mapped[str] = mapped_column(String(16), nullable=False)

    raw_model_json: Mapped[str] = mapped_column(Text, nullable=False)
    validated_plan_json: Mapped[str] = mapped_column(Text, nullable=False)
    sizing_json: Mapped[str] = mapped_column(Text, nullable=False)
    market_context_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    outcome: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    actual_exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    outcome_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    images: Mapped[list["AnalysisImage"]] = relationship(
        "AnalysisImage",
        back_populates="analysis",
        cascade="all, delete-orphan",
        order_by="AnalysisImage.sort_order",
    )


class AnalysisImage(Base):
    __tablename__ = "analysis_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    analysis_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    analysis: Mapped["Analysis"] = relationship("Analysis", back_populates="images")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class ExecutionOrder(Base):
    __tablename__ = "execution_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    analysis_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    broker_name: Mapped[str] = mapped_column(String(32), nullable=False)
    account_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False)
    requested_price: Mapped[float] = mapped_column(Float, nullable=False)
    executed_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float] = mapped_column(Float, nullable=False)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    ticket: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confirmed_by_user: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
