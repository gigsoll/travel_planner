import os

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from db import init_db
from routes.auth import router as auth_router
from dotenv import load_dotenv

security = HTTPBearer(auto_error=False)

load_dotenv()


def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> None:
    token = os.getenv("API_TOKEN", "")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: API_TOKEN env var is not set",
        )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing token",
        )

    if credentials.credentials != token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing token",
        )


app = FastAPI()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


app.include_router(auth_router)


@app.get("/", dependencies=[Depends(verify_token)])
async def root():
    return {"message": "Hello World"}
