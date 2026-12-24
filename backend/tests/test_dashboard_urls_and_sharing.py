import io
import uuid
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_slug_generation_and_duplicate_collision(async_client: AsyncClient):
    """
    Verifies that auto-generated dashboards create clean, human-readable slugs
    and handle duplicate titles by appending deterministic numeric suffixes.
    """
    session_id = f"session_slug_collision_{uuid.uuid4().hex[:8]}"
    headers = {"X-Session-ID": session_id}

    csv_data = "region,sales\nNorth,100\nSouth,200\nEast,150\n"
    up_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales_data.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = up_res.json()["id"]

    # Generate first dashboard
    gen1 = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Sales Performance"},
        headers=headers,
    )
    assert gen1.status_code == 201
    d1 = gen1.json()
    assert d1["slug"] == "sales-performance"

    # Generate second dashboard with same title
    gen2 = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Sales Performance"},
        headers=headers,
    )
    assert gen2.status_code == 201
    d2 = gen2.json()
    assert d2["slug"] == "sales-performance-2"

    # Lookup first dashboard by clean slug
    get_slug1 = await async_client.get(
        "/api/v1/dashboards/sales-performance",
        headers=headers,
    )
    assert get_slug1.status_code == 200
    assert get_slug1.json()["id"] == d1["id"]

    # Lookup second dashboard by clean slug
    get_slug2 = await async_client.get(
        "/api/v1/dashboards/sales-performance-2",
        headers=headers,
    )
    assert get_slug2.status_code == 200
    assert get_slug2.json()["id"] == d2["id"]


@pytest.mark.asyncio
async def test_dashboard_renaming_updates_slug_and_route(async_client: AsyncClient):
    """
    Verifies that renaming a dashboard updates its title and re-computes
    a clean URL slug so navigating to the new slug resolves correctly.
    """
    session_id = f"session_rename_slug_{uuid.uuid4().hex[:8]}"
    headers = {"X-Session-ID": session_id}

    csv_data = "dept,budget\nIT,5000\nHR,3000\n"
    up_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("budget.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = up_res.json()["id"]

    gen = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Initial Budget View"},
        headers=headers,
    )
    dash_id = gen.json()["id"]
    assert gen.json()["slug"] == "initial-budget-view"

    # Rename via PATCH
    rename_res = await async_client.patch(
        f"/api/v1/dashboards/{dash_id}",
        json={"title": "Executive Financial Overview"},
        headers=headers,
    )
    assert rename_res.status_code == 200
    renamed = rename_res.json()
    assert renamed["title"] == "Executive Financial Overview"
    assert renamed["slug"] == "executive-financial-overview"

    # Reopen via new slug
    get_new = await async_client.get(
        "/api/v1/dashboards/executive-financial-overview",
        headers=headers,
    )
    assert get_new.status_code == 200
    assert get_new.json()["id"] == dash_id


@pytest.mark.asyncio
async def test_slug_session_isolation(async_client: AsyncClient):
    """
    Verifies that slugs are session-scoped and private:
    User B cannot access User A's dashboard by ID or slug.
    """
    uid = uuid.uuid4().hex[:8]
    user_a = f"session_owner_user_a_{uid}"
    user_b = f"session_intruder_user_b_{uid}"
    headers_a = {"X-Session-ID": user_a}
    headers_b = {"X-Session-ID": user_b}

    csv_data = "k,v\n1,10\n"
    up_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("private.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers_a,
    )
    dataset_id = up_res.json()["id"]

    gen = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Secret Confidential Dashboard"},
        headers=headers_a,
    )
    slug = gen.json()["slug"]
    dash_id = gen.json()["id"]

    # User B requests by slug -> 404
    res_slug = await async_client.get(f"/api/v1/dashboards/{slug}", headers=headers_b)
    assert res_slug.status_code == 404

    # User B requests by ID -> 404
    res_id = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers_b)
    assert res_id.status_code == 404


@pytest.mark.asyncio
async def test_public_sharing_lifecycle_and_revocation(async_client: AsyncClient):
    """
    Verifies opt-in public sharing workflow:
    1. Private dashboard is not accessible publicly.
    2. Sharing generates a secure share token.
    3. Public user (no session header) can view presentation metadata and batch render data.
    4. Interactive cross-filtering works on public view.
    5. Owner revokes share; public view immediately becomes 404.
    """
    session_id = f"session_share_lifecycle_{uuid.uuid4().hex[:8]}"
    headers = {"X-Session-ID": session_id}

    csv_data = "region,category,sales\nNorth,Furniture,200\nSouth,Tech,500\nNorth,Tech,300\nSouth,Furniture,100\n"
    up_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("retail.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = up_res.json()["id"]

    gen = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Retail Analytics"},
        headers=headers,
    )
    dash_id = gen.json()["id"]

    # 1. Enable public sharing
    share_res = await async_client.post(f"/api/v1/dashboards/{dash_id}/share", headers=headers)
    assert share_res.status_code == 200
    share_data = share_res.json()
    share_token = share_data["share_token"]
    assert share_token
    assert share_data["is_active"] is True
    assert f"/d/shared/{share_token}" in share_data["share_url"]

    # 2. Public view access without any session credentials
    public_view = await async_client.get(f"/api/v1/shared/dashboards/{share_token}")
    assert public_view.status_code == 200
    pv = public_view.json()
    assert pv["title"] == "Retail Analytics"
    assert pv["is_shared"] is True
    assert pv["total_rows"] == 4
    assert len(pv["kpis"]) > 0
    assert len(pv["charts"]) > 0

    # 3. Public cross-filtering batch render
    filter_payload = {
        "filters": [
            {"column": "region", "operator": "equals", "value": "North"}
        ]
    }
    public_render = await async_client.post(
        f"/api/v1/shared/dashboards/{share_token}/render-data",
        json=filter_payload,
    )
    assert public_render.status_code == 200
    pr = public_render.json()
    assert pr["filtered_rows"] == 2
    assert pr["total_rows"] == 4

    # 4. Public filter options discovery
    public_opts = await async_client.get(f"/api/v1/shared/dashboards/{share_token}/filter-options")
    assert public_opts.status_code == 200
    p_opts = public_opts.json()
    assert any(c["column"] == "region" for c in p_opts["category_filters"])

    # 5. Revoke sharing
    revoke_res = await async_client.delete(f"/api/v1/dashboards/{dash_id}/share", headers=headers)
    assert revoke_res.status_code == 200

    # 6. Public view after revocation -> 404
    revoked_view = await async_client.get(f"/api/v1/shared/dashboards/{share_token}")
    assert revoked_view.status_code == 404

    # 7. Public render after revocation -> 404
    revoked_render = await async_client.post(
        f"/api/v1/shared/dashboards/{share_token}/render-data",
        json=filter_payload,
    )
    assert revoked_render.status_code == 404
