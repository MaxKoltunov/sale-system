import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from clients import ServiceError
from controller import router

app = FastAPI(title="API Gateway")
app.include_router(router)


@app.exception_handler(ServiceError)
async def service_error(request: Request, exc: ServiceError):
    logging.getLogger("uvicorn.error").warning("Purchase failed: %s", exc)
    return JSONResponse(status_code=400, content={"message": str(exc)})


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"message": "Invalid request"})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
