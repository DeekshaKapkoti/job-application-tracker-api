from fastapi import FastAPI

from . import models, interview_models
from .database import Base, engine
from .routers import applications
from .api_interviews import router as interview_router

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Job Application and Interview Preparation Tracker API",
    description="A simple API for tracking job applications and interview preparation.",
    version="1.0.0",
)

# Register API routers
app.include_router(applications.router)
app.include_router(interview_router)


@app.get("/")
def root():
    return {"message": "Job Tracker API is running"}
