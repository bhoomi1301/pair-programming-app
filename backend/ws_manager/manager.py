from typing import Dict, List, Optional, Set, Awaitable, Callable, Any
import asyncio
import time
import json
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

PING_INTERVAL = 20  
PING_TIMEOUT = 30  
CONNECTION_TIMEOUT = 300  
MAX_MESSAGE_SIZE = 1024 * 1024  

class ConnectionManager:
    def __init__(self):
        # room_id -> list of (websocket, last_active)
        self.active: Dict[str, List[tuple[WebSocket, float]]] = {}
        # Per-room locks to avoid race conditions
        self.locks: Dict[str, asyncio.Lock] = {}
        # Task for periodic ping and cleanup
        self.cleanup_task: Optional[asyncio.Task] = None
        # Event to signal shutdown
        self.shutdown_event = asyncio.Event()
        # Track connection times
        self.connection_times: Dict[WebSocket, float] = {}
        # Track ping tasks
        self.ping_tasks: Dict[WebSocket, asyncio.Task] = {}
        
    async def start(self):
        """Start background tasks."""
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        
    async def stop(self):
        """Stop background tasks and clean up."""
        self.shutdown_event.set()
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
        
        for room_id in list(self.active.keys()):
            async with self.locks.get(room_id, asyncio.Lock()):
                for websocket, _ in self.active.get(room_id, []):
                    await self._safe_close(websocket)
                self.active[room_id].clear()

    def _ensure_room(self, room_id: str):
        if room_id not in self.active:
            self.active[room_id] = []
        if room_id not in self.locks:
            self.locks[room_id] = asyncio.Lock()

    async def connect(self, websocket: WebSocket, room_id: str):
        """Accept and add a websocket to the room with timeout handling."""
        try:
            await websocket.accept()
            self._ensure_room(room_id)
            now = time.time()
            
            self.connection_times[websocket] = now
            
            self.ping_tasks[websocket] = asyncio.create_task(
                self._ping_loop(websocket, room_id)
            )
            
            async with self.locks[room_id]:
                self.active[room_id].append((websocket, now))
                
            logger.info(f"New connection in room {room_id}, total: {len(self.active[room_id])}")
            
        except Exception as e:
            logger.error(f"Error accepting WebSocket connection: {e}")
            await self._safe_close(websocket)
            raise

    async def disconnect(self, websocket: WebSocket, room_id: str):
        """Remove websocket from the room and clean up resources."""
        if room_id not in self.active:
            return
            
        try:
            if websocket in self.ping_tasks:
                self.ping_tasks[websocket].cancel()
                try:
                    await self.ping_tasks[websocket]
                except (asyncio.CancelledError, Exception):
                    pass
                del self.ping_tasks[websocket]
                
            if websocket in self.connection_times:
                del self.connection_times[websocket]
                
            async with self.locks[room_id]:
                self.active[room_id] = [
                    (ws, t) for ws, t in self.active.get(room_id, []) 
                    if ws != websocket
                ]
                
                if not self.active[room_id]:
                    del self.active[room_id]
                    if room_id in self.locks:
                        del self.locks[room_id]
                        
            logger.info(f"Disconnected from room {room_id}, remaining: {len(self.active.get(room_id, []))}")
            
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect: {e}")
            
        finally:
            await self._safe_close(websocket)

    async def broadcast(
        self, 
        room_id: str, 
        message: str, 
        exclude: Optional[WebSocket] = None,
        message_type: str = "text"
    ) -> None:
        """Send message to all connections in a room except the excluded websocket.
        
        Args:
            room_id: The ID of the room to broadcast to
            message: The message to send
            exclude: Optional WebSocket to exclude from the broadcast
            message_type: Type of message ('text' or 'bytes')
        """
        if room_id not in self.active:
            return
            
        async with self.locks.get(room_id, asyncio.Lock()):
            connections = list(self.active.get(room_id, []))
            
        for websocket, _ in connections:
            if exclude is not None and websocket is exclude:
                continue
                
            try:
                if message_type == 'text':
                    await websocket.send_text(message)
                else:
                    await websocket.send_bytes(message)
                    
                self._update_connection_time(websocket, room_id)
                
            except (WebSocketDisconnect, RuntimeError) as e:
                logger.info(f"WebSocket disconnected during broadcast: {e}")
                await self.disconnect(websocket, room_id)
                
            except Exception as e:
                logger.error(f"Error sending WebSocket message: {e}")
                await self.disconnect(websocket, room_id)

    async def _ping_loop(self, websocket: WebSocket, room_id: str) -> None:
        """Background task to send pings and detect dead connections."""
        last_pong = time.time()
        
        try:
            while not self.shutdown_event.is_set():
                if time.time() - last_pong > PING_TIMEOUT:
                    logger.warning(f"No pong received in {PING_TIMEOUT}s, disconnecting")
                    break
                    
                try:
                    await websocket.send_json({"type": "ping", "timestamp": time.time()})
                except (WebSocketDisconnect, RuntimeError):
                    break
                    
                await asyncio.sleep(PING_INTERVAL)
                
        except asyncio.CancelledError:
            logger.debug("Ping task cancelled")
            
        except Exception as e:
            logger.error(f"Error in ping loop: {e}")
            
        finally:
            await self.disconnect(websocket, room_id)
            
    async def _cleanup_loop(self) -> None:
        """Background task to clean up stale connections."""
        try:
            while not self.shutdown_event.is_set():
                current_time = time.time()
                stale_connections = []
                
                for room_id in list(self.active.keys()):
                    async with self.locks.get(room_id, asyncio.Lock()):
                        for websocket, last_active in list(self.active.get(room_id, [])):
                            if current_time - last_active > CONNECTION_TIMEOUT:
                                stale_connections.append((websocket, room_id))
                
                for websocket, room_id in stale_connections:
                    logger.info(f"Disconnecting stale connection in room {room_id}")
                    await self.disconnect(websocket, room_id)
                
                await asyncio.sleep(30)  
                
        except asyncio.CancelledError:
            logger.debug("Cleanup task cancelled")
            
        except Exception as e:
            logger.error(f"Error in cleanup loop: {e}")
            
    def _update_connection_time(self, websocket: WebSocket, room_id: str) -> None:
        """Update the last active time for a connection."""
        current_time = time.time()
        self.connection_times[websocket] = current_time
        
        if room_id in self.active:
            for i, (ws, _) in enumerate(self.active[room_id]):
                if ws == websocket:
                    self.active[room_id][i] = (websocket, current_time)
                    break
                    
    async def _safe_close(self, websocket: WebSocket) -> None:
        """Safely close a WebSocket connection."""
        try:
            await websocket.close()
        except Exception as e:
            logger.debug(f"Error closing WebSocket: {e}")
            
    def get_connections(self, room_id: str) -> List[WebSocket]:
        """Return current connections list (not async)."""
        return [ws for ws, _ in self.active.get(room_id, [])]
        
    def get_connection_count(self, room_id: str) -> int:
        """Get the number of active connections in a room."""
        return len(self.active.get(room_id, []))


manager = ConnectionManager()

import asyncio

async def init_manager():
    await manager.start()
    
asyncio.create_task(init_manager())
