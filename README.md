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

### Authentication
Most endpoints require:
- `Authorization: Bearer <API_TOKEN>`

### Quick test
1) Register a user (public):
```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"secret"}'
```

2) Create a project with places (protected):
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

## Endpoints

### Public
#### `POST /auth/register`
Creates a user in SQLite.
- Request body:
```json
{ "username": "alice", "password": "secret" }
```
- Responses:
  - `201`: `{"access_token":"<API_TOKEN>","token_type":"bearer"}`
  - `409`: user already exists

#### `POST /auth/login`
Checks username/password against SQLite.
- Request body:
```json
{ "username": "alice", "password": "secret" }
```
- Responses:
  - `200`: `{"access_token":"<API_TOKEN>","token_type":"bearer"}`
  - `401`: invalid credentials

### Protected (Bearer token)
#### `GET /`
Health/info endpoint.
- `200`: `{"message":"Hello World"}`

## Travel Projects (`/projects`)
Validation rules:
- A project delete is blocked if **any** of its places has `visited=true` (`409`).

### CRUD
#### `POST /projects`
Create an empty travel project.
- Request body:
```json
{ "name": "Trip name", "description": "optional", "start_date": "YYYY-MM-DD" }
```
- Response:
  - `201`: project object

#### `GET /projects`
List all travel projects.
- Response:
  - `200`: array of project objects

#### `GET /projects/{project_id}`
Get a single project.
- Response:
  - `200`: project object
  - `404`: not found

#### `PATCH /projects/{project_id}`
Update project fields. To clear a value, set it to `null`.
- Request body (any subset of fields):
```json
{ "name": "New name", "description": null, "start_date": "YYYY-MM-DD" }
```
- Response:
  - `200`: updated project object
  - `404`: not found

#### `DELETE /projects/{project_id}`
Delete a project.
- Constraints:
  - `409` if any place in the project is marked as visited
- Response:
  - `204`: deleted
  - `404`: not found

## Places / Project Places (`/projects/.../places`)
Validation rules:
- Maximum **10 places per project** (`400`).
- Cannot add the same `external_id` to the same project more than once (`409`).
- When adding places, the backend validates `external_id` against the Art Institute of Chicago API (`404` if artwork not found).

### Create project with places
#### `POST /projects/with-places`
Create a project and add multiple places in one request.
- Request body:
```json
{
  "name": "Trip name",
  "description": "optional",
  "start_date": "YYYY-MM-DD",
  "places": [
    { "external_id": "161", "notes": "Hello" }
  ]
}
```
- Response:
  - `201`: `{ "project": { ... }, "places": [ { ... }, ... ] }`
  - `400`: more than 10 places
  - `409`: duplicate external ids in request
  - `404`: artwork not found in Art Institute API

### Add / List / Get places
#### `POST /projects/{project_id}/places`
Add a place to an existing project.
- Request body:
```json
{ "external_id": "161", "notes": "optional" }
```
- Response:
  - `201`: created place object
  - `404`: project not found
  - `404`: artwork not found
  - `400`: max 10 places reached
  - `409`: duplicate within project

#### `GET /projects/{project_id}/places`
List all places for a project.
- Response:
  - `200`: array of place objects
  - `404`: project not found

#### `GET /projects/{project_id}/places/{place_id}`
Get a single place.
- Response:
  - `200`: place object
  - `404`: place not found

### Update place
#### `PATCH /projects/{project_id}/places/{place_id}`
Update `notes` and/or `visited`.
- Request body (any subset of fields):
```json
{ "notes": "new notes", "visited": true }
```
- Notes:
  - setting `visited=true` sets `visited_at` automatically
  - setting `visited=false` clears `visited_at`
- Response:
  - `200`: updated place object
  - `404`: place not found

