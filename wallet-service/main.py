from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from controller import router
from database import init_db
from service import WalletError


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Wallet Service", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(WalletError)
async def wallet_error(request: Request, exc: WalletError):
    return JSONResponse(status_code=400, content={"status": "error", "message": str(exc)})


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"status": "error", "message": "Invalid request"})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
