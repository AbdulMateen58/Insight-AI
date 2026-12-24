import io
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.fixture
def session_headers():
    return {"X-Session-ID": "test_viz_session_12345"}


@pytest.fixture
def other_session_headers():
    return {"X-Session-ID": "test_viz_other_99999"}


@pytest.fixture
def test_dataset_csv():
    """
    CSV fixture containing:
    - date (temporal)
    - region (low cardinality categorical: North, South, East = 3)
    - high_cat (high cardinality categorical: 12 distinct values)
    - sales (numeric continuous)
    - profit (numeric continuous)
    """
    rows = [
        "date,region,high_cat,sales,profit",
        "2023-01-01,North,cat_01,100,20",
        "2023-01-02,North,cat_02,150,30",
        "2023-01-03,South,cat_03,200,45",
        "2023-01-04,South,cat_04,180,40",
        "2023-01-05,East,cat_05,220,55",
        "2023-01-06,East,cat_06,250,60",
        "2023-01-07,North,cat_07,130,25",
        "2023-01-08,South,cat_08,210,50",
        "2023-01-09,East,cat_09,300,70",
        "2023-01-10,North,cat_10,110,22",
        "2023-01-11,South,cat_11,190,42",
        "2023-01-12,East,cat_12,280,65",
    ]
    return "\n".join(rows)


@pytest.mark.asyncio
async def test_chart_recommendations(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Ingest dataset
        files = {"file": ("viz_data.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        assert up_resp.status_code == 201
        dataset_id = up_resp.json()["id"]

        # Request recommendations
        rec_resp = await client.get(f"/api/v1/datasets/{dataset_id}/charts/recommendations", headers=session_headers)
        assert rec_resp.status_code == 200
        recs = rec_resp.json()["recommendations"]

        assert len(recs) >= 3
        # Should recommend line, bar, scatter, heatmap, etc.
        chart_types = [r["chart_type"] for r in recs]
        assert "line" in chart_types or "bar" in chart_types
        assert all("rationale" in r and len(r["rationale"]) > 10 for r in recs)
        assert all(0.0 <= r["score"] <= 1.0 for r in recs)


@pytest.mark.asyncio
async def test_bar_chart_aggregated(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_bar.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # Bar chart: Total sales by region
        payload = {
            "chart_type": "bar",
            "x_column": "region",
            "y_column": "sales",
            "aggregation": "sum",
        }
        resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=payload)
        assert resp.status_code == 200
        data = resp.json()

        assert data["chart_type"] == "bar"
        assert len(data["series"]) == 1
        series = data["series"][0]
        assert len(series["x"]) == 3  # North, South, East
        assert sum(series["y"]) == (100+150+200+180+220+250+130+210+300+110+190+280)


@pytest.mark.asyncio
async def test_line_chart_with_grouping(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_line.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # Grouped line chart
        payload = {
            "chart_type": "line",
            "x_column": "date",
            "y_column": "sales",
            "group_column": "region",
            "aggregation": "none",
        }
        resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=payload)
        assert resp.status_code == 200
        data = resp.json()

        assert data["chart_type"] == "line"
        assert len(data["series"]) == 3  # North, South, East
        series_names = [s["name"] for s in data["series"]]
        assert "North" in series_names


@pytest.mark.asyncio
async def test_scatter_chart(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_scatter.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        payload = {
            "chart_type": "scatter",
            "x_column": "sales",
            "y_column": "profit",
        }
        resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=payload)
        assert resp.status_code == 200
        data = resp.json()

        assert data["chart_type"] == "scatter"
        series = data["series"][0]
        assert len(series["x"]) == 12
        assert len(series["y"]) == 12


@pytest.mark.asyncio
async def test_histogram_and_box_chart(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_hist.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # Histogram
        h_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=session_headers,
            json={"chart_type": "histogram", "x_column": "sales", "bins": 10},
        )
        assert h_resp.status_code == 200
        h_data = h_resp.json()
        assert h_data["chart_type"] == "histogram"
        assert len(h_data["series"][0]["x"]) == 12

        # Box plot grouped by region
        b_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=session_headers,
            json={"chart_type": "box", "y_column": "profit", "x_column": "region"},
        )
        assert b_resp.status_code == 200
        b_data = b_resp.json()
        assert b_data["chart_type"] == "box"
        assert len(b_data["series"]) == 3


@pytest.mark.asyncio
async def test_correlation_heatmap(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_heatmap.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        payload = {"chart_type": "heatmap"}
        resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=payload)
        assert resp.status_code == 200
        data = resp.json()

        assert data["chart_type"] == "heatmap"
        heatmap_series = data["series"][0]
        # sales and profit
        assert "sales" in heatmap_series["x"]
        assert "profit" in heatmap_series["y"]
        z_matrix = heatmap_series["z"]
        assert len(z_matrix) == 2
        assert z_matrix[0][0] == 1.0  # sales with sales
        assert z_matrix[1][1] == 1.0  # profit with profit
        assert z_matrix[0][1] > 0.8   # positive correlation between sales and profit


@pytest.mark.asyncio
async def test_pie_chart_readability_validation(session_headers, test_dataset_csv):
    """
    CRITICAL ACCEPTANCE CRITERIA:
    Pie chart is accepted when categories <= 10 (region = 3),
    but strictly rejected with HTTP 400 when categories > 10 (high_cat = 12).
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_pie.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # Valid pie chart with 3 categories (region)
        valid_payload = {"chart_type": "pie", "x_column": "region", "aggregation": "count"}
        valid_resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=valid_payload)
        assert valid_resp.status_code == 200
        assert valid_resp.json()["chart_type"] == "pie"
        assert len(valid_resp.json()["series"][0]["labels"]) == 3

        # Invalid pie chart with 12 categories (high_cat) -> must reject
        invalid_payload = {"chart_type": "pie", "x_column": "high_cat", "aggregation": "count"}
        invalid_resp = await client.post(f"/api/v1/datasets/{dataset_id}/charts/data", headers=session_headers, json=invalid_payload)
        assert invalid_resp.status_code == 400
        error_msg = invalid_resp.json()["error"]["message"]
        assert "Pie charts are not recommended for columns with more than 10 categories" in error_msg


@pytest.mark.asyncio
async def test_visualization_validation_errors(session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_errors.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # 1. Non-existent column
        resp1 = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=session_headers,
            json={"chart_type": "bar", "x_column": "non_existent_column"},
        )
        assert resp1.status_code == 400
        assert "does not exist in dataset" in resp1.json()["error"]["message"]

        # 2. Non-numeric scatter Y-axis
        resp2 = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=session_headers,
            json={"chart_type": "scatter", "x_column": "sales", "y_column": "region"},
        )
        assert resp2.status_code == 400
        assert "numeric" in resp2.json()["error"]["message"].lower()

        # 3. Sum aggregation on non-numeric column
        resp3 = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=session_headers,
            json={"chart_type": "bar", "x_column": "region", "y_column": "high_cat", "aggregation": "sum"},
        )
        assert resp3.status_code == 400
        assert "must be numeric" in resp3.json()["error"]["message"]


@pytest.mark.asyncio
async def test_visualization_cross_session_isolation(session_headers, other_session_headers, test_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("viz_private.csv", io.BytesIO(test_dataset_csv.encode("utf-8")), "text/csv")}
        up_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = up_resp.json()["id"]

        # Other session requests recommendations
        rec_resp = await client.get(
            f"/api/v1/datasets/{dataset_id}/charts/recommendations",
            headers=other_session_headers,
        )
        assert rec_resp.status_code == 404

        # Other session requests chart data
        data_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/charts/data",
            headers=other_session_headers,
            json={"chart_type": "bar", "x_column": "region"},
        )
        assert data_resp.status_code == 404
