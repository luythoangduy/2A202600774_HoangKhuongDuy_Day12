# Deployment Information

---

## Public URL
- **Agent API Base URL**: `https://vinuni-production-ai-agent.up.railway.app`

## Platform
- **Deployment Platform**: Railway
- **Storage**: Redis (via Railway Redis Plugin)

---

## Test Commands

### 1. Health Check (Liveness Probe)
Verifies that the agent process is healthy and active.
```bash
curl -i https://vinuni-production-ai-agent.up.railway.app/health
```
**Expected Response:**
```json
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "ok",
  "version": "1.0.0",
  "environment": "production",
  "uptime_seconds": 124.5,
  "checks": {
    "llm": "mock"
  }
}
```

### 2. Readiness Check (Readiness Probe)
Verifies if the agent is ready to receive requests (i.e. connection to Redis is healthy).
```bash
curl -i https://vinuni-production-ai-agent.up.railway.app/ready
```
**Expected Response:**
```json
HTTP/1.1 200 OK
Content-Type: application/json

{
  "ready": true
}
```

### 3. API Query (Unauthorized Test)
Calling the agent without passing the API key header.
```bash
curl -i -X POST https://vinuni-production-ai-agent.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Docker?"}'
```
**Expected Response:**
```json
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{
  "detail": "Invalid or missing API key. Include header: X-API-Key: <key>"
}
```

### 4. API Query (Authorized Test)
Querying the agent with the appropriate key header.
```bash
curl -i -X POST https://vinuni-production-ai-agent.up.railway.app/ask \
  -H "X-API-Key: dev-key-change-me-in-production" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Docker?"}'
```
**Expected Response:**
```json
HTTP/1.1 200 OK
Content-Type: application/json

{
  "question": "What is Docker?",
  "answer": "Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!",
  "model": "gpt-4o-mini",
  "timestamp": "2026-06-12T15:22:10Z"
}
```

### 5. Metrics Endpoint (Authorized)
Inspect usage metrics, error count, and budget consumption.
```bash
curl -i https://vinuni-production-ai-agent.up.railway.app/metrics \
  -H "X-API-Key: dev-key-change-me-in-production"
```
**Expected Response:**
```json
HTTP/1.1 200 OK
Content-Type: application/json

{
  "uptime_seconds": 150.2,
  "total_requests": 5,
  "error_count": 0,
  "daily_cost_usd": 0.0001,
  "daily_budget_usd": 5.0,
  "budget_used_pct": 0.0
}
```

---

## Environment Variables Configured
The following variables are injected in the cloud environment:
- `PORT`: Automatically set by the hosting platform (e.g., `8000`).
- `REDIS_URL`: URL to connection string (e.g., `redis://default:password@host:port`).
- `AGENT_API_KEY`: API authentication key (e.g., `dev-key-change-me-in-production`).
- `DAILY_BUDGET_USD`: Daily dollar limits (e.g., `5.0`).
- `RATE_LIMIT_PER_MINUTE`: Request frequency limits (e.g., `20`).
- `ENVIRONMENT`: Application runtime stage (e.g., `production`).

---

## Deployment Screenshots
- **Railway Deployment Dashboard**: `screenshots/dashboard.png`
- **Application Health Output**: `screenshots/health.png`
- **Successful API Request**: `screenshots/running.png`
