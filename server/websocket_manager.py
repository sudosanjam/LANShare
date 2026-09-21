"""
WebSocket connection manager and real-time event dispatcher for LANShare.
Maintains active client connections and broadcasts state mutations across all LAN devices.
"""
import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
from fastapi import WebSocket

logger = logging.getLogger("lanshare.ws")


class ClientConnection:
    def __init__(self, websocket: WebSocket, client_id: str, device_name: str, ip: str):
        self.websocket = websocket
        self.client_id = client_id
        self.device_name = device_name
        self.ip = ip

    def to_dict(self) -> Dict[str, Any]:
        return {
            "client_id": self.client_id,
            "device_name": self.device_name,
            "ip": self.ip
        }


class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[str, ClientConnection] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, client_id: str, device_name: str, ip: str) -> ClientConnection:
        """Accept new WebSocket connection and announce device."""
        await websocket.accept()
        conn = ClientConnection(websocket, client_id, device_name, ip)
        
        async with self._lock:
            self.active_connections[client_id] = conn

        logger.info(f"Client connected: {device_name} ({ip}) [ID: {client_id}] - Total: {len(self.active_connections)}")
        
        # Broadcast device connection to others
        await self.broadcast("device_connected", {
            "device": conn.to_dict(),
            "device_count": len(self.active_connections),
            "devices": self.get_connected_devices()
        }, exclude_client_id=client_id)
        
        return conn

    async def disconnect(self, client_id: str):
        """Handle client disconnection."""
        conn = None
        async with self._lock:
            if client_id in self.active_connections:
                conn = self.active_connections.pop(client_id)

        if conn:
            logger.info(f"Client disconnected: {conn.device_name} ({conn.ip}) [ID: {client_id}] - Remaining: {len(self.active_connections)}")
            await self.broadcast("device_disconnected", {
                "client_id": client_id,
                "device_name": conn.device_name,
                "device_count": len(self.active_connections),
                "devices": self.get_connected_devices()
            })

    async def update_device_name(self, client_id: str, new_name: str):
        """Update friendly device name for an active client."""
        async with self._lock:
            if client_id in self.active_connections:
                self.active_connections[client_id].device_name = new_name
                
        await self.broadcast("device_updated", {
            "client_id": client_id,
            "device_name": new_name,
            "devices": self.get_connected_devices()
        })

    def get_connected_devices(self) -> List[Dict[str, Any]]:
        """Return list of connected device descriptors."""
        return [conn.to_dict() for conn in self.active_connections.values()]

    def get_device_count(self) -> int:
        """Return count of currently connected devices."""
        return len(self.active_connections)

    async def broadcast(self, event_type: str, data: Any, exclude_client_id: Optional[str] = None):
        """Broadcast a JSON event message to all connected clients."""
        message = json.dumps({
            "type": event_type,
            "data": data
        })
        
        disconnected = []
        async with self._lock:
            connections = list(self.active_connections.values())

        for conn in connections:
            if exclude_client_id and conn.client_id == exclude_client_id:
                continue
            try:
                await conn.websocket.send_text(message)
            except Exception:
                disconnected.append(conn.client_id)

        # Clean up any dead connections found during broadcast
        for cid in disconnected:
            await self.disconnect(cid)


ws_manager = WebSocketManager()
