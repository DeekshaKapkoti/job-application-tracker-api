import argparse
import csv
import sys
from pathlib import Path

from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database import Base, SessionLocal, engine
from app.models import Application
from app.schemas import ApplicationCreate
from app.user_crud import get_user_by_email


def parse_row(row: dict) -> ApplicationCreate:
    """Check one CSV row with the same rules the API uses."""
    # Leave out blank cells so the schema applies its defaults or reports them missing.
    values = {
        name: value.strip()
        for name, value in row.items()
        if name and value and value.strip()
    }
    if "status" in values:
        values["status"] = values["status"].lower()
    return ApplicationCreate(**values)


def describe_error(error: ValidationError) -> str:
    """Turn a validation error into one readable line."""
    return "; ".join(f"{item['loc'][0]}: {item['msg']}" for item in error.errors())


def import_csv(csv_path: Path, owner_id: int) -> tuple[int, list[str]]:
    """Save the valid rows for one user. Return how many were saved and a message for each bad row."""
    db = SessionLocal()
    inserted = 0
    errors = []

    try:
        with csv_path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)

            for row in reader:
                try:
                    data = parse_row(row)
                except ValidationError as error:
                    errors.append(f"Line {reader.line_num}: {describe_error(error)}")
                    continue

                db.add(Application(**data.model_dump(), owner_id=owner_id))
                inserted += 1

        db.commit()
        return inserted, errors
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Import applications from the seed CSV file.")
    parser.add_argument("--email", required=True, help="registered user who will own the rows")
    args = parser.parse_args()

    csv_path = Path("data/job_applications_seed.csv")
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = get_user_by_email(db, args.email)
        if user is None:
            sys.exit(f"No user with the email {args.email}. Register it first.")
        owner_id = user.id

    inserted_count, errors = import_csv(csv_path, owner_id)
    print(f"Imported {inserted_count} records from {csv_path}")

    if errors:
        print(f"Skipped {len(errors)} invalid rows:")
        for error in errors:
            print(f"  {error}")


if __name__ == "__main__":
    main()
