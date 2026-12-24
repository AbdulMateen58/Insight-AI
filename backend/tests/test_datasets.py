import io
import openpyxl
import pytest
from httpx import AsyncClient
from app.core import config


@pytest.fixture
def sample_csv_bytes():
    """Generates valid CSV file bytes."""
    csv_content = (
        "id,product_name,category,price,in_stock,created_date\n"
        "1,Wireless Mouse,Electronics,29.99,True,2026-01-15\n"
        "2,Mechanical Keyboard,Electronics,89.50,True,2026-01-20\n"
        "3,Coffee Mug,Kitchen,12.00,False,2026-02-01\n"
        "4,Notebook,Stationery,4.50,True,2026-02-10\n"
        "5,Monitor Stand,Furniture,45.00,True,2026-03-01\n"
    )
    return csv_content.encode("utf-8")


@pytest.fixture
def sample_xlsx_bytes():
    """Generates valid multi-sheet Excel file bytes."""
    wb = openpyxl.Workbook()
    # Sheet 1: Customers
    ws1 = wb.active
    ws1.title = "Customers"
    ws1.append(["customer_id", "name", "spending"])
    ws1.append([101, "Alice", 450.50])
    ws1.append([102, "Bob", 120.00])
    ws1.append([103, "Charlie", 890.25])

    # Sheet 2: Regions
    ws2 = wb.create_sheet(title="Regions")
    ws2.append(["region_id", "region_name", "quota"])
    ws2.append(["R1", "North", 50000])
    ws2.append(["R2", "South", 45000])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_valid_csv(async_client: AsyncClient, sample_csv_bytes):
    """Verifies that uploading a valid CSV creates a dataset and parses schema."""
    session_id = "session_test_user_01"
    files = {"file": ("products.csv", sample_csv_bytes, "text/csv")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 201

    data = response.json()
    assert "id" in data
    assert data["name"] == "products"
    assert data["file_type"] == "csv"
    assert data["row_count"] == 5
    assert data["column_count"] == 6
    assert data["session_id"] == session_id

    # Check inferred column types
    cols = {c["name"]: c["inferred_type"] for c in data["columns"]}
    assert cols["id"] == "integer"
    assert cols["product_name"] == "string"
    assert cols["price"] == "float"
    assert cols["in_stock"] == "boolean"


@pytest.mark.asyncio
async def test_upload_valid_xlsx_multisheet(async_client: AsyncClient, sample_xlsx_bytes):
    """Verifies uploading multi-sheet Excel files preserves sheet names and reads first sheet."""
    session_id = "session_test_user_02"
    files = {"file": ("business_data.xlsx", sample_xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 201

    data = response.json()
    assert data["file_type"] == "xlsx"
    assert data["active_sheet"] == "Customers"
    assert "Customers" in data["sheets"]
    assert "Regions" in data["sheets"]
    assert data["row_count"] == 3
    assert data["column_count"] == 3


@pytest.mark.asyncio
async def test_upload_empty_file_rejected(async_client: AsyncClient):
    """Verifies that 0-byte uploads are rejected with HTTP 400."""
    session_id = "session_test_user_03"
    files = {"file": ("empty.csv", b"", "text/csv")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "empty" in response.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_upload_unsupported_extension_rejected(async_client: AsyncClient):
    """Verifies unsupported file extensions are rejected with HTTP 400."""
    session_id = "session_test_user_04"
    files = {"file": ("script.py", b"print('hello')", "text/plain")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "unsupported" in response.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_upload_oversized_file_rejected(async_client: AsyncClient, monkeypatch):
    """Verifies that files exceeding MAX_UPLOAD_SIZE_MB trigger HTTP 413."""
    monkeypatch.setattr(config.settings, "MAX_UPLOAD_SIZE_MB", 1)  # 1MB limit
    session_id = "session_test_user_05"
    oversized_bytes = b"x" * (1024 * 1024 + 1024)  # 1MB + 1KB
    files = {"file": ("big.csv", oversized_bytes, "text/csv")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 413
    assert "limit" in response.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_upload_corrupt_xlsx_rejected(async_client: AsyncClient):
    """Verifies non-Excel bytes in an .xlsx file are rejected with HTTP 400."""
    session_id = "session_test_user_06"
    corrupt_bytes = b"This is not a real zip or excel file."
    files = {"file": ("corrupt.xlsx", corrupt_bytes, "application/octet-stream")}
    headers = {"X-Session-ID": session_id}

    response = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_preview_and_pagination(async_client: AsyncClient, sample_csv_bytes):
    """Verifies DuckDB paginated previews with page and page_size parameters."""
    session_id = "session_test_user_07"
    files = {"file": ("inventory.csv", sample_csv_bytes, "text/csv")}
    headers = {"X-Session-ID": session_id}

    upload_res = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    dataset_id = upload_res.json()["id"]

    # Page 1 (2 items)
    preview_res = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/preview?page=1&page_size=2",
        headers=headers,
    )
    assert preview_res.status_code == 200
    p1 = preview_res.json()
    assert p1["page"] == 1
    assert p1["page_size"] == 2
    assert p1["total_rows"] == 5
    assert p1["total_pages"] == 3
    assert len(p1["rows"]) == 2
    assert p1["rows"][0]["product_name"] == "Wireless Mouse"

    # Page 3 (1 item remaining)
    preview_res_p3 = await async_client.get(
        f"/api/v1/datasets/{dataset_id}/preview?page=3&page_size=2",
        headers=headers,
    )
    p3 = preview_res_p3.json()
    assert len(p3["rows"]) == 1
    assert p3["rows"][0]["product_name"] == "Monitor Stand"


@pytest.mark.asyncio
async def test_select_sheet(async_client: AsyncClient, sample_xlsx_bytes):
    """Verifies switching the active worksheet updates schema and preview."""
    session_id = "session_test_user_08"
    files = {"file": ("multi.xlsx", sample_xlsx_bytes, "application/vnd.ms-excel")}
    headers = {"X-Session-ID": session_id}

    upload_res = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    dataset_id = upload_res.json()["id"]

    # Select sheet "Regions"
    switch_res = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/select-sheet",
        json={"sheet_name": "Regions"},
        headers=headers,
    )
    assert switch_res.status_code == 200
    updated = switch_res.json()
    assert updated["active_sheet"] == "Regions"
    assert updated["row_count"] == 2

    # Check preview reflects new sheet
    preview_res = await async_client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=headers)
    rows = preview_res.json()["rows"]
    assert len(rows) == 2
    assert rows[0]["region_name"] == "North"


@pytest.mark.asyncio
async def test_update_and_delete_dataset(async_client: AsyncClient, sample_csv_bytes):
    """Verifies dataset renaming, deletion, and cleanup."""
    session_id = "session_test_user_09"
    files = {"file": ("sales.csv", sample_csv_bytes, "text/csv")}
    headers = {"X-Session-ID": session_id}

    upload_res = await async_client.post("/api/v1/datasets/upload", files=files, headers=headers)
    dataset_id = upload_res.json()["id"]

    # Rename
    update_res = await async_client.patch(
        f"/api/v1/datasets/{dataset_id}",
        json={"name": "Q1 Final Sales"},
        headers=headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Q1 Final Sales"

    # Delete
    del_res = await async_client.delete(f"/api/v1/datasets/{dataset_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Confirm 404 on subsequent get
    get_res = await async_client.get(f"/api/v1/datasets/{dataset_id}", headers=headers)
    assert get_res.status_code == 404


@pytest.mark.asyncio
async def test_cross_session_isolation(async_client: AsyncClient, sample_csv_bytes):
    """Verifies that session B cannot view, query, or delete session A's dataset."""
    session_a = "session_alice_12345"
    session_b = "session_bob_67890"

    # User A uploads dataset
    files = {"file": ("alice_private.csv", sample_csv_bytes, "text/csv")}
    upload_res = await async_client.post("/api/v1/datasets/upload", files=files, headers={"X-Session-ID": session_a})
    assert upload_res.status_code == 201
    dataset_id = upload_res.json()["id"]

    # User B tries to view User A's dataset -> HTTP 404
    get_res = await async_client.get(f"/api/v1/datasets/{dataset_id}", headers={"X-Session-ID": session_b})
    assert get_res.status_code == 404

    # User B tries to preview User A's dataset -> HTTP 404
    preview_res = await async_client.get(f"/api/v1/datasets/{dataset_id}/preview", headers={"X-Session-ID": session_b})
    assert preview_res.status_code == 404

    # User B lists datasets -> User A's dataset is not present
    list_res = await async_client.get("/api/v1/datasets", headers={"X-Session-ID": session_b})
    assert list_res.status_code == 200
    assert len(list_res.json()["datasets"]) == 0

    # User B cannot delete User A's dataset -> HTTP 404
    del_res = await async_client.delete(f"/api/v1/datasets/{dataset_id}", headers={"X-Session-ID": session_b})
    assert del_res.status_code == 404
