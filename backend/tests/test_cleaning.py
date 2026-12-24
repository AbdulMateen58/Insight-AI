import hashlib
import io
import json
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.services.file_service import FileService


def _get_file_hash(path: Path) -> str:
    """Calculates SHA256 of a file."""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()


@pytest.mark.asyncio
async def test_assess_quality_detects_issues(async_client: AsyncClient):
    """Verifies that assess_quality endpoint identifies missing, duplicates, whitespace, casing, and types."""
    session_id = "session_clean_test_01"
    headers = {"X-Session-ID": session_id}
    csv_data = (
        "id,name,department,salary,join_date,constant_col\n"
        "1,  Alice ,ENGINEERING,$1000,2022-01-15,SAME\n"
        "2,Bob,engineering,$1200,2022-02-20,SAME\n"
        "3,Charlie,Engineering,$1500,invalid-date,SAME\n"
        "4,David,Sales,?,2022-04-10,SAME\n"
        "4,David,Sales,?,2022-04-10,SAME\n"  # Exact Duplicate row
        "6,Eve,Sales,$1800,2022-06-01,SAME\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("test_dirty.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["id"]

    # Call assess
    assess_res = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/clean/assess",
        headers=headers,
    )
    assert assess_res.status_code == 200
    data = assess_res.json()

    assert data["dataset_id"] == dataset_id
    assert data["quality_score"] < 100
    assert data["total_rows"] == 6
    assert data["total_columns"] == 6

    categories = [i["category"] for i in data["issues"]]
    assert "whitespace" in categories
    assert "inconsistent_casing" in categories
    assert "duplicate_rows" in categories
    assert "text_numbers" in categories  # currency in salary
    assert "date_parsing" in categories  # invalid-date
    assert "constant_columns" in categories  # constant_col has 1 unique value


@pytest.mark.asyncio
async def test_auto_clean_pipeline_and_immutability(async_client: AsyncClient):
    """
    Verifies that auto-cleaning transforms data safely into data_cleaned.parquet,
    while leaving raw data.parquet completely bitwise unchanged.
    """
    session_id = "session_clean_test_02"
    headers = {"X-Session-ID": session_id}
    csv_data = (
        "emp_id,name,role,salary\n"
        "101,  John Doe  ,Developer,\"$75,000\"\n"
        "102,Jane Smith,developer,\"$80,000\"\n"
        "103,Bob Jones,DEVELOPER,\"$90,000\"\n"
        "104,Alice Brown,Designer,\"$70,000\"\n"
        "104,Alice Brown,Designer,\"$70,000\"\n"  # Duplicate
        "105,Charlie White,Designer,N/A\n"
    )

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("staff.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["id"]

    # Check raw data parquet path
    raw_path = FileService.get_dataset_parquet_path(session_id, dataset_id, use_cleaned=False)
    assert raw_path.exists()
    raw_hash_before = _get_file_hash(raw_path)

    # Execute auto cleaning
    clean_res = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/auto",
        json={
            "trim_whitespace": True,
            "drop_duplicates": True,
            "standardize_casing": True,
            "normalize_blanks": True,
            "coerce_numeric_strings": True,
            "impute_missing": True,
            "handle_outliers": False,
        },
        headers=headers,
    )
    assert clean_res.status_code == 200
    clean_history = clean_res.json()
    assert clean_history["has_cleaned_version"] is True
    assert clean_history["active_version"] == "cleaned"
    assert clean_history["total_operations"] >= 3
    assert clean_history["quality_score_after"] > clean_history["quality_score_before"]

    # Verify raw parquet hash is strictly identical (immutability check)
    raw_hash_after = _get_file_hash(raw_path)
    assert raw_hash_before == raw_hash_after

    # Verify cleaned parquet exists
    cleaned_path = FileService.get_dataset_parquet_path(session_id, dataset_id, use_cleaned=True)
    assert cleaned_path.name == "data_cleaned.parquet"
    assert cleaned_path.exists()

    # Verify preview returns cleaned data (duplicate removed, whitespace trimmed)
    preview_res = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/preview",
        headers=headers,
    )
    assert preview_res.status_code == 200
    preview = preview_res.json()
    # 6 rows originally, 1 duplicate removed -> 5 rows
    assert preview["total_rows"] == 5

    # Check trimmed whitespace in John Doe
    rows = preview["rows"]
    john = next(r for r in rows if str(r["emp_id"]) == "101")
    assert john["name"] == "John Doe"

    # Check casing standardized
    assert john["role"] == "Developer"


@pytest.mark.asyncio
async def test_toggle_and_revert_cleaning(async_client: AsyncClient):
    """Tests switching between raw and cleaned versions and reverting to raw."""
    session_id = "session_clean_test_03"
    headers = {"X-Session-ID": session_id}
    csv_data = "a,b\n1,x\n2,y\n2,y\n"
    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("toggle_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    # Auto clean
    await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/auto",
        json={"drop_duplicates": True},
        headers=headers,
    )

    # Preview currently cleaned -> 2 rows
    prev_cleaned = (await async_client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=headers)).json()
    assert prev_cleaned["total_rows"] == 2

    # Toggle to raw
    toggle_raw = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/toggle",
        json={"version": "raw"},
        headers=headers,
    )
    assert toggle_raw.status_code == 200
    assert toggle_raw.json()["active_version"] == "raw"

    # Preview now returns raw -> 3 rows
    prev_raw = (await async_client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=headers)).json()
    assert prev_raw["total_rows"] == 3

    # Toggle back to cleaned
    toggle_clean = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/toggle",
        json={"version": "cleaned"},
        headers=headers,
    )
    assert toggle_clean.status_code == 200
    assert toggle_clean.json()["active_version"] == "cleaned"

    # Revert cleaning
    revert_res = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/revert",
        headers=headers,
    )
    assert revert_res.status_code == 200
    assert revert_res.json()["active_version"] == "raw"

    # After revert, preview must return 3 rows
    prev_after_revert = (await async_client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=headers)).json()
    assert prev_after_revert["total_rows"] == 3


@pytest.mark.asyncio
async def test_empty_dataset_handling(async_client: AsyncClient):
    """Verifies that an empty dataset evaluates without crashing."""
    session_id = "session_clean_test_04"
    headers = {"X-Session-ID": session_id}
    csv_data = "col1,col2,col3\n"
    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("empty.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    assess_res = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/clean/assess",
        headers=headers,
    )
    assert assess_res.status_code == 200
    data = assess_res.json()
    assert data["total_rows"] == 0
    assert data["quality_score"] == 0
    assert data["issues"][0]["id"] == "empty_dataset"


@pytest.mark.asyncio
async def test_outlier_detection_and_capping(async_client: AsyncClient):
    """Verifies that outliers are detected as candidates for review and capped safely."""
    session_id = "session_clean_test_05"
    headers = {"X-Session-ID": session_id}
    # 15 typical values around 10-20, and one extreme candidate 500
    values = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 500]
    csv_data = "id,val\n" + "\n".join(f"{i},{v}" for i, v in enumerate(values))

    upload_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("outliers.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    dataset_id = upload_res.json()["id"]

    # Assessment must flag candidate outlier
    assess_res = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/clean/assess",
        headers=headers,
    )
    data = assess_res.json()
    outlier_issues = [i for i in data["issues"] if i["category"] == "outliers"]
    assert len(outlier_issues) == 1
    assert "review" in outlier_issues[0]["description"].lower() or "review" in outlier_issues[0]["recommended_action"].lower()

    # Clean with outlier capping
    clean_res = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/auto",
        json={
            "handle_outliers": True,
            "outlier_strategy": "winsorize",
        },
        headers=headers,
    )
    assert clean_res.status_code == 200
    ops = [op["action"] for op in clean_res.json()["operations"]]
    assert "winsorize_outliers" in ops

