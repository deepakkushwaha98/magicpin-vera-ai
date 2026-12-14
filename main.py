from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from routes.context import router as context_router
from routes.reply import router as reply_router
from routes.system import router as system_router
from routes.tick import router as tick_router

app = FastAPI(title="Vera Merchant Assistant", version="1.0.0")

app.include_router(context_router)
app.include_router(tick_router)
app.include_router(reply_router)
app.include_router(system_router)


@app.exception_handler(RequestValidationError)
async def handle_invalid_request(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    _ = request, exc
    return JSONResponse(
        status_code=400,
        content={
            "accepted": False,
            "reason": "invalid_request",
            "details": "Invalid request fields",
        },
    )
