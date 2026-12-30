from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import models, interview_models
from .database import Base, engine
from .routers import applications, auth
from .api_interviews import router as interview_router

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Job Application and Interview Preparation Tracker API",
    description="A simple API for tracking job applications and interview preparation.",
    version="1.0.0",
    # Keep accepting JSON sent without a Content-Type header, as before FastAPI 0.170.
    # This is safe here because the token is sent in a header, not in a cookie that
    # browsers would add to requests made by other websites.
    strict_content_type=False,
)


@app.exception_handler(RequestValidationError)
def handle_validation_error(_request: Request, exc: RequestValidationError):
    """Return the usual 422 without "input", which would repeat a rejected password."""
    errors = [
        {key: value for key, value in error.items() if key != "input"}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


# Register API routers
app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(interview_router)


@app.get("/")
def root():
    return {"message": "Job Tracker API is running"}
