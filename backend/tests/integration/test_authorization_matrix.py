"""QA-05 — Test phân quyền tự động (ma trận vai trò / workspace / trạng thái đóng).

Bao phủ:
- Không có token -> 401 trên API Admin, API Chuyên viên.
- Chuyên viên (ANALYST) không gọi được bất kỳ API Admin nào -> 403.
- Chuyên viên A không đọc/ghi được workspace của chuyên viên B -> 403, và không thấy trong danh sách.
- Admin không thao tác thẩm định trong workspace (threads) -> 403.
- Workspace đã đóng (CLOSED) bị khóa với cả chuyên viên được phân công, và biến mất khỏi danh sách.
"""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import WorkspaceStatus
from tests.integration.test_w9_analyst_api import _login, _seed_two_workspaces

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(session: AsyncSession):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


def _admin_requests(app_id: uuid.UUID, user_id: uuid.UUID) -> list[tuple[str, str, dict]]:
    """Các API chỉ dành cho Admin: (method, url, kwargs)."""
    return [
        ("GET", "/api/v1/admin/users", {}),
        ("GET", f"/api/v1/admin/users/{user_id}", {}),
        ("POST", "/api/v1/admin/users", {"json": {}}),
        ("PATCH", f"/api/v1/admin/users/{user_id}", {"json": {"is_active": False}}),
        ("POST", f"/api/v1/admin/users/{user_id}/reset-password", {"json": {}}),
        ("DELETE", f"/api/v1/admin/users/{user_id}", {}),
        ("GET", "/api/v1/credit/applications", {}),
        ("GET", f"/api/v1/credit/applications/{app_id}", {}),
        ("POST", f"/api/v1/credit/applications/{app_id}/process", {"json": {}}),
        ("POST", f"/api/v1/credit/applications/{app_id}/retry", {}),
        ("POST", f"/api/v1/credit/applications/{app_id}/close", {}),
        ("POST", "/api/v1/credit/applications/sync-los", {}),
        ("PUT", f"/api/v1/credit/applications/{app_id}/assignment", {"json": {}}),
        ("DELETE", f"/api/v1/credit/applications/{app_id}/assignment", {}),
    ]


async def test_unauthenticated_requests_are_rejected(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    ws1 = env.ws_1.workspace_id

    urls = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/workspaces"),
        ("GET", f"/api/v1/workspaces/{ws1}"),
        ("GET", f"/api/v1/workspaces/{ws1}/documents"),
        ("POST", f"/api/v1/workspaces/{ws1}/threads"),
        ("GET", "/api/v1/admin/users"),
        ("GET", "/api/v1/credit/applications"),
    ]
    for method, url in urls:
        r = await client.request(method, url)
        assert r.status_code == 401, f"{method} {url} -> {r.status_code}"

    # Token rác cũng bị từ chối
    r = await client.get("/api/v1/workspaces", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


async def test_analyst_cannot_call_any_admin_api(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)

    for method, url, kwargs in _admin_requests(env.app_1.application_id, env.a2.user_id):
        r = await client.request(method, url, headers=h_a1, **kwargs)
        assert r.status_code == 403, f"Analyst gọi được {method} {url} -> {r.status_code} {r.text}"


async def test_analyst_a_cannot_access_workspace_of_analyst_b(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)
    ws1, ws2 = env.ws_1.workspace_id, env.ws_2.workspace_id

    # Danh sách chỉ chứa workspace của chính mình
    r_list_a1 = await client.get("/api/v1/workspaces", headers=h_a1)
    assert r_list_a1.status_code == 200, r_list_a1.text
    assert {w["workspace_id"] for w in r_list_a1.json()} == {str(ws1)}

    r_list_a2 = await client.get("/api/v1/workspaces", headers=h_a2)
    assert {w["workspace_id"] for w in r_list_a2.json()} == {str(ws2)}

    # a1 chạm vào workspace của a2 -> 403 trên mọi nhóm endpoint
    forbidden = [
        ("GET", f"/api/v1/workspaces/{ws2}", {}),
        ("GET", f"/api/v1/workspaces/{ws2}/documents", {}),
        ("GET", f"/api/v1/workspaces/{ws2}/documents/search", {"params": {"q": "x"}}),
        ("GET", f"/api/v1/workspaces/{ws2}/external-queries/context", {}),
        ("POST", f"/api/v1/workspaces/{ws2}/threads", {"json": {"title": "xâm nhập"}}),
    ]
    for method, url, kwargs in forbidden:
        r = await client.request(method, url, headers=h_a1, **kwargs)
        assert r.status_code == 403, f"a1 vào được {method} {url} -> {r.status_code} {r.text}"

    # Workspace của chính a1 vẫn truy cập bình thường (đối chứng, tránh test pass vì lỗi chung)
    assert (await client.get(f"/api/v1/workspaces/{ws1}", headers=h_a1)).status_code == 200
    assert (await client.get(f"/api/v1/workspaces/{ws1}/documents", headers=h_a1)).status_code == 200


async def test_admin_cannot_use_analyst_workspace_operations(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    h_adm = await _login(client, env.admin.username)
    ws1 = env.ws_1.workspace_id

    r = await client.post(f"/api/v1/workspaces/{ws1}/threads", json={"title": "admin"}, headers=h_adm)
    assert r.status_code == 403, r.text


async def test_closed_workspace_is_locked_for_assigned_analyst(client: httpx.AsyncClient, session: AsyncSession):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    ws1 = env.ws_1.workspace_id

    # Trước khi đóng: truy cập được
    assert (await client.get(f"/api/v1/workspaces/{ws1}", headers=h_a1)).status_code == 200
    r_thread = await client.post(f"/api/v1/workspaces/{ws1}/threads", json={"title": "trước khi đóng"}, headers=h_a1)
    assert r_thread.status_code == 201, r_thread.text
    tid = r_thread.json()["thread_id"]

    # Đóng workspace (mô phỏng Admin đóng hồ sơ vay)
    env.ws_1.status = WorkspaceStatus.CLOSED
    session.add(env.ws_1)
    await session.commit()

    # Sau khi đóng: chuyên viên được phân công cũng bị khóa
    locked = [
        ("GET", f"/api/v1/workspaces/{ws1}", {}),
        ("GET", f"/api/v1/workspaces/{ws1}/documents", {}),
        ("POST", f"/api/v1/workspaces/{ws1}/threads", {"json": {"title": "sau khi đóng"}}),
        ("PATCH", f"/api/v1/workspaces/{ws1}/threads/{tid}", {"json": {"title": "sửa sau khi đóng"}}),
    ]
    for method, url, kwargs in locked:
        r = await client.request(method, url, headers=h_a1, **kwargs)
        assert r.status_code == 403, f"Workspace đóng vẫn truy cập được: {method} {url} -> {r.status_code}"

    # Và không còn xuất hiện trong danh sách
    r_list = await client.get("/api/v1/workspaces", headers=h_a1)
    assert r_list.status_code == 200
    assert str(ws1) not in {w["workspace_id"] for w in r_list.json()}
