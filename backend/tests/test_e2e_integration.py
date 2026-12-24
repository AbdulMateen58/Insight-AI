import io
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_full_lifecycle_e2e_integration():
    """
    Comprehensive Phase 8 end-to-end integration verification:
    1. Upload CSV and multi-sheet XLSX.
    2. Inspect and page through tabular data.
    3. Sheet switching and re-indexing.
    4. Compute and review profiling and quality health checks.
    5. Chart recommendations and series generation.
    6. Natural language questions with grounded computations.
    7. Advanced analytics (correlations, group tests, trends, forecasting).
    8. Multi-format exports (CSV, Excel, ReportLab PDF, standalone table).
    9. Dataset deletion and access revocation verification.
    10. Security boundary and path isolation verification.
    """
    session_id = "session_e2e_integration_test_888"
    headers = {"X-Session-ID": session_id}

    # =========================================================================
    # Step 1: Upload CSV and Multi-sheet XLSX files
    # =========================================================================
    csv_data = (
        "date,store,category,sales,units\n"
        "2023-01-01,Store_A,Electronics,1200.5,10\n"
        "2023-01-02,Store_A,Clothing,450.0,25\n"
        "2023-02-01,Store_B,Electronics,1800.0,15\n"
        "2023-02-02,Store_B,Home,320.0,8\n"
        "2023-03-01,Store_A,Electronics,1400.0,12\n"
        "2023-03-02,Store_B,Clothing,520.0,30\n"
        "2023-04-01,Store_A,Home,410.0,10\n"
        "2023-04-02,Store_B,Electronics,2100.0,18\n"
        "2023-05-01,Store_A,Clothing,600.0,35\n"
        "2023-05-02,Store_B,Home,480.0,12\n"
        "2023-06-01,Store_A,Electronics,1750.0,14\n"
        "2023-06-02,Store_B,Clothing,700.0,40\n"
        "2023-07-01,Store_A,Electronics,1900.0,16\n"
        "2023-07-02,Store_B,Home,550.0,14\n"
        "2023-08-01,Store_A,Clothing,800.0,45\n"
        "2023-08-02,Store_B,Electronics,2300.0,20\n"
        "2023-09-01,Store_A,Electronics,2100.0,18\n"
        "2023-09-02,Store_B,Clothing,850.0,48\n"
        "2023-10-01,Store_A,Home,620.0,15\n"
        "2023-10-02,Store_B,Electronics,2500.0,22\n"
    )
    res_upload_csv = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("retail_e2e.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert res_upload_csv.status_code == 201
    csv_meta = res_upload_csv.json()
    csv_dataset_id = csv_meta["id"]
    assert csv_meta["name"] == "retail_e2e"
    assert csv_meta["row_count"] == 20
    assert csv_meta["column_count"] == 5

    # Upload multi-sheet Excel
    excel_buf = io.BytesIO()
    with pd.ExcelWriter(excel_buf, engine="openpyxl") as writer:
        df_sheet1 = pd.DataFrame({"customer_id": [1, 2, 3], "score": [85, 92, 78]})
        df_sheet2 = pd.DataFrame({"product_id": [101, 102], "price": [19.99, 49.99]})
        df_sheet1.to_excel(writer, sheet_name="Customers", index=False)
        df_sheet2.to_excel(writer, sheet_name="Products", index=False)
    excel_buf.seek(0)

    res_upload_xlsx = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("inventory.xlsx", excel_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers,
    )
    assert res_upload_xlsx.status_code == 201
    xlsx_meta = res_upload_xlsx.json()
    xlsx_dataset_id = xlsx_meta["id"]
    assert xlsx_meta["sheets"] == ["Customers", "Products"]
    assert xlsx_meta["active_sheet"] == "Customers"

    # =========================================================================
    # Step 2: Inspect and page through data
    # =========================================================================
    res_preview_p1 = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/preview?page=1&page_size=5",
        headers=headers,
    )
    assert res_preview_p1.status_code == 200
    p1_data = res_preview_p1.json()
    assert len(p1_data["rows"]) == 5
    assert p1_data["total_pages"] == 4
    assert p1_data["total_rows"] == 20

    res_preview_p2 = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/preview?page=2&page_size=5",
        headers=headers,
    )
    assert res_preview_p2.status_code == 200
    p2_data = res_preview_p2.json()
    assert len(p2_data["rows"]) == 5
    assert p2_data["rows"][0]["sales"] != p1_data["rows"][0]["sales"]

    # =========================================================================
    # Step 3: Switch sheet on Excel dataset
    # =========================================================================
    res_switch_sheet = client.post(
        f"/api/v1/datasets/{xlsx_dataset_id}/select-sheet",
        json={"sheet_name": "Products"},
        headers=headers,
    )
    assert res_switch_sheet.status_code == 200
    switched_meta = res_switch_sheet.json()
    assert switched_meta["active_sheet"] == "Products"
    assert switched_meta["row_count"] == 2

    # =========================================================================
    # Step 4: Review Automated Profiling & Data Quality
    # =========================================================================
    res_profile = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/profile",
        headers=headers,
    )
    assert res_profile.status_code == 200
    profile_data = res_profile.json()
    assert profile_data["row_count"] == 20
    assert profile_data["completeness_percentage"] == 100.0
    assert profile_data["health_score"] >= 80.0
    assert len(profile_data["columns"]) == 5

    # Verify column statistics
    sales_profile = next(c for c in profile_data["columns"] if c["name"] == "sales")
    assert sales_profile["semantic_type"] == "numeric"
    assert sales_profile["numeric_stats"]["mean"] > 0

    # =========================================================================
    # Step 5: Chart Recommendations & Data Retrieval
    # =========================================================================
    res_recs = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/charts/recommendations",
        headers=headers,
    )
    assert res_recs.status_code == 200
    recs = res_recs.json()["recommendations"]
    assert len(recs) >= 3

    # Generate aggregated Bar Chart data
    res_chart = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/charts/data",
        json={
            "chart_type": "bar",
            "x_column": "category",
            "y_column": "sales",
            "aggregation": "sum",
        },
        headers=headers,
    )
    assert res_chart.status_code == 200
    chart_data = res_chart.json()
    assert len(chart_data["series"]) >= 1
    assert "y" in chart_data["series"][0]
    assert "x" in chart_data["series"][0]
    assert len(chart_data["series"][0]["x"]) > 0

    # =========================================================================
    # Step 6: Natural Language Analyst Questions
    # =========================================================================
    # Category question
    res_nlq_cat = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/query",
        json={"question": "Which category has the highest total sales?"},
        headers=headers,
    )
    assert res_nlq_cat.status_code == 200
    nlq_cat_data = res_nlq_cat.json()
    assert nlq_cat_data["status"] == "success"
    assert "category" in nlq_cat_data["columns_used"] or "sales" in nlq_cat_data["columns_used"]
    assert nlq_cat_data["table_data"] is not None

    # Correlation question
    res_nlq_corr = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/query",
        json={"question": "Are sales and units correlated?"},
        headers=headers,
    )
    assert res_nlq_corr.status_code == 200
    assert res_nlq_corr.json()["status"] == "success"

    # =========================================================================
    # Step 7: Advanced Statistical Analysis & Forecasting
    # =========================================================================
    # 7.1 Pearson & Spearman Correlation
    res_corr = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/analysis/correlation",
        json={"columns": ["sales", "units"], "method": "pearson"},
        headers=headers,
    )
    assert res_corr.status_code == 200
    corr_data = res_corr.json()
    assert len(corr_data["pairs"]) == 1
    assert "coefficient" in corr_data["pairs"][0]
    assert "p_value" in corr_data["pairs"][0]

    # 7.2 Grouped Summary & Student's t-test
    res_group = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/analysis/group-summary",
        json={"group_column": "store", "target_column": "sales"},
        headers=headers,
    )
    assert res_group.status_code == 200
    group_data = res_group.json()
    assert len(group_data["groups"]) == 2  # Store_A and Store_B
    assert group_data["statistical_test"] is not None
    assert "Student's t-test" in group_data["statistical_test"]["test_name"]

    # 7.3 Chronological Trend Detection
    res_trend = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/analysis/trends",
        json={"date_column": "date", "target_column": "sales", "time_granularity": "month"},
        headers=headers,
    )
    assert res_trend.status_code == 200
    trend_data = res_trend.json()
    assert trend_data["metrics"]["direction"] in ["Upward", "Downward", "Stationary"]
    assert len(trend_data["data_points"]) >= 5

    # 7.4 Time-Series Forecasting with Out-of-Time Evaluation
    res_forecast = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/analysis/forecast",
        json={
            "date_column": "date",
            "target_column": "sales",
            "horizon": 3,
            "time_granularity": "month",
            "model_type": "holt_linear",
            "holdout_periods": 2,
        },
        headers=headers,
    )
    assert res_forecast.status_code == 200
    forecast_data = res_forecast.json()
    assert len(forecast_data["forecast"]) == 3
    assert forecast_data["evaluation"]["mae"] >= 0
    assert "uncertainty_notice" in forecast_data

    # =========================================================================
    # Step 8: Multi-Format Exports
    # =========================================================================
    # 8.1 Clean CSV Export
    res_export_csv = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/export/csv?columns=category,sales&limit=5",
        headers=headers,
    )
    assert res_export_csv.status_code == 200
    assert res_export_csv.headers["content-type"].startswith("text/csv")
    csv_text = res_export_csv.text
    assert "category,sales" in csv_text
    assert len(csv_text.strip().split("\n")) == 6  # header + 5 rows

    # 8.2 Styled Multi-Sheet Excel Export
    res_export_xlsx = client.get(
        f"/api/v1/datasets/{csv_dataset_id}/export/excel?include_summary=true",
        headers=headers,
    )
    assert res_export_xlsx.status_code == 200
    assert "openxmlformats" in res_export_xlsx.headers["content-type"]
    assert len(res_export_xlsx.content) > 1000

    # 8.3 Executive PDF Report Generation
    res_export_pdf = client.post(
        f"/api/v1/datasets/{csv_dataset_id}/export/pdf",
        json={
            "title": "Comprehensive E2E Retail Audit",
            "include_summary": True,
            "include_profiling": True,
            "include_correlations": True,
            "include_quality_warnings": True,
        },
        headers=headers,
    )
    assert res_export_pdf.status_code == 200
    assert res_export_pdf.headers["content-type"] == "application/pdf"
    assert res_export_pdf.content.startswith(b"%PDF")

    # 8.4 Arbitrary Table Export
    res_export_table = client.post(
        "/api/v1/datasets/exports/table",
        json={
            "format": "csv",
            "title": "Ad-Hoc Table",
            "columns": ["Col_A", "Col_B"],
            "rows": [["Val1", 100], ["Val2", 200]],
            "filename": "adhoc_table",
        },
        headers=headers,
    )
    assert res_export_table.status_code == 200
    assert "Col_A,Col_B" in res_export_table.text

    # =========================================================================
    # Step 9: Dataset Deletion and Access Revocation
    # =========================================================================
    res_delete = client.delete(
        f"/api/v1/datasets/{csv_dataset_id}",
        headers=headers,
    )
    assert res_delete.status_code == 200
    assert res_delete.json()["success"] is True

    # Verify that dataset can no longer be retrieved, previewed, profiled, queried, or exported
    assert client.get(f"/api/v1/datasets/{csv_dataset_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/datasets/{csv_dataset_id}/preview", headers=headers).status_code == 404
    assert client.get(f"/api/v1/datasets/{csv_dataset_id}/profile", headers=headers).status_code == 404
    assert client.get(f"/api/v1/datasets/{csv_dataset_id}/export/csv", headers=headers).status_code == 404
    assert client.get(f"/api/v1/datasets/{csv_dataset_id}/export/excel", headers=headers).status_code == 404
    assert client.post(f"/api/v1/datasets/{csv_dataset_id}/export/pdf", json={}, headers=headers).status_code == 404

    # =========================================================================
    # Step 10: Security Boundary & Path Traversal Verification
    # =========================================================================
    # Cross-session isolation
    other_headers = {"X-Session-ID": "session_other_user_999"}
    assert client.get(f"/api/v1/datasets/{xlsx_dataset_id}", headers=other_headers).status_code == 404

    # Path traversal attack in header
    traversal_headers = {"X-Session-ID": "../../../etc"}
    assert client.get("/api/v1/datasets", headers=traversal_headers).status_code == 400

    # Clean up second dataset
    client.delete(f"/api/v1/datasets/{xlsx_dataset_id}", headers=headers)
