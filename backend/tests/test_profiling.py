import hashlib
import io
import math
import os
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.fixture
def session_headers():
    return {"X-Session-ID": "test_profiling_session_abc123"}


@pytest.fixture
def other_session_headers():
    return {"X-Session-ID": "test_profiling_session_other999"}


@pytest.fixture
def known_csv_content():
    """
    Carefully crafted fixture CSV with known mathematical properties:
    - num_col: [10, 20, 30, 40, 50] (mean=30.0, median=30.0, min=10.0, max=50.0, q25=20.0, q75=40.0, iqr=20.0, std=15.8114, skew=0.0)
    - cat_col: ['apple', 'banana', 'apple', 'cherry', 'apple'] (apple=3, banana=1, cherry=1)
    - null_col: [1.0, None, 3.0, None, 5.0] (3 valid, 2 nulls = 40% missing, mean=3.0)
    - date_col: ['2023-01-01', '2023-01-10', '2023-01-20', '2023-01-25', '2023-01-31'] (min='2023-01-01', max='2023-01-31', duration=30 days)
    - const_col: ['fixed', 'fixed', 'fixed', 'fixed', 'fixed'] (constant, zero variance)
    """
    return (
        "num_col,cat_col,null_col,date_col,const_col\n"
        "10,apple,1.0,2023-01-01,fixed\n"
        "20,banana,,2023-01-10,fixed\n"
        "30,apple,3.0,2023-01-20,fixed\n"
        "40,cherry,,2023-01-25,fixed\n"
        "50,apple,5.0,2023-01-31,fixed\n"
    )


@pytest.fixture
def duplicate_and_outlier_csv():
    """
    Fixture with duplicate rows, outliers, and all-null column:
    - 6 rows total, with row 1 and row 2 identical (duplicate row)
    - outlier_col: [10, 10, 11, 12, 13, 999] (999 is an outlier)
    - empty_col: 6 nulls (100% missing)
    """
    return (
        "id,val,outlier_col,empty_col\n"
        "1,dup,10,\n"
        "1,dup,10,\n"
        "2,unique_a,11,\n"
        "3,unique_b,12,\n"
        "4,unique_c,13,\n"
        "5,unique_d,999,\n"
    )


@pytest.mark.asyncio
async def test_profiling_known_mathematical_dataset(session_headers, known_csv_content):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Upload dataset
        files = {"file": ("known_metrics.csv", io.BytesIO(known_csv_content.encode("utf-8")), "text/csv")}
        upload_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        assert upload_resp.status_code == 201
        dataset_id = upload_resp.json()["id"]

        # 2. Get profile
        prof_resp = await client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=session_headers)
        assert prof_resp.status_code == 200
        profile = prof_resp.json()

        # Verify dataset-level metrics
        assert profile["dataset_id"] == dataset_id
        assert profile["row_count"] == 5
        assert profile["column_count"] == 5
        assert profile["total_cells"] == 25
        assert profile["total_missing_cells"] == 2  # from null_col
        assert profile["completeness_percentage"] == 92.0  # (23/25) * 100
        assert profile["duplicate_rows_count"] == 0
        assert profile["duplicate_rows_percentage"] == 0.0
        assert profile["health_score"] >= 90

        # Verify column profiles by name
        col_map = {c["name"]: c for c in profile["columns"]}

        # --- Test num_col ---
        num_col = col_map["num_col"]
        assert num_col["semantic_type"] == "numeric"
        assert num_col["row_count"] == 5
        assert num_col["non_null_count"] == 5
        assert num_col["null_count"] == 0
        assert num_col["distinct_count"] == 5

        n_stats = num_col["numeric_stats"]
        assert n_stats is not None
        assert n_stats["mean"] == 30.0
        assert n_stats["median"] == 30.0
        assert n_stats["min"] == 10.0
        assert n_stats["max"] == 50.0
        assert n_stats["q25"] == 20.0
        assert n_stats["q75"] == 40.0
        assert n_stats["iqr"] == 20.0
        assert math.isclose(n_stats["std"], 15.8114, rel_tol=1e-3)
        assert math.isclose(n_stats["skewness"], 0.0, abs_tol=1e-4)
        assert n_stats["outliers_count"] == 0
        assert len(n_stats["histogram"]) > 0

        # --- Test cat_col ---
        cat_col = col_map["cat_col"]
        assert cat_col["semantic_type"] == "categorical"
        assert cat_col["non_null_count"] == 5
        assert cat_col["distinct_count"] == 3
        c_stats = cat_col["categorical_stats"]
        assert c_stats is not None
        assert len(c_stats["top_values"]) == 3
        # First top value should be 'apple' with count 3 (60%)
        assert c_stats["top_values"][0]["value"] == "apple"
        assert c_stats["top_values"][0]["count"] == 3
        assert c_stats["top_values"][0]["percentage"] == 60.0

        # --- Test null_col ---
        null_col = col_map["null_col"]
        assert null_col["non_null_count"] == 3
        assert null_col["null_count"] == 2
        assert null_col["null_percentage"] == 40.0
        assert null_col["numeric_stats"]["mean"] == 3.0

        # --- Test date_col ---
        date_col = col_map["date_col"]
        assert date_col["semantic_type"] == "datetime"
        assert date_col["is_heuristic"] is True  # Heuristically parsed from strings
        d_stats = date_col["datetime_stats"]
        assert d_stats is not None
        assert "2023-01-01" in d_stats["min_date"]
        assert "2023-01-31" in d_stats["max_date"]
        assert d_stats["duration_days"] == 30

        # --- Test const_col ---
        const_col = col_map["const_col"]
        assert const_col["distinct_count"] == 1
        assert any(w["code"] == "CONSTANT_COLUMN" for w in const_col["warnings"])


@pytest.mark.asyncio
async def test_profiling_duplicates_outliers_and_all_null(session_headers, duplicate_and_outlier_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Upload
        files = {"file": ("edge_cases.csv", io.BytesIO(duplicate_and_outlier_csv.encode("utf-8")), "text/csv")}
        upload_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        assert upload_resp.status_code == 201
        dataset_id = upload_resp.json()["id"]

        # Profile
        prof_resp = await client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=session_headers)
        assert prof_resp.status_code == 200
        profile = prof_resp.json()

        # Check duplicate row detection
        assert profile["duplicate_rows_count"] == 1
        assert math.isclose(profile["duplicate_rows_percentage"], 16.67, rel_tol=1e-2)
        assert any(w["code"] == "DUPLICATE_ROWS" for w in profile["warnings"])

        col_map = {c["name"]: c for c in profile["columns"]}

        # Check outlier column
        outlier_col = col_map["outlier_col"]
        assert outlier_col["numeric_stats"]["outliers_count"] >= 1
        assert any(w["code"] == "HIGH_OUTLIERS" for w in outlier_col["warnings"])

        # Check all-null column
        empty_col = col_map["empty_col"]
        assert empty_col["non_null_count"] == 0
        assert empty_col["null_count"] == 6
        assert empty_col["null_percentage"] == 100.0
        assert any(w["code"] == "ALL_NULL" for w in empty_col["warnings"])
        assert any(w["code"] == "ALL_NULL_COLUMNS" for w in profile["warnings"])


@pytest.mark.asyncio
async def test_profiling_source_data_immutability(session_headers, known_csv_content):
    """
    CRITICAL REQUIREMENT: Verify that computing profile statistics does not silently
    modify or mutate the source Parquet file on disk.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("immutable_check.csv", io.BytesIO(known_csv_content.encode("utf-8")), "text/csv")}
        upload_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = upload_resp.json()["id"]

        # Locate parquet file in session storage
        from app.services.file_service import FileService
        dataset_dir = FileService.get_dataset_dir(session_headers["X-Session-ID"], dataset_id)
        parquet_file = dataset_dir / "data.parquet"
        assert parquet_file.exists()

        # Calculate initial sha256 hash and mtime
        with open(parquet_file, "rb") as f:
            initial_hash = hashlib.sha256(f.read()).hexdigest()
        initial_mtime = os.path.getmtime(parquet_file)

        # Trigger profiling endpoint multiple times
        resp1 = await client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=session_headers)
        assert resp1.status_code == 200

        resp2 = await client.get(f"/api/v1/datasets/{dataset_id}/profile?force_refresh=true", headers=session_headers)
        assert resp2.status_code == 200

        # Verify hash and mtime are strictly identical
        with open(parquet_file, "rb") as f:
            final_hash = hashlib.sha256(f.read()).hexdigest()
        final_mtime = os.path.getmtime(parquet_file)

        assert initial_hash == final_hash, "Parquet file content was mutated during profiling!"
        assert initial_mtime == final_mtime, "Parquet file was modified during profiling!"


@pytest.mark.asyncio
async def test_profiling_cross_session_isolation(session_headers, other_session_headers, known_csv_content):
    """Verify that sessions cannot access or profile datasets belonging to other sessions."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        files = {"file": ("private_data.csv", io.BytesIO(known_csv_content.encode("utf-8")), "text/csv")}
        upload_resp = await client.post("/api/v1/datasets/upload", headers=session_headers, files=files)
        dataset_id = upload_resp.json()["id"]

        # Other session attempts to profile dataset
        foreign_resp = await client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=other_session_headers)
        assert foreign_resp.status_code == 404
        assert foreign_resp.json()["success"] is False


@pytest.mark.asyncio
async def test_profiling_nonexistent_dataset(session_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/datasets/nonexistent-id-12345/profile", headers=session_headers)
        assert resp.status_code == 404
        assert resp.json()["success"] is False
