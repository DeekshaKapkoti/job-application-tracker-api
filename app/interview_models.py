from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from .database import Base, UTCDateTime


class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)

    application_id = Column(
        Integer,
        ForeignKey("applications.id"),
        nullable=False,
        index=True
    )

    interview_date = Column(UTCDateTime, nullable=False)

    interview_round = Column(Integer, nullable=False)

    interview_type = Column(String(50), nullable=False)

    status = Column(String(30), nullable=False, default="scheduled")

    notes = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    application = relationship("Application", back_populates="interviews")
