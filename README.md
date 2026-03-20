## Travel Planner (FastAPI + SQLite)

### Prerequisites
- Docker installed

### Environment variables
- `API_TOKEN` (required): token used for `Authorization: Bearer <token>` requests
- `DATABASE_URL` (optional): defaults to `sqlite:////data/travel_planner.sqlite`

### Build
```bash
docker build -t travel-planner .
```

### Run
```bash
docker run --rm -p 8000:8000 \
  -e API_TOKEN="your-secret-token" \
  -v travel_planner_data:/data \
  travel-planner
```

### Quick test
1) Register a user:
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"secret"}'
```

2) Create a project with places:
```bash
curl -X POST http://localhost:8000/projects/with-places \
  -H "Authorization: Bearer your-secret-token" \
  -H "Content-Type: application/json" \
  -d '{
    "name":"Test with places",
    "description":"IDK",
    "start_date":"2026-03-20",
    "places":[{"external_id":"161","notes":"Hello"}]
  }'
```

