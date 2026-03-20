# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app

# Layer 1: install dependencies 
COPY pyproject.toml /app/
RUN pip install --no-cache-dir \
    "python-dotenv>=0.9.9" \
    "fastapi[standard]>=0.135.1" \
    "pydantic>=2.12.5" \
    "sqlalchemy>=2.0.48" \
    "uvicorn>=0.42.0"

# Layer 2: copy application code
COPY main.py db.py models.py auth_deps.py /app/
COPY routes/ /app/routes/

# SQLite DB lives on a Docker volume mounted at /data.
ENV DATABASE_URL=sqlite:////data/travel_planner.sqlite

RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

