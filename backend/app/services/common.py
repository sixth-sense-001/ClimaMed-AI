"""Shared database service helpers for pagination, lookups, and integrity checks."""

from datetime import date
from typing import TypeVar

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


def get_or_404(
    db: Session,
    model: type[ModelT],
    record_id: int,
    resource_name: str,
) -> ModelT:
    """Fetch a primary-key record or raise HTTP 404."""
    instance = db.get(model, record_id)
    if instance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource_name} with id {record_id} was not found.",
        )
    return instance


def paginate_select(
    db: Session,
    stmt: Select[tuple[ModelT]],
    limit: int,
    offset: int,
) -> tuple[list[ModelT], int]:
    """Execute a paginated SELECT and return (items, total_count)."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.execute(count_stmt).scalar_one())
    items = list(db.scalars(stmt.limit(limit).offset(offset)).all())
    return items, total


def commit_or_409(
    db: Session,
    instance: ModelT | None = None,
    conflict_detail: str = "Record violates a uniqueness or relational constraint.",
) -> ModelT | None:
    """Commit the current transaction or roll back and raise HTTP 409."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_detail,
        ) from exc

    if instance is not None:
        db.refresh(instance)
    return instance


def delete_or_409(
    db: Session,
    instance: ModelT,
    conflict_detail: str = "Cannot delete record referenced by historical data.",
) -> None:
    """Delete a record or raise HTTP 409 if referenced by child records."""
    db.delete(instance)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_detail,
        ) from exc


def ensure_date_order(
    start: date | None,
    end: date | None,
    start_label: str,
    end_label: str,
) -> None:
    """Raise HTTP 422 if both dates are set and end precedes start."""
    if start is not None and end is not None and end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{end_label} cannot precede {start_label}.",
        )


def ensure_lte(
    value: int,
    upper_bound: int,
    value_label: str,
    bound_label: str,
) -> None:
    """Raise HTTP 422 if value exceeds upper_bound."""
    if value > upper_bound:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{value_label} cannot exceed {bound_label}.",
        )
