import io
import json
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_auto_generate_dashboard_with_rich_dataset(async_client: AsyncClient):
    """
    Tests automatic dashboard generation on a rich dataset containing dates,
    categories, and multiple numeric metrics. Verifies KPI calculation, period delta,
    and complementary chart pairing.
    """
    session_id = "session_dash_test_01"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "order_id,date,region,category,sales,profit\n"
        "101,2024-01-15,North,Technology,1000,200\n"
        "102,2024-02-20,South,Furniture,1500,150\n"
        "103,2024-03-10,North,Technology,2000,400\n"
        "104,2024-04-05,East,Office,500,50\n"
        "105,2024-05-12,South,Furniture,2500,300\n"
        "106,2024-06-18,North,Office,800,80\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("sales_rich.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["id"]

    # Generate dashboard
    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Sales Performance Executive Overview"},
        headers=headers,
    )
    assert gen_res.status_code == 201
    dash = gen_res.json()

    assert dash["id"].startswith("dash_")
    assert dash["title"] == "Sales Performance Executive Overview"
    assert dash["dataset_id"] == dataset_id
    assert dash["session_id"] == session_id

    # Verify KPIs
    kpis = dash["kpis"]
    assert len(kpis) >= 3
    labels = [k["label"] for k in kpis]
    assert any("Sales" in l for l in labels)
    assert any("Profit" in l for l in labels)

    # Verify Total Sales math: 1000+1500+2000+500+2500+800 = 8300
    sales_kpi = next(k for k in kpis if "Sales" in k["label"])
    assert sales_kpi["value"] == 8300.0
    assert "$8.30k" in sales_kpi["formatted_value"] or "$8,300" in sales_kpi["formatted_value"]
    # Verify period comparison was computed
    assert sales_kpi["comparison"] is not None
    assert sales_kpi["comparison"]["period_column"] == "date"

    # Verify Charts
    charts = dash["charts"]
    assert len(charts) >= 4
    chart_types = [c["chart_type"] for c in charts]

    # Time series line chart exists because date column exists
    assert "line" in chart_types
    line_chart = next(c for c in charts if c["chart_type"] == "line")
    assert line_chart["x_column"] == "date"
    assert line_chart["chart_data"] is not None

    # Category breakdown bar chart exists
    assert "bar" in chart_types

    # Pie/Donut chart exists because Region or Category has <= 6 values
    assert "pie" in chart_types
    pie_chart = next(c for c in charts if c["chart_type"] == "pie")
    assert pie_chart["x_column"] in ("region", "category")

    # Scatter plot exists because 2 continuous numeric metrics exist (sales, profit)
    assert "scatter" in chart_types
    scatter_chart = next(c for c in charts if c["chart_type"] == "scatter")
    assert scatter_chart["x_column"] in ("sales", "profit")
    assert scatter_chart["y_column"] in ("sales", "profit")

    # Grid layout coordinates are valid
    for c in charts:
        assert 0 <= c["grid_position"]["x"] <= 11
        assert c["grid_position"]["w"] >= 1


@pytest.mark.asyncio
async def test_auto_generate_dataset_without_dates(async_client: AsyncClient):
    """
    Verifies that when a dataset has no date column, the engine safely omits
    time-series line charts and does not attempt invalid date truncations.
    """
    session_id = "session_dash_test_02"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "item,category,price,quantity\n"
        "Widget A,Hardware,25.50,100\n"
        "Widget B,Hardware,40.00,50\n"
        "Gadget X,Electronics,120.00,30\n"
        "Gadget Y,Electronics,85.00,60\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("inventory.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    assert gen_res.status_code == 201
    dash = gen_res.json()

    chart_types = [c["chart_type"] for c in dash["charts"]]
    # Line chart must NOT be generated without a date column
    assert "line" not in chart_types
    # Bar chart and scatter must be present
    assert "bar" in chart_types
    assert "scatter" in chart_types


@pytest.mark.asyncio
async def test_auto_generate_dataset_without_numeric_columns(async_client: AsyncClient):
    """
    Verifies that a purely categorical dataset generates meaningful entity count KPIs
    and frequency charts without crashing on numeric aggregations.
    """
    session_id = "session_dash_test_03"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "department,status,priority\n"
        "Engineering,Active,High\n"
        "Marketing,Active,Medium\n"
        "Sales,Pending,Low\n"
        "Engineering,Active,Low\n"
        "Sales,Active,High\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("projects.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    assert gen_res.status_code == 201
    dash = gen_res.json()

    # KPI should capture count
    assert len(dash["kpis"]) >= 1
    assert dash["kpis"][0]["value"] == 5.0

    # Scatter and histogram must NOT be generated
    chart_types = [c["chart_type"] for c in dash["charts"]]
    assert "scatter" not in chart_types
    assert "histogram" not in chart_types

    # Bar/Pie charts for categories should be present
    assert "bar" in chart_types or "pie" in chart_types


@pytest.mark.asyncio
async def test_dashboard_persistence_crud_and_isolation(async_client: AsyncClient):
    """
    Verifies full persistence cycle (generate -> get -> list -> update -> delete)
    and verifies strict cross-session isolation.
    """
    session_a = "session_dash_user_a"
    session_b = "session_dash_user_b"
    headers_a = {"X-Session-ID": session_a}
    headers_b = {"X-Session-ID": session_b}

    csv_data = "a,b\n1,10\n2,20\n3,30\n"
    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("simple.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers_a,
    )
    dataset_id = upload_res.json()["id"]

    # Session A generates dashboard
    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers_a,
    )
    dash_id = gen_res.json()["id"]

    # Session A lists dashboards -> 1 dashboard found
    list_res = await async_client.get("/api/v1/dashboards", headers=headers_a)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["dashboards"][0]["id"] == dash_id

    # Session B lists dashboards -> 0 dashboards found (session isolation)
    list_b_res = await async_client.get("/api/v1/dashboards", headers=headers_b)
    assert list_b_res.status_code == 200
    assert list_b_res.json()["total"] == 0

    # Session B attempts to read Session A's dashboard -> 404 Not Found
    get_b_res = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers_b)
    assert get_b_res.status_code == 404

    # Session A updates dashboard title
    update_res = await async_client.put(
        f"/api/v1/dashboards/{dash_id}",
        json={"title": "Updated Custom Title"},
        headers=headers_a,
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "Updated Custom Title"

    # Session A deletes dashboard
    del_res = await async_client.delete(f"/api/v1/dashboards/{dash_id}", headers=headers_a)
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Subsequent GET returns 404
    get_after_del = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers_a)
    assert get_after_del.status_code == 404


@pytest.mark.asyncio
async def test_dashboard_render_data_batch(async_client: AsyncClient):
    """
    Verifies that POST /dashboards/{id}/render-data executes atomic batch rendering
    and recalculates all KPIs and charts consistently.
    """
    session_id = "session_dash_render_01"
    headers = {"X-Session-ID": session_id}

    csv_data = (
        "region,sales\n"
        "North,100\n"
        "North,200\n"
        "South,300\n"
        "South,400\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("regions.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        headers=headers,
    )
    dash_id = gen_res.json()["id"]

    # Call render-data batch
    render_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json={"filters": []},
        headers=headers,
    )
    assert render_res.status_code == 200
    data = render_res.json()

    assert data["dashboard_id"] == dash_id
    assert data["total_rows"] == 4
    assert data["filtered_rows"] == 4
    assert len(data["kpis"]) >= 1
    # Total sales = 1000
    sales_kpi = next(k for k in data["kpis"] if "sales" in k["metric_column"].lower())
    assert sales_kpi["value"] == 1000.0
    assert len(data["charts"]) >= 1

