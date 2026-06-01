import os
from datetime import datetime

import psycopg
import redis
from fastapi import FastAPI
from pydantic import BaseModel

REQUIRED_ENV = ["DATABASE_URL", "REDIS_HOST"]


def require_env() -> None:
    missing = [name for name in REQUIRED_ENV if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Pass them with docker run -e."
        )


def db_conn():
    return psycopg.connect(os.environ["DATABASE_URL"])


def redis_conn():
    return redis.Redis(host=os.environ["REDIS_HOST"], port=6379, decode_responses=True)


app = FastAPI(title="LLM Job Dashboard API")


class JobCreate(BaseModel):
    name: str
    prompt: str


@app.on_event("startup")
def startup():
    require_env()
    with db_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                prompt TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                result_path TEXT,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
            """
        )


@app.get("/health")
def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.post("/jobs")
def create_job(job: JobCreate):
    with db_conn() as conn:
        row = conn.execute(
            "INSERT INTO jobs (name, prompt, status) VALUES (%s, %s, 'queued') RETURNING id",
            (job.name, job.prompt),
        ).fetchone()
        job_id = row[0]

    redis_conn().lpush("llm_jobs", str(job_id))
    return {"id": job_id, "status": "queued"}


@app.get("/jobs")
def list_jobs():
    with db_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, prompt, status, result_path, created_at, updated_at FROM jobs ORDER BY id DESC"
        ).fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "prompt": row[2],
            "status": row[3],
            "result_path": row[4],
            "created_at": row[5].isoformat(),
            "updated_at": row[6].isoformat(),
        }
        for row in rows
    ]
