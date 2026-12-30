from sqlalchemy import Column, Date, DateTime, Integer, String, Text, func
from sqlalchemy.orm import relationship

from .database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(120), nullable=False, index=True)
    job_title = Column(String(120), nullable=False, index=True)
    application_date = Column(Date, nullable=False)
    status = Column(String(30), nullable=False, default="applied", index=True)
    interview_round = Column(Integer, nullable=False, default=0)
    notes = Column(Text, nullable=True)
    result = Column(String(100), nullable=True, default="pending")

    # Automatically set timestamps for record creation and updates.
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Deleting an application also deletes its interviews.
    interviews = relationship(
        "Interview",
        back_populates="application",
        cascade="all, delete-orphan",
    )


# "Interview" above is looked up by name, so its module must always be loaded too.
from . import interview_models  # noqa: E402,F401
