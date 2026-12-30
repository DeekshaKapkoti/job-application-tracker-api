from sqlalchemy.orm import Query, Session
from .interview_models import Interview
from .models import Application
from .schemas import InterviewCreate, InterviewUpdate


def _owned_by(db: Session, owner_id: int) -> Query:
    """Start a query that can only see interviews of one user's applications.

    Every read, update and delete below must start here.
    """
    return (
        db.query(Interview)
        .join(Interview.application)
        .filter(Application.owner_id == owner_id)
    )


def create_interview(db: Session, interview: InterviewCreate):
    db_interview = Interview(**interview.model_dump())
    db.add(db_interview)
    db.commit()
    db.refresh(db_interview)
    return db_interview


def get_interview(db: Session, interview_id: int, owner_id: int):
    """Return one interview, or None if it does not exist or belongs to someone else."""
    return _owned_by(db, owner_id).filter(
        Interview.id == interview_id
    ).first()


def get_all_interviews(db: Session, owner_id: int, page: int = 1, page_size: int = 20):
    """Return one page of interviews, newest first."""
    return (
        _owned_by(db, owner_id)
        .order_by(Interview.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )


def get_interviews_by_application(db: Session, application_id: int, owner_id: int):
    return _owned_by(db, owner_id).filter(
        Interview.application_id == application_id
    ).all()


def update_interview(
    db: Session,
    interview_id: int,
    interview: InterviewUpdate,
    owner_id: int
):
    db_interview = get_interview(db, interview_id, owner_id)

    if db_interview is None:
        return None

    update_data = interview.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_interview, key, value)

    db.commit()
    db.refresh(db_interview)

    return db_interview


def delete_interview(db: Session, interview_id: int, owner_id: int):
    db_interview = get_interview(db, interview_id, owner_id)

    if db_interview is None:
        return None

    db.delete(db_interview)
    db.commit()

    return db_interview