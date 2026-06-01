# Undergraduate Research Docker Lab

연구실 학부연구생을 위한 Docker 실습 자료입니다.

이 저장소는 **Docker Compose를 사용하지 않고**, 기본 Docker 명령만 사용해서 작은 full-stack 서비스를 실행해보는 실습용 파일을 제공합니다.

## 실습 목표

이 실습의 목표는 완성된 서비스를 빨리 실행하는 것이 아닙니다.

다음 Docker 개념을 직접 관찰하고 이해하는 것이 목표입니다.

- image와 container의 차이
- host port와 container port의 차이
- `EXPOSE`와 `docker run -p`의 차이
- Docker network
- container 안에서의 `localhost`
- 환경변수 전달
- Docker volume
- backend와 worker 분리
- Nginx reverse proxy
- 같은 image로 여러 worker container 실행하기

## 이 실습은 실제 LLM 추론을 하지 않습니다

서비스 이름은 `LLM Job Dashboard`이지만, 실제 LLM 모델을 다운로드하거나 실행하지 않습니다.

실제 LLM 추론을 넣으면 GPU, 메모리, 모델 다운로드, CUDA 같은 문제가 함께 등장해서 Docker 기초 실습이 너무 어려워집니다.

그래서 이 실습에서는 다음 구조만 흉내 냅니다.

```text
job 요청 생성
  -> backend가 DB에 저장
  -> Redis queue에 job id 추가
  -> worker가 job 처리
  -> 가짜 LLM 결과 JSON 파일 저장
```

## 실행 환경

권장 환경:

- Windows 노트북
- WSL2 Ubuntu
- Docker Desktop
- Docker 명령이 WSL2 터미널에서 실행되는 상태

확인:

```bash
docker version
docker ps
```

## 폴더 구조

```text
undergraduate-research-docker-lab/
  .env.example
  README.md
  frontend/
    Dockerfile
    package.json
    index.html
    src/
      main.jsx
      App.jsx
  backend/
    Dockerfile
    requirements.txt
    main.py
  worker/
    Dockerfile
    requirements.txt
    worker.py
  nginx/
    nginx.conf
    nginx.path-problem.conf
```

## 다운로드 방법

```bash
git clone https://github.com/byStander9/undergraduate-research-docker-lab.git
cd undergraduate-research-docker-lab
```

환경변수 예시 파일을 복사합니다.

```bash
cp .env.example .env
```

처음에는 `.env`의 일부 값이 비어 있는 것이 정상입니다.

```text
DATABASE_URL=
REDIS_HOST=
VITE_API_BASE_URL=
```

이 값들은 실습을 진행하면서 왜 필요한지 확인합니다.

## 이미지 빌드

```bash
docker build -t llm-dashboard-frontend ./frontend
docker build -t llm-dashboard-backend ./backend
docker build -t llm-dashboard-worker ./worker
```

확인:

```bash
docker images
```

## Docker network와 volume 생성

```bash
docker network create llm-lab-net
docker volume create pgdata
docker volume create job-results
```

## PostgreSQL과 Redis 실행

```bash
docker run -d \
  --name postgres \
  --network llm-lab-net \
  -e POSTGRES_DB=jobs \
  -e POSTGRES_USER=jobs_user \
  -e POSTGRES_PASSWORD=jobs_password \
  -v pgdata:/var/lib/postgresql/data \
  postgres:16
```

```bash
docker run -d \
  --name redis \
  --network llm-lab-net \
  redis:7-alpine
```

확인:

```bash
docker exec -it postgres psql -U jobs_user -d jobs -c "SELECT 1;"
docker exec -it redis redis-cli ping
```

Redis가 정상이라면 다음처럼 출력됩니다.

```text
PONG
```

## backend 실행

일부러 `localhost`를 넣으면 실패할 수 있습니다.

올바른 실행 예시는 다음과 같습니다.

```bash
docker run -d \
  --name llm-backend \
  --network llm-lab-net \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql://jobs_user:jobs_password@postgres:5432/jobs \
  -e REDIS_HOST=redis \
  llm-dashboard-backend
```

확인:

```bash
curl http://localhost:8000/health
```

## worker 실행

```bash
docker run -d \
  --name llm-worker \
  --network llm-lab-net \
  -e DATABASE_URL=postgresql://jobs_user:jobs_password@postgres:5432/jobs \
  -e REDIS_HOST=redis \
  -e RESULTS_DIR=/results \
  -v job-results:/results \
  llm-dashboard-worker
```

## job 생성

```bash
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"name":"first-job","prompt":"Explain Docker network."}'
```

DB에서 확인:

```bash
docker exec -it postgres psql -U jobs_user -d jobs \
  -c "SELECT id, name, status, result_path FROM jobs ORDER BY id DESC LIMIT 5;"
```

결과 파일 확인:

```bash
docker run --rm -v job-results:/results alpine ls -l /results
```

## frontend 실행

처음에는 port 연결 없이 실행해보고, 왜 브라우저에서 열리지 않는지 관찰합니다.

올바른 실행 예시는 다음과 같습니다.

```bash
docker run -d \
  --name llm-frontend \
  -p 8080:5173 \
  -e VITE_API_BASE_URL=http://localhost:8000 \
  llm-dashboard-frontend
```

브라우저에서 확인:

```text
http://localhost:8080
```

## Nginx reverse proxy 실행

Nginx까지 붙이면 브라우저는 Nginx 하나만 바라봅니다.

```text
/      -> frontend
/api/* -> backend
```

먼저 기존 frontend container를 지우고, 같은 Docker network 안에서 다시 실행합니다.

```bash
docker rm -f llm-frontend
```

```bash
docker run -d \
  --name llm-frontend \
  --network llm-lab-net \
  -e VITE_API_BASE_URL=/api \
  llm-dashboard-frontend
```

Nginx 실행:

```bash
docker run -d \
  --name llm-nginx \
  --network llm-lab-net \
  -p 8080:80 \
  -v ./nginx/nginx.conf:/etc/nginx/conf.d/default.conf:ro \
  nginx:1.27-alpine
```

확인:

```bash
curl http://localhost:8080/api/health
```

브라우저:

```text
http://localhost:8080
```

## Nginx path 문제 실습용 파일

`nginx/nginx.path-problem.conf`는 일부러 `/api/health` 요청이 404가 날 수 있게 만든 설정입니다.

실습에서 Nginx path 문제를 관찰하고 싶다면 다음처럼 실행해볼 수 있습니다.

```bash
docker rm -f llm-nginx
```

```bash
docker run -d \
  --name llm-nginx \
  --network llm-lab-net \
  -p 8080:80 \
  -v ./nginx/nginx.path-problem.conf:/etc/nginx/conf.d/default.conf:ro \
  nginx:1.27-alpine
```

확인:

```bash
curl -i http://localhost:8080/api/health
```

다시 정상 설정으로 되돌리려면 `nginx/nginx.conf`를 mount해서 Nginx를 다시 실행합니다.

## worker 여러 개 실행

같은 image로 여러 worker container를 실행할 수 있습니다.

단, container 이름은 서로 달라야 합니다.

```bash
docker run -d \
  --name llm-worker-1 \
  --network llm-lab-net \
  -e DATABASE_URL=postgresql://jobs_user:jobs_password@postgres:5432/jobs \
  -e REDIS_HOST=redis \
  -e RESULTS_DIR=/results \
  -v job-results:/results \
  llm-dashboard-worker
```

```bash
docker run -d \
  --name llm-worker-2 \
  --network llm-lab-net \
  -e DATABASE_URL=postgresql://jobs_user:jobs_password@postgres:5432/jobs \
  -e REDIS_HOST=redis \
  -e RESULTS_DIR=/results \
  -v job-results:/results \
  llm-dashboard-worker
```

## 자주 쓰는 확인 명령

```bash
docker ps
docker ps -a
docker logs llm-backend
docker logs llm-frontend
docker logs llm-worker
docker logs llm-nginx
docker network inspect llm-lab-net
docker volume inspect job-results
```

## 정리 명령

container 삭제:

```bash
docker rm -f llm-frontend llm-backend llm-worker llm-worker-1 llm-worker-2 llm-worker-3 llm-nginx postgres redis frontend-copy
```

network 삭제:

```bash
docker network rm llm-lab-net
```

volume까지 삭제:

```bash
docker volume rm pgdata job-results
```

주의: volume을 삭제하면 DB 데이터와 결과 파일도 사라집니다.
