"""
WebSocket real-time synchronization tests for LANShare.
"""
import pytest
from fastapi.testclient import TestClient

from server.app import app
from server.database import init_db
from server.config import ensure_directories

client = TestClient(app)


def test_websocket_connect_and_handshake():
    """Test connecting to WebSocket endpoint and receiving initial state."""
    ensure_directories()
    init_db()

    with client.websocket_connect("/ws?client_id=test_client_1&device_name=Test-Device") as ws:
        # Initial message on connection
        data = ws.receive_json()
        assert data["type"] == "connection_established"
        assert data["data"]["client_id"] == "test_client_1"
        assert data["data"]["device_name"] == "Test-Device"
        assert "lan_info" in data["data"]

        # Ping pong
        ws.send_json({"type": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"


def test_websocket_broadcast_on_text_create():
    """Test that creating a text via REST broadcasts to connected WebSocket clients."""
    ensure_directories()
    init_db()

    with client.websocket_connect("/ws?client_id=listener_client&device_name=Listener") as ws:
        _ = ws.receive_json()  # Consume connection_established

        # Create text from another client
        client.post("/api/texts", json={
            "title": "Broadcast Test",
            "content": "Real-time sync payload",
            "client_id": "sender_client"
        })

        # Listener receives event
        event = ws.receive_json()
        assert event["type"] == "text_created"
        assert event["data"]["title"] == "Broadcast Test"
        assert event["data"]["content"] == "Real-time sync payload"
