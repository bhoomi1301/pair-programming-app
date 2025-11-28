import asyncio
import json
import time
import logging
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, status, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.routers.rooms import router as rooms_router
from backend.routers.autocomplete import router as autocomplete_router
from backend.database import init_db, get_db, SessionLocal
from backend.services.db import get_room_code, save_room_code
from backend.ws_manager.manager import manager
from backend.logging_config import get_logger
from backend.config import settings  

logger = get_logger()

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting application...")
    start_time = time.time()
    try:
        logger.info("🔌 Initializing database...")
        init_db()

        logger.info("🔌 Starting WebSocket manager...")
        await manager.start()

        startup_duration = time.time() - start_time
        logger.info(f"✅ Application startup completed in {startup_duration:.2f} seconds")

        yield
    except Exception as e:
        logger.critical(f"❌ Application startup failed: {e}", exc_info=True)
        raise
    finally:
        logger.info("🛑 Shutting down application...")
        shutdown_start = time.time()
        try:
            await manager.stop()
        except Exception as e:
            logger.error(f"Error during WebSocket manager shutdown: {e}", exc_info=True)
        shutdown_duration = time.time() - shutdown_start
        logger.info(f"👋 Application shutdown completed in {shutdown_duration:.2f} seconds")

app = FastAPI(
    title="Pair Programming - Backend",
    description="Real-time collaborative code editor backend with WebSocket support",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

TRUSTED_HOSTS = ["*"]

@app.middleware("http")
async def check_trusted_hosts(request: Request, call_next):
    if "*" not in TRUSTED_HOSTS:
        client_host = request.client.host
        if client_host not in TRUSTED_HOSTS:
            logger.warning(f"Blocked request from untrusted host: {client_host}")
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "Access denied"}
            )
    return await call_next(request)

API_PREFIX = "/api/v1"
app.include_router(rooms_router, prefix=f"{API_PREFIX}/rooms", tags=["rooms"])
app.include_router(autocomplete_router, prefix=f"{API_PREFIX}/autocomplete", tags=["autocomplete"])

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(f"Validation error: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "body": exc.body,
            "success": False
        },
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(f"HTTP {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "success": False},
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    error_id = f"err_{time.time_ns()}"
    logger.error(f"Unhandled exception [{error_id}]: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error",
            "error_id": error_id,
            "success": False
        },
    )

@app.get("/health", tags=["health"])
async def health_check():
    return {
        "status": "ok",
        "version": "1.0.0",
        "timestamp": time.time(),
        "success": True
    }

@app.get("/health/db", tags=["health"])
def health_check_db(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected", "success": True}
    except Exception as e:
        logger.error(f"Database health check failed: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database connection failed")

@app.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: str, token: Optional[str] = None):

    if not room_id or len(room_id) > 100:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket, room_id)

    try:
        current_code = get_room_code(room_id)
        await websocket.send_json({
            "type": "init",
            "room_id": room_id,
            "code": current_code,
            "timestamp": time.time(),
            "message": "Connected to room"
        })
        logger.info(f"Client connected to room {room_id}")

        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=300)
                msg = json.loads(data)
                msg_type = msg.get("type")

                if msg_type == "code_update":
                    await handle_code_update(websocket, room_id, msg)
                elif msg_type == "cursor_position":
                    await handle_cursor_update(websocket, room_id, msg)
                elif msg_type == "ping":
                    await websocket.send_json({"type": "pong", "timestamp": time.time()})
                else:
                    logger.warning(f"Unknown message type: {msg_type}")

            except asyncio.TimeoutError:
                try:
                    await websocket.send_json({"type": "ping"})
                except:
                    break
            except WebSocketDisconnect:
                logger.info(f"Client disconnected from room {room_id}")
                break
            except Exception as e:
                logger.error(f"Error in WebSocket handler: {e}", exc_info=True)
                await websocket.send_json({"type": "error", "code": "server_error", "message": "Internal server error"})
                break

    finally:
        await manager.disconnect(websocket, room_id)
        logger.info(f"Client disconnected from room {room_id}")

async def handle_code_update(websocket: WebSocket, room_id: str, msg: Dict[str, Any]):
    code_text = msg.get("code", "")
    if len(code_text) > 10_000_000:
        await websocket.send_json({"type": "error", "code": "message_too_large", "message": "Code exceeds maximum size"})
        return

    save_room_code(room_id, code_text)
    await manager.broadcast(
        room_id,
        json.dumps({"type": "code_update", "code": code_text, "from": "server", "timestamp": time.time()}),
        exclude=websocket
    )
    await websocket.send_json({"type": "ack", "message": "Update received", "timestamp": time.time()})

async def handle_cursor_update(websocket: WebSocket, room_id: str, msg: Dict[str, Any]):
    cursor_pos = msg.get("position", {})
    user_id = msg.get("user_id", "anonymous")
    await manager.broadcast(
        room_id,
        json.dumps({"type": "cursor_update", "user_id": user_id, "position": cursor_pos, "timestamp": time.time()}),
        exclude=websocket
    )

@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.url.path in ["/health", "/health/", "/health/db"]:
        return await call_next(request)

    request_id = request.headers.get("X-Request-ID") or f"req_{time.time_ns()}"
    logger.info(f"→ {request_id} {request.method} {request.url} from {request.client.host if request.client else 'unknown'}")
    start_time = time.time()
    response = None
    try:
        response = await call_next(request)
        process_time = (time.time() - start_time) * 1000
        logger.info(f"← {request_id} {request.method} {request.url.path} {response.status_code} in {process_time:.2f}ms")
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{process_time:.2f}ms"
        return response
    except Exception as e:
        process_time = (time.time() - start_time) * 1000
        logger.error(f"! {request_id} {request.method} {request.url.path} failed after {process_time:.2f}ms: {str(e)}", exc_info=True)
        raise
