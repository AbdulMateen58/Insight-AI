import io
import json
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_filter_options_discovery(async_client: AsyncClient):
    """
    Verifies that GET /dashboards/{id}/filter-options discovers candidate date,
    category, and numeric filter dimensions with min/max and sample bounds.
    """
    session_id = "session_phase_d_01"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "order_id,date,region,category,sales,profit,units\n"
        "101,2024-01-15,North,Technology,1000,200,10\n"
        "102,2024-02-20,South,Furniture,1500,150,15\n"
        "103,2024-03-10,North,Technology,2000,400,20\n"
        "104,2024-04-05,East,Office,500,50,5\n"
        "105,2024-05-12,South,Furniture,2500,300,25\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("ecommerce.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["id"]

    # Generate dashboard
    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    assert gen_res.status_code == 201
    dash_id = gen_res.json()["id"]

    # Discover filter options
    opts_res = await async_client.get(f"/api/v1/dashboards/{dash_id}/filter-options", headers=headers)
    assert opts_res.status_code == 200
    opts = opts_res.json()

    # Check Date filter
    date_cols = [d["column"] for d in opts["date_filters"]]
    assert "date" in date_cols

    # Check Categorical filters (region, category)
    cat_cols = [c["column"] for c in opts["category_filters"]]
    assert "region" in cat_cols
    assert "category" in cat_cols
    region_opt = next(c for c in opts["category_filters"] if c["column"] == "region")
    assert "North" in region_opt["sample_values"]
    assert "South" in region_opt["sample_values"]

    # Check Numeric filters (sales, profit, units)
    num_cols = [n["column"] for n in opts["numeric_filters"]]
    assert "sales" in num_cols
    assert "profit" in num_cols
    assert "units" in num_cols


@pytest.mark.asyncio
async def test_cross_filtering_atomic_rerender_and_empty_state(async_client: AsyncClient):
    """
    Verifies that applying single and combined filters re-calculates all KPIs and charts,
    and that impossible filter combinations produce a graceful empty state (0 rows).
    """
    session_id = "session_phase_d_02"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "region,category,sales\n"
        "North,Electronics,100\n"
        "North,Office,200\n"
        "South,Electronics,300\n"
        "South,Office,400\n"
        "East,Furniture,500\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales_filter.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    dash_id = gen_res.json()["id"]

    # 1. Apply category filter: region = 'North'
    filter_req = {
        "filters": [
            {"column": "region", "operator": "equals", "value": "North"}
        ]
    }
    render_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json=filter_req,
        headers=headers,
    )
    assert render_res.status_code == 200
    data = render_res.json()
    assert data["total_rows"] == 5
    assert data["filtered_rows"] == 2

    # KPI should only sum North (100 + 200 = 300)
    sales_kpi = next(k for k in data["kpis"] if k["metric_column"] == "sales")
    assert sales_kpi["value"] == 300.0

    # 2. Combined filter: region = 'North' AND category = 'Office' -> 1 row (sales = 200)
    comb_req = {
        "filters": [
            {"column": "region", "operator": "equals", "value": "North"},
            {"column": "category", "operator": "equals", "value": "Office"},
        ]
    }
    comb_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json=comb_req,
        headers=headers,
    )
    comb_data = comb_res.json()
    assert comb_data["filtered_rows"] == 1
    comb_kpi = next(k for k in comb_data["kpis"] if k["metric_column"] == "sales")
    assert comb_kpi["value"] == 200.0

    # 3. Impossible filter combination: region = 'North' AND category = 'Furniture' -> 0 rows
    empty_req = {
        "filters": [
            {"column": "region", "operator": "equals", "value": "North"},
            {"column": "category", "operator": "equals", "value": "Furniture"},
        ]
    }
    empty_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json=empty_req,
        headers=headers,
    )
    assert empty_res.status_code == 200
    empty_data = empty_res.json()
    assert empty_data["filtered_rows"] == 0
    # KPIs handle 0 gracefully
    empty_kpi = next(k for k in empty_data["kpis"] if k["metric_column"] == "sales")
    assert empty_kpi["value"] == 0.0
    # Charts returned without 500 crash
    for c_id, c_payload in empty_data["charts"].items():
        if "rows" in c_payload:
            assert len(c_payload["rows"]) == 0
        elif "series" in c_payload:
            assert len(c_payload["series"]) == 0


@pytest.mark.asyncio
async def test_chartboard_nl_interpretation_and_validation(async_client: AsyncClient):
    """
    Tests natural language interpretation into structured mutation operations,
    including validation, compatibility checking, and alternative suggestions.
    """
    session_id = "session_phase_d_03"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "date,product,sales,profit,units\n"
        "2024-01-01,Alpha,100,20,5\n"
        "2024-02-01,Beta,200,40,10\n"
        "2024-03-01,Gamma,300,60,15\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("products.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    dash = gen_res.json()
    dash_id = dash["id"]

    # Test 1: Change chart title
    title_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Change the title to Quarterly Revenue Growth"},
        headers=headers,
    )
    assert title_res.status_code == 200
    op = title_res.json()["operation"]
    assert op["operation_type"] == "change_title"
    assert op["is_valid"] is True
    assert op["proposed_changes"]["title"] == "Quarterly Revenue Growth"

    # Test 2: Sort highest to lowest
    sort_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Sort categories from highest to lowest"},
        headers=headers,
    )
    assert sort_res.status_code == 200
    sort_op = sort_res.json()["operation"]
    assert sort_op["operation_type"] == "sort"
    assert sort_op["proposed_changes"]["sort_order"] == "desc"

    # Test 3: Valid 3D Scatter (sales, profit, units -> 3 numeric columns exist)
    d3_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Use a 3D scatter plot with sales, profit, and units"},
        headers=headers,
    )
    assert d3_res.status_code == 200
    d3_op = d3_res.json()["operation"]
    assert d3_op["operation_type"] == "enable_3d"
    assert d3_op["is_valid"] is True
    assert d3_op["proposed_changes"]["chart_type"] == "scatter3d"
    assert d3_op["proposed_changes"]["x_column"] == "sales"
    assert d3_op["proposed_changes"]["y_column"] == "profit"
    assert d3_op["proposed_changes"]["z_column"] == "units"

    # Test 4: Unknown / Ambiguous request
    unknown_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Make it look like a rainbow flying into space"},
        headers=headers,
    )
    assert unknown_res.status_code == 200
    un_op = unknown_res.json()["operation"]
    assert un_op["is_valid"] is False
    assert un_op["operation_type"] == "unknown"
    assert "Supported actions" in un_op["validation_error"]


@pytest.mark.asyncio
async def test_chartboard_apply_and_undo_lifecycle(async_client: AsyncClient):
    """
    Verifies that applying an operation updates dashboard configuration and data,
    and undoing reverts to the previous snapshot state cleanly.
    """
    session_id = "session_phase_d_04"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "region,sales,profit,units\n"
        "North,500,100,50\n"
        "South,300,60,30\n"
        "East,200,40,20\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("stores.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    dash = gen_res.json()
    dash_id = dash["id"]
    first_chart = dash["charts"][0]
    initial_title = first_chart["title"]

    # 1. Interpret title rename
    interp_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Change title to Executive Store Breakdown", "target_chart_id": first_chart["id"]},
        headers=headers,
    )
    operation = interp_res.json()["operation"]

    # 2. Apply operation
    apply_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/apply",
        json={"operation": operation},
        headers=headers,
    )
    assert apply_res.status_code == 200
    updated_dash = apply_res.json()
    target_in_dash = next(c for c in updated_dash["charts"] if c["id"] == first_chart["id"])
    assert target_in_dash["title"] == "Executive Store Breakdown"

    # 3. Reload dashboard from GET -> changes persist
    get_res = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers)
    assert get_res.status_code == 200
    persisted = get_res.json()
    persisted_chart = next(c for c in persisted["charts"] if c["id"] == first_chart["id"])
    assert persisted_chart["title"] == "Executive Store Breakdown"

    # 4. Undo operation -> reverts to initial title
    undo_res = await async_client.post(f"/api/v1/dashboards/{dash_id}/undo", headers=headers)
    assert undo_res.status_code == 200
    undo_data = undo_res.json()
    assert undo_data["success"] is True
    restored_chart = next(c for c in undo_data["restored_dashboard"]["charts"] if c["id"] == first_chart["id"])
    assert restored_chart["title"] == initial_title

    # 5. Subsequent GET confirms title was rolled back
    get_after_undo = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers)
    assert get_after_undo.json()["charts"][0]["title"] == initial_title


@pytest.mark.asyncio
async def test_3d_scatter_incompatible_dataset_rejection(async_client: AsyncClient):
    """
    Verifies that requesting a 3D scatter plot on a dataset with fewer than 3 numeric
    columns is safely rejected with a clear explanation and 2D alternative suggestion.
    """
    session_id = "session_phase_d_05"
    headers = {"X-Session-ID": session_id}

    # Only 1 numeric column (sales) and 1 categorical (customer)
    csv_data = (
        "customer,sales\n"
        "Alice,100\n"
        "Bob,200\n"
        "Charlie,300\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("one_num.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    dash_id = gen_res.json()["id"]

    # Request 3D scatter
    d3_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Use a 3D scatter plot"},
        headers=headers,
    )
    assert d3_res.status_code == 200
    op = d3_res.json()["operation"]
    assert op["is_valid"] is False
    assert op["operation_type"] == "enable_3d"
    assert "requires at least 3 numeric dimensions" in op["validation_error"]
    assert "bar or line chart" in op["alternative_suggestion"]


@pytest.mark.asyncio
async def test_chartboard_session_isolation(async_client: AsyncClient):
    """
    Verifies strict session isolation: Session B cannot inspect filter options,
    execute chartboard edits, or undo actions on Session A's dashboard.
    """
    session_a = "session_phase_d_user_a"
    session_b = "session_phase_d_user_b"
    headers_a = {"X-Session-ID": session_a}
    headers_b = {"X-Session-ID": session_b}

    csv_data = "col_x,col_y\n1,10\n2,20\n"
    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("iso.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers_a,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers_a,
    )
    dash_id = gen_res.json()["id"]

    # User B attempts to read filter options -> 404
    f_b = await async_client.get(f"/api/v1/dashboards/{dash_id}/filter-options", headers=headers_b)
    assert f_b.status_code == 404

    # User B attempts to interpret chartboard -> 404
    interp_b = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json={"instruction": "Sort descending"},
        headers=headers_b,
    )
    assert interp_b.status_code == 404

    # User B attempts undo -> 404
    undo_b = await async_client.post(f"/api/v1/dashboards/{dash_id}/undo", headers=headers_b)
    assert undo_b.status_code == 404

