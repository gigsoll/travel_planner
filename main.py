from fastapi import Depends, FastAPI
from dotenv import load_dotenv

from db import init_db
from routes.auth import router as auth_router
from auth_deps import verify_token
from routes.places import router as places_router
from routes.projects import router as projects_router

load_dotenv()


app = FastAPI()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


app.include_router(auth_router)
app.include_router(places_router)
app.include_router(projects_router)


@app.get("/", dependencies=[Depends(verify_token)])
async def root():
    return {"message": "Hello World"}
