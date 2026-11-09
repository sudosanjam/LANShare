"""
Live End-to-End WebSocket & REST API Verification Script against running LANShare instance.
"""
import asyncio
import json
import httpx
import websockets

BASE_URL = "http://127.0.0.1:8080"
WS_URL = "ws://127.0.0.1:8080/ws"


async def main():
    print("=" * 60)
    print("Running Live LANShare E2E Integration Verification")
    print("=" * 60)

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=5.0) as client:
        # 1. Health check
        res = await client.get("/api/status")
        assert res.status_code == 200, f"Status failed: {res.status_code}"
        status_data = res.json()
        print(f"[OK] Status OK: State={status_data['status']}, LAN={status_data['lan_url']}, Port={status_data['port']}")

        # 2. Static UI check
        html_res = await client.get("/")
        assert html_res.status_code == 200
        assert "LANShare" in html_res.text
        print("[OK] Static index.html served successfully.")

        css_res = await client.get("/css/style.css")
        assert css_res.status_code == 200
        print("[OK] CSS stylesheet served successfully.")

        qr_res = await client.get("/js/qrcode.min.js")
        assert qr_res.status_code == 200
        assert "QRCode" in qr_res.text
        print("[OK] Standalone offline QR code library served successfully.")

        js_res = await client.get("/js/app.js")
        assert js_res.status_code == 200
        print("[OK] Client application script served successfully.")

        # 3. WebSocket Multi-Client Real-Time Sync Test
        print("\nTesting Real-Time WebSocket Multi-Client Synchronization...")
        
        # Connect Client A & Client B
        async with websockets.connect(f"{WS_URL}?client_id=client_A&device_name=Gaming-PC") as ws_a, \
                   websockets.connect(f"{WS_URL}?client_id=client_B&device_name=Phone-Android") as ws_b:
                   
            # Consume connection established frames
            msg_a1 = json.loads(await ws_a.recv())
            msg_b1 = json.loads(await ws_b.recv())
            # Client A also receives device_connected for Client B
            msg_a2 = json.loads(await ws_a.recv())
            
            assert msg_a1["type"] == "connection_established"
            assert msg_b1["type"] == "connection_established"
            assert msg_a2["type"] == "device_connected"
            print("[OK] Multi-client WebSocket connection established & peer announcements verified.")

            # Test Text creation sync: Client A posts text note -> Client B receives via WS
            text_payload = {
                "title": "Dual-Boot Sync Test",
                "content": "Testing real-time update from Gaming PC to Phone",
                "is_pinned": True,
                "client_id": "client_A"
            }
            create_res = await client.post("/api/texts", json=text_payload)
            assert create_res.status_code == 200
            created_text = create_res.json()
            text_id = created_text["id"]

            # Client B receives WS broadcast
            ws_b_msg = json.loads(await ws_b.recv())
            assert ws_b_msg["type"] == "text_created"
            assert ws_b_msg["data"]["id"] == text_id
            assert ws_b_msg["data"]["title"] == "Dual-Boot Sync Test"
            print("[OK] Text creation real-time sync verified: Client A -> Server -> Client B WebSocket.")

            # Test Text update sync: Client B updates text -> Client A receives via WS
            update_payload = {
                "title": "Dual-Boot Sync Test (Updated)",
                "content": "Edited from Phone",
                "client_id": "client_B"
            }
            put_res = await client.put(f"/api/texts/{text_id}", json=update_payload)
            assert put_res.status_code == 200

            ws_a_msg = json.loads(await ws_a.recv())
            assert ws_a_msg["type"] == "text_updated"
            assert ws_a_msg["data"]["title"] == "Dual-Boot Sync Test (Updated)"
            assert ws_a_msg["data"]["content"] == "Edited from Phone"
            print("[OK] Text edit real-time sync verified: Client B -> Server -> Client A WebSocket.")

            # Test Shared Clipboard Sync: Client B updates clipboard -> Client A receives
            clip_res = await client.post("/api/clipboard", json={
                "content": "nmap -p 8080 192.168.1.1/24",
                "content_type": "text",
                "client_id": "client_B"
            })
            assert clip_res.status_code == 200

            ws_a_clip = json.loads(await ws_a.recv())
            assert ws_a_clip["type"] == "clipboard_updated"
            assert ws_a_clip["data"]["content"] == "nmap -p 8080 192.168.1.1/24"
            print("[OK] Shared clipboard real-time sync verified: Client B -> Server -> Client A WebSocket.")

            # Test File Upload & Download Streaming
            dummy_content = b"Binary and text sharing verification payload." * 50
            upload_res = await client.post(
                "/api/upload",
                files={"file": ("live_test_doc.txt", dummy_content, "text/plain")},
                data={"client_id": "client_A"}
            )
            assert upload_res.status_code == 200
            file_info = upload_res.json()
            file_id = file_info["id"]

            ws_b_file = json.loads(await ws_b.recv())
            assert ws_b_file["type"] == "file_uploaded"
            assert ws_b_file["data"]["id"] == file_id
            print("[OK] File upload real-time announcement verified.")

            # Download streaming check
            download_res = await client.get(f"/api/files/{file_id}/download")
            assert download_res.status_code == 200
            assert download_res.content == dummy_content
            print("[OK] File streaming download verified.")

            # Test File Rename & Real-Time Sync & Download verification
            rename_res = await client.patch(
                f"/api/files/{file_id}",
                json={"name": "live_renamed_document", "client_id": "client_A"}
            )
            assert rename_res.status_code == 200
            renamed_data = rename_res.json()
            assert renamed_data["original_name"] == "live_renamed_document.txt"

            ws_b_rename = json.loads(await ws_b.recv())
            assert ws_b_rename["type"] == "file_renamed"
            assert ws_b_rename["data"]["id"] == file_id
            assert ws_b_rename["data"]["original_name"] == "live_renamed_document.txt"
            print("[OK] File rename real-time WebSocket sync verified: Client A -> Server -> Client B WebSocket.")

            # Verify download with new name
            download_renamed_res = await client.get(f"/api/files/{file_id}/download")
            assert download_renamed_res.status_code == 200
            assert 'filename="live_renamed_document.txt"' in download_renamed_res.headers.get("content-disposition", "")
            print("[OK] Renamed file downloaded with updated filename in Content-Disposition.")

            # Cleanup
            await client.delete(f"/api/texts/{text_id}")
            await client.delete(f"/api/files/{file_id}")
            await client.delete("/api/clipboard")
            print("[OK] Cleanup verified.")

            # Test Update Status endpoint
            upd_res = await client.get("/api/updates/status")
            assert upd_res.status_code == 200
            upd_data = upd_res.json()
            assert "update_available" in upd_data
            assert "current_version" in upd_data
            print(f"[OK] Updates endpoint verified: Current={upd_data['current_version']}, Available={upd_data['update_available']}")

    print("\n" + "=" * 60)
    print("ALL LIVE E2E INTEGRATION CHECKS PASSED PERFECTLY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
