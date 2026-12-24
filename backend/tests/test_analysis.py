import io
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.fixture
def session_headers():
    return {"X-Session-ID": "test_analysis_session_001"}


@pytest.fixture
def other_session_headers():
    return {"X-Session-ID": "test_analysis_session_002"}


@pytest.fixture
def analysis_dataset_csv():
    """
    CSV fixture with:
    - date: 15 consecutive months
    - segment: 2 groups (Enterprise, SMB)
    - region: 3 groups (North, South, West)
    - sales: steady upward trend
    - profit: correlated with sales
    - constant_col: zero variance column
    """
    rows = [
        "date,segment,region,sales,profit,constant_col",
        "2023-01-01,Enterprise,North,100,20,42",
        "2023-02-01,SMB,South,120,24,42",
        "2023-03-01,Enterprise,West,140,29,42",
        "2023-04-01,SMB,North,160,33,42",
        "2023-05-01,Enterprise,South,190,40,42",
        "2023-06-01,SMB,West,210,44,42",
        "2023-07-01,Enterprise,North,230,49,42",
        "2023-08-01,SMB,South,260,54,42",
        "2023-09-01,Enterprise,West,280,59,42",
        "2023-10-01,SMB,North,310,65,42",
        "2023-11-01,Enterprise,South,330,70,42",
        "2023-12-01,SMB,West,360,77,42",
        "2024-01-01,Enterprise,North,390,83,42",
        "2024-02-01,SMB,South,420,89,42",
        "2024-03-01,Enterprise,West,450,96,42",
    ]
    return "\n".join(rows)


@pytest.fixture
def tiny_dataset_csv():
    """Insufficient observations (2 rows)."""
    return "date,sales,profit\n2023-01-01,100,20\n2023-01-02,120,24"


async def upload_dataset(client: AsyncClient, headers: dict, csv_content: str, filename: str = "test.csv") -> str:
    files = {"file": (filename, io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    resp = await client.post("/api/v1/datasets/upload", headers=headers, files=files)
    assert resp.status_code == 201
    return resp.json()["id"]


# --- Correlation Analysis Tests ---

@pytest.mark.asyncio
async def test_correlation_matrix_pearson_and_spearman(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # 1. Pearson
        p_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"method": "pearson", "columns": ["sales", "profit"]},
        )
        assert p_resp.status_code == 200
        p_data = p_resp.json()
        assert p_data["method"] == "pearson"
        assert p_data["observations_count"] == 15
        assert len(p_data["columns"]) == 2
        # Sales and profit are strongly positively correlated
        assert len(p_data["pairs"]) == 1
        pair = p_data["pairs"][0]
        assert pair["coefficient"] > 0.95
        assert pair["direction"] == "Positive"
        assert pair["strength"] in ("Strong", "Very Strong")
        assert pair["p_value"] < 0.001
        assert pair["significant"] is True
        assert p_data["chart"]["chart_type"] == "heatmap"

        # 2. Spearman
        s_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"method": "spearman", "columns": ["sales", "profit"]},
        )
        assert s_resp.status_code == 200
        s_data = s_resp.json()
        assert s_data["method"] == "spearman"
        assert s_data["pairs"][0]["coefficient"] > 0.95


@pytest.mark.asyncio
async def test_correlation_constant_column_and_filtering(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # Requesting constant_col + sales + profit -> constant_col has 0 variance
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"columns": ["sales", "profit", "constant_col"]},
        )
        assert resp.status_code == 200
        data = resp.json()
        # constant_col is filtered out because std == 0
        assert "constant_col" not in data["columns"]

        # Requesting only sales and constant_col -> should fail because only 1 non-constant column remains
        fail_resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"columns": ["sales", "constant_col"]},
        )
        assert fail_resp.status_code == 400
        assert "zero variance" in fail_resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_correlation_invalid_inputs(session_headers, analysis_dataset_csv, tiny_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # Non-numeric column
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"columns": ["sales", "region"]},
        )
        assert resp.status_code == 400
        assert "not numeric" in resp.json()["error"]["message"].lower()

        # Non-existent column
        resp_nf = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=session_headers,
            json={"columns": ["sales", "ghost_col"]},
        )
        assert resp_nf.status_code == 400

        # Insufficient observations (< 3)
        tiny_id = await upload_dataset(client, session_headers, tiny_dataset_csv, "tiny.csv")
        resp_tiny = await client.post(
            f"/api/v1/datasets/{tiny_id}/analysis/correlation",
            headers=session_headers,
            json={},
        )
        assert resp_tiny.status_code == 400
        assert "at least 3 complete" in resp_tiny.json()["error"]["message"].lower()


# --- Grouped Summaries and Hypothesis Tests ---

@pytest.mark.asyncio
async def test_group_summary_two_groups_student_t_test(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/group-summary",
            headers=session_headers,
            json={"group_column": "segment", "target_column": "sales"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["group_column"] == "segment"
        assert data["target_column"] == "sales"
        assert len(data["groups"]) == 2
        for g in data["groups"]:
            assert g["group_value"] in ("Enterprise", "SMB")
            assert g["count"] > 0
            assert g["mean"] > 0
            assert g["median"] > 0
            assert g["iqr"] >= 0

        # With 2 groups, Student's t-test must be executed
        stat_test = data["statistical_test"]
        assert stat_test is not None
        assert "Student's t-test" in stat_test["test_name"]
        assert stat_test["statistic_name"] == "t-statistic"
        assert stat_test["statistic_value"] is not None
        assert stat_test["p_value"] is not None
        assert stat_test["degrees_of_freedom"] is not None
        assert len(stat_test["assumptions"]) > 0
        assert data["chart"]["chart_type"] == "bar"


@pytest.mark.asyncio
async def test_group_summary_three_groups_anova_f_test(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/group-summary",
            headers=session_headers,
            json={"group_column": "region", "target_column": "sales"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["groups"]) == 3
        stat_test = data["statistical_test"]
        assert stat_test is not None
        assert "ANOVA" in stat_test["test_name"]
        assert "df1 = 2" in stat_test["degrees_of_freedom"]
        assert "df2 = 12" in stat_test["degrees_of_freedom"]
        assert stat_test["p_value"] >= 0.0


@pytest.mark.asyncio
async def test_group_summary_invalid_inputs(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # Single group value (constant_col has only value 42)
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/group-summary",
            headers=session_headers,
            json={"group_column": "constant_col", "target_column": "sales"},
        )
        assert resp.status_code == 400
        assert "at least 2 distinct categories" in resp.json()["error"]["message"].lower()

        # Non-numeric target
        resp2 = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/group-summary",
            headers=session_headers,
            json={"group_column": "region", "target_column": "segment"},
        )
        assert resp2.status_code == 400
        assert "continuous numeric" in resp2.json()["error"]["message"].lower()


# --- Trend Analysis Tests ---

@pytest.mark.asyncio
async def test_trend_analysis_chronological_ols(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/trends",
            headers=session_headers,
            json={"date_column": "date", "target_column": "sales", "time_granularity": "month"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["granularity"] == "month"
        metrics = data["metrics"]
        assert metrics["direction"] == "Upward"
        assert metrics["slope"] > 0
        assert metrics["r_squared"] > 0.9
        assert metrics["is_significant"] is True
        assert len(data["data_points"]) == 15
        dp0 = data["data_points"][0]
        assert dp0["period"] == "2023-01"
        assert dp0["trend_line"] is not None
        assert dp0["moving_average"] is not None
        assert data["chart"]["chart_type"] == "line"
        assert len(data["chart"]["series"]) == 3  # Actual, OLS Trend, Moving Average


@pytest.mark.asyncio
async def test_trend_analysis_insufficient_points(session_headers, tiny_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, tiny_dataset_csv, "tiny2.csv")

        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/trends",
            headers=session_headers,
            json={"date_column": "date", "target_column": "sales"},
        )
        assert resp.status_code == 400
        assert "at least 5 valid chronological observations" in resp.json()["error"]["message"].lower()


# --- Time-Series Forecasting & Out-of-Time Backtesting Tests ---

@pytest.mark.asyncio
async def test_forecast_with_holdout_evaluation(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # 15 monthly points. Test holdout_periods=3, horizon=6
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/forecast",
            headers=session_headers,
            json={
                "date_column": "date",
                "target_column": "sales",
                "time_granularity": "month",
                "horizon": 6,
                "holdout_periods": 3,
                "model_type": "holt_linear",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["model_type"] == "holt_linear"

        # Out-of-time evaluation validation (no data leakage)
        eval_metrics = data["evaluation"]
        assert eval_metrics["test_periods"] == 3
        assert eval_metrics["mae"] >= 0.0
        assert eval_metrics["rmse"] >= 0.0
        assert eval_metrics["mape"] >= 0.0

        # Forecast points
        assert len(data["forecast"]) == 6
        for pt in data["forecast"]:
            assert pt["predicted"] is not None
            # Prediction intervals bounds: ci_95_lower <= ci_80_lower <= predicted <= ci_80_upper <= ci_95_upper
            assert pt["ci_95_lower"] <= pt["ci_80_lower"]
            assert pt["ci_80_lower"] <= pt["predicted"]
            assert pt["predicted"] <= pt["ci_80_upper"]
            assert pt["ci_80_upper"] <= pt["ci_95_upper"]

        # Historical points
        assert len(data["historical"]) == 15
        # The last 3 historical points should have holdout_predicted populated
        holdout_count = sum(1 for h in data["historical"] if h["holdout_predicted"] is not None)
        assert holdout_count == 3

        # Clear assumptions, limitations, and uncertainty notice
        assert len(data["assumptions"]) > 0
        assert len(data["limitations"]) > 0
        assert "uncertainty" in data["uncertainty_notice"].lower()
        assert "guaranteed outcomes" in data["uncertainty_notice"].lower()

        # Plotly chart check
        chart = data["chart"]
        assert chart["chart_type"] == "line"
        trace_names = [s["name"] for s in chart["series"]]
        assert "Historical Actuals" in trace_names
        assert "Holdout Backtest Fit" in trace_names
        assert any("Forecast Projection" in t for t in trace_names)
        assert any("80%" in t for t in trace_names)
        assert any("95%" in t for t in trace_names)


@pytest.mark.asyncio
async def test_forecast_constant_series_rejection(session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # constant_col has zero variance
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/forecast",
            headers=session_headers,
            json={
                "date_column": "date",
                "target_column": "constant_col",
            },
        )
        assert resp.status_code == 400
        assert "zero variance" in resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_analysis_session_isolation(session_headers, other_session_headers, analysis_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, analysis_dataset_csv)

        # Accessing with other session headers should return 404 Not Found
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/analysis/correlation",
            headers=other_session_headers,
            json={},
        )
        assert resp.status_code == 404
