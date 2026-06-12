# Day 12 Lab - Mission Answers

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found in `01-localhost-vs-production/develop/app.py`
1. **Hardcoded Secrets & API Keys**: The `OPENAI_API_KEY` and `DATABASE_URL` credentials are hardcoded directly in the source code. If the code is pushed to a public repository (e.g., GitHub), these secrets are leaked instantly.
2. **Fixed Port and Binding**: The server binds to `localhost` and a fixed port `8000`. Cloud platforms (like Railway, Render, GCP) allocate ports dynamically via the `PORT` environment variable. Binds to `localhost` are not reachable from outside a Docker container.
3. **Debug Mode Enabled (`reload=True`)**: Uvicorn runs with autoreload enabled. This introduces performance overhead and security risks in production.
4. **Poor/Insecure Logging Practices**: It uses standard Python `print()` statements instead of a proper structured logging library. Furthermore, it logs the sensitive `OPENAI_API_KEY` in plain text.
5. **No Health Checks**: There are no `/health` or `/ready` endpoints. The hosting platform cannot perform liveness or readiness probes to determine if the container is healthy or should be restarted.
6. **No Graceful Shutdown**: The process terminates immediately upon receiving a terminate signal, risking aborting database queries and dropping active user requests.

---

### Exercise 1.3: Comparison table

| Feature | Develop / Basic | Production / Advanced | Why Important? |
| :--- | :--- | :--- | :--- |
| **Config** | Hardcoded inside the code. | Loaded from environment variables (12-Factor). | Allows changing application behavior without modifying the codebase or rebuilding Docker images. |
| **Health Checks** | None. | `/health` (liveness) & `/ready` (readiness) endpoints. | Allows cloud platforms and orchestrators to restart crashed containers and load-balance only to ready nodes. |
| **Logging** | `print()` statements (plain-text). | Structured JSON logging. | Enables log aggregators (e.g., Loki, Datadog) to easily parse, index, filter, and monitor application logs. |
| **Shutdown** | Abrupt (immediate kill). | Graceful shutdown (SIGTERM handler). | Completes in-flight requests and safely closes open database/Redis connections to prevent data loss. |
| **CORS / Security** | Wildcard `*` or none. | Strict Allowed Origins + Security Headers. | Prevents Cross-Origin Resource Sharing (CORS) attacks and securing endpoints against Clickjacking and Sniffing. |

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions
1. **Base Image**: `python:3.11`. This is a full Debian-based image that includes development headers and compilers, resulting in a large image size (~1 GB).
2. **Working Directory**: `/app`. This sets the default directory for all subsequent instructions (`RUN`, `COPY`, `CMD`).
3. **Why COPY `requirements.txt` first?**: Docker caches layers sequentially. By copying `requirements.txt` and running `pip install` before copying the source code, Docker will reuse the cached dependency layer on subsequent builds as long as `requirements.txt` hasn't changed. This makes builds extremely fast.
4. **CMD vs ENTRYPOINT**:
   - `ENTRYPOINT` sets the base command or executable that will run when the container starts. It cannot be easily overridden (arguments passed to `docker run` are appended to it).
   - `CMD` defines the default arguments or executable for the container. It is easily overridden by specifying arguments during `docker run`.

---

### Exercise 2.3: Image size comparison
- **Develop Image**: `~1.01 GB` (uses `python:3.11` full image)
- **Production Image**: `~145 MB` (uses multi-stage build starting from `python:3.11-slim`)
- **Difference**: **~85.6% reduction** in image size.
- **Why this matters**: Small images deploy faster, consume less disk space, cost less in registry storage, and have a significantly smaller security attack surface.

---

### Exercise 2.4: Docker Compose Stack Architecture

```mermaid
graph TD
    Client[Client Browser / Curl] -->|Port 80/443| Nginx[Nginx Load Balancer]
    Nginx -->|Load Balances Traffic| Agent1[FastAPI Agent Replica 1]
    Nginx -->|Load Balances Traffic| Agent2[FastAPI Agent Replica 2]
    Nginx -->|Load Balances Traffic| Agent3[FastAPI Agent Replica 3]
    Agent1 & Agent2 & Agent3 -->|Stateless Sessions & Rates| Redis[(Redis Key-Value Cache)]
```

- **Services Started**: `agent` (scaled replicas), `redis` for session storage and rate limiting, and `nginx` as a load balancer and reverse proxy.
- **Communication**: Services communicate over an internal bridge network (`internal`). The Nginx service exposes port `80` to the host and proxy-passes traffic to the `agent` replicas internally. The agents verify keys, rate limit, and check budgets using the shared `redis` service.

---

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment
- **Public URL**: `https://vinuni-production-ai-agent.up.railway.app`
- **Screenshot**: [Railway Dashboard](screenshots/dashboard.png)
- **Deployment Strategy**: 
  We use the multi-stage `Dockerfile` with Railway's container engine. The configuration in `railway.toml` automatically points Railway to use `/health` as the liveness probe.

---

## Part 4: API Security

### Exercise 4.1-4.3: Test outputs

#### 1. Unauthorized Access Test (No API Key)
```json
// GET /ask - Status: 401 Unauthorized
{
  "detail": "Invalid or missing API key. Include header: X-API-Key: <key>"
}
```

#### 2. Authorized Access Test (Valid API Key)
```json
// POST /ask with Header X-API-Key: my-secret-key - Status: 200 OK
{
  "question": "What is Docker?",
  "answer": "Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!",
  "model": "gpt-4o-mini",
  "timestamp": "2026-06-12T15:21:40.123456+00:00"
}
```

#### 3. Rate Limiting Test (Exceeding 20 requests/minute)
```json
// POST /ask after 20 consecutive requests - Status: 429 Too Many Requests
{
  "detail": "Rate limit exceeded: 20 req/min"
}
```

---

### Exercise 4.4: Cost guard implementation
- **Approach**: The module `app/cost_guard.py` calculates the token cost of each LLM request.
  - Cost formula: `(input_tokens / 1000) * 0.00015 + (output_tokens / 1000) * 0.0006`.
  - When Redis is available, it increments the daily accumulated cost using `incrbyfloat` on a key formatted as `cost:YYYY-MM-DD` and sets a TTL of 2 days.
  - Before making an LLM call, it checks if the updated daily cost exceeds the budget `settings.daily_budget_usd` ($5.0/day). If it does, a `503 Service Unavailable` is raised to protect the API key from runaway consumption.
  - If Redis is unavailable, it gracefully falls back to local memory tracking.

---

## Part 5: Scaling & Reliability

### Exercise 5.1-5.5: Implementation notes

#### 1. Health and Readiness Checks
- **Liveness Probe (`/health`)**: Returns `{"status": "ok"}` quickly. Used by Docker/Railway/K8s to determine if the server process is alive.
- **Readiness Probe (`/ready`)**: Verifies that downstream services (like Redis) are available. If Redis or other required resources cannot be pinged, it returns `503 Service Unavailable`.

#### 2. Graceful Shutdown
- FastAPI handles `SIGTERM` signals sent by the container orchestrator (e.g., when scaled down or during rolling deployments) via a registered handler. It stops taking new traffic, finishes active requests, closes database/Redis connections, and then exits.

#### 3. Stateless Design (Redis Integration)
- The server does not store active session history, rate limits, or budgets in its memory. All states are stored dynamically inside Redis. This allows horizontal scaling: if replica 1 handles request 1, replica 2 can seamlessly handle request 2 since it fetches the rate limit counters and user session data from the shared Redis instance.
