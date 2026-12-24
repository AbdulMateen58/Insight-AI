import io
import pytest
from httpx import ASGITransport, AsyncClient
import openpyxl
from app.main import app


@pytest.fixture
def session_headers():
    return {"X-Session-ID": "test_exports_session_001"}


@pytest.fixture
def other_session_headers():
    return {"X-Session-ID": "test_exports_session_002"}


@pytest.fixture
def sample_dataset_csv():
    """CSV fixture with numeric, categorical, and temporal data."""
    rows = [
        "date,category,region,sales,profit",
        "2023-01-01,Hardware,North,120,30",
        "2023-02-01,Software,South,240,65",
        "2023-03-01,Hardware,North,150,40",
        "2023-04-01,Services,West,310,95",
        "2023-05-01,Software,East,280,75",
        "2023-06-01,Hardware,South,190,45",
        "2023-07-01,Services,North,350,110",
        "2023-08-01,Software,West,260,70",
        "2023-09-01,Hardware,East,210,50",
        "2023-10-01,Services,South,400,125",
    ]
    return "\n".join(rows)


async def upload_dataset(client: AsyncClient, headers: dict, csv_content: str, filename: str = "test.csv") -> str:
    files = {"file": (filename, io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    resp = await client.post("/api/v1/datasets/upload", headers=headers, files=files)
    assert resp.status_code == 201
    return resp.json()["id"]


# --- CSV Export Tests ---

@pytest.mark.asyncio
async def test_export_csv(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv, "retail_data.csv")

        resp = await client.get(f"/api/v1/datasets/{dataset_id}/export/csv", headers=session_headers)
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert 'attachment; filename="retail_data_export.csv"' in resp.headers["content-disposition"]

        csv_text = resp.text
        lines = [line.strip() for line in csv_text.strip().split("\n") if line.strip()]
        # 1 header + 10 data rows = 11 lines
        assert len(lines) == 11
        assert "date,category,region,sales,profit" == lines[0]
        assert "2023-01-01,Hardware,North,120,30" in lines[1]


@pytest.mark.asyncio
async def test_export_csv_with_columns_and_limit(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv)

        resp = await client.get(
            f"/api/v1/datasets/{dataset_id}/export/csv?columns=sales,profit&limit=4",
            headers=session_headers,
        )
        assert resp.status_code == 200
        csv_text = resp.text
        lines = [line.strip() for line in csv_text.strip().split("\n") if line.strip()]
        assert len(lines) == 5  # 1 header + 4 rows
        assert lines[0] == "sales,profit"


@pytest.mark.asyncio
async def test_export_csv_invalid_column(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv)

        resp = await client.get(
            f"/api/v1/datasets/{dataset_id}/export/csv?columns=sales,non_existent_col",
            headers=session_headers,
        )
        assert resp.status_code == 400
        assert "non_existent_col" in resp.json()["error"]["message"].lower()


# --- Excel Export Tests ---

@pytest.mark.asyncio
async def test_export_excel(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv, "inventory.csv")

        resp = await client.get(f"/api/v1/datasets/{dataset_id}/export/excel", headers=session_headers)
        assert resp.status_code == 200
        assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in resp.headers["content-type"]
        assert 'attachment; filename="inventory_workbook.xlsx"' in resp.headers["content-disposition"]

        # Parse generated Excel workbook to verify content correctness
        wb = openpyxl.load_workbook(io.BytesIO(resp.content))
        sheet_names = wb.sheetnames
        assert "Summary & Profile" in sheet_names
        assert "Data" in sheet_names

        ws_summary = wb["Summary & Profile"]
        assert "InsightAI" in str(ws_summary["A1"].value)

        ws_data = wb["Data"]
        header_vals = [cell.value for cell in ws_data[1]]
        assert "sales" in header_vals
        assert "profit" in header_vals
        # 1 header + 10 data rows = 11 rows in Data sheet
        assert ws_data.max_row == 11


@pytest.mark.asyncio
async def test_export_excel_data_only(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv)

        resp = await client.get(
            f"/api/v1/datasets/{dataset_id}/export/excel?include_summary=false",
            headers=session_headers,
        )
        assert resp.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(resp.content))
        assert wb.sheetnames == ["Data"]
        assert wb["Data"].max_row == 11


# --- PDF Analysis Report Tests ---

@pytest.mark.asyncio
async def test_generate_pdf_report_default(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv, "executive_sales.csv")

        resp = await client.get(f"/api/v1/datasets/{dataset_id}/export/pdf", headers=session_headers)
        assert resp.status_code == 200
        assert "application/pdf" in resp.headers["content-type"]
        assert 'attachment; filename="InsightAI_Report_executive_sales.pdf"' in resp.headers["content-disposition"]

        # Verify PDF header magic bytes '%PDF-'
        pdf_bytes = resp.content
        assert pdf_bytes.startswith(b"%PDF-")
        # Ensure non-trivial generated size (document has tables, styles, and text)
        assert len(pdf_bytes) > 2000


@pytest.mark.asyncio
async def test_generate_pdf_report_custom_post(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv)

        payload = {
            "title": "Quarterly Financial Performance Dossier",
            "include_summary": True,
            "include_profiling": True,
            "include_correlations": True,
            "include_quality_warnings": True,
            "selected_columns": ["sales", "profit", "category"],
        }
        resp = await client.post(
            f"/api/v1/datasets/{dataset_id}/export/pdf",
            headers=session_headers,
            json=payload,
        )
        assert resp.status_code == 200
        assert resp.content.startswith(b"%PDF-")


# --- Arbitrary Table Export Tests ---

@pytest.mark.asyncio
async def test_export_arbitrary_table(session_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Export table as CSV
        payload_csv = {
            "format": "csv",
            "title": "Segment Breakdown",
            "columns": ["Segment", "Count", "MeanSales"],
            "rows": [["Enterprise", 120, 450.2], ["SMB", 280, 180.5]],
            "filename": "segment_analysis",
        }
        resp_csv = await client.post(
            "/api/v1/datasets/exports/table",
            headers=session_headers,
            json=payload_csv,
        )
        assert resp_csv.status_code == 200
        assert "text/csv" in resp_csv.headers["content-type"]
        assert 'attachment; filename="segment_analysis.csv"' in resp_csv.headers["content-disposition"]
        assert "Segment,Count,MeanSales" in resp_csv.text
        assert "Enterprise,120,450.2" in resp_csv.text

        # 2. Export table as Excel
        payload_xlsx = {
            "format": "xlsx",
            "title": "Segment Breakdown",
            "columns": ["Segment", "Count", "MeanSales"],
            "rows": [["Enterprise", 120, 450.2], ["SMB", 280, 180.5]],
            "filename": "segment_analysis",
        }
        resp_xlsx = await client.post(
            "/api/v1/datasets/exports/table",
            headers=session_headers,
            json=payload_xlsx,
        )
        assert resp_xlsx.status_code == 200
        assert "application/vnd.openxmlformats" in resp_xlsx.headers["content-type"]
        wb = openpyxl.load_workbook(io.BytesIO(resp_xlsx.content))
        assert wb.active.max_row == 3  # 1 header + 2 rows


# --- Report Metadata & Session Isolation Tests ---

@pytest.mark.asyncio
async def test_export_metadata_endpoint(session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv, "meta_test.csv")

        resp = await client.get(f"/api/v1/datasets/{dataset_id}/export/metadata", headers=session_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["dataset_id"] == dataset_id
        assert "meta_test" in data["dataset_name"]
        assert data["row_count"] == 10
        assert data["column_count"] == 5
        assert data["health_score"] >= 0.0
        assert data["completeness_percentage"] == 100.0


@pytest.mark.asyncio
async def test_export_session_isolation(session_headers, other_session_headers, sample_dataset_csv):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        dataset_id = await upload_dataset(client, session_headers, sample_dataset_csv)

        # Accessing with other session headers should return 404 Not Found
        resp_csv = await client.get(f"/api/v1/datasets/{dataset_id}/export/csv", headers=other_session_headers)
        assert resp_csv.status_code == 404

        resp_excel = await client.get(f"/api/v1/datasets/{dataset_id}/export/excel", headers=other_session_headers)
        assert resp_excel.status_code == 404

        resp_pdf = await client.get(f"/api/v1/datasets/{dataset_id}/export/pdf", headers=other_session_headers)
        assert resp_pdf.status_code == 404


@pytest.mark.asyncio
async def test_export_nonexistent_dataset(session_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/datasets/ghost-uuid-12345/export/csv", headers=session_headers)
        assert resp.status_code == 404
