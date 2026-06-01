import json
import os
import time
from datetime import datetime
from pathlib import Path

import psycopg
import redis

REQUIRED_ENV = ["DATABASE_URL", "REDIS_HOST", "RESULTS_DIR"]


def require_env() -> None:
    missing = [name for name in REQUIRED_ENV if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Worker missing required environment variables: "
            + ", ".join(missing)
            + ". Pass them with docker run -e."
        )


def db_conn():
    return psycopg.connect(os.environ["DATABASE_URL"])


def redis_conn():
    return redis.Redis(host=os.environ["REDIS_HOST"], port=6379, decode_responses=True)


def update_job(job_id: int, status: str, result_path: str | None = None) -> None:
    with db_conn() as conn:
        conn.execute(
            "UPDATE jobs SET status=%s, result_path=%s, updated_at=NOW() WHERE id=%s",
            (status, result_path, job_id),
        )


def main():
    require_env()

    results_dir = Path(os.environ["RESULTS_DIR"])
    results_dir.mkdir(parents=True, exist_ok=True)

    r = redis_conn()
    print("worker started. waiting for jobs...")

    while True:
        item = r.brpop("llm_jobs", timeout=5)
        if not item:
            print("no job. waiting...")
            continue

        _, raw_job_id = item
        job_id = int(raw_job_id)

        print(f"picked job_id={job_id}")
        update_job(job_id, "running")
        time.sleep(3)

        result = {
            "job_id": job_id,
            "message": "This is a simulated LLM result, not real model inference.",
            "finished_at": datetime.utcnow().isoformat(),
        }
        result_path = results_dir / f"job-{job_id}.json"
        result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

        update_job(job_id, "done", str(result_path))
        print(f"finished job_id={job_id}, result={result_path}")


if __name__ == "__main__":
    main()
