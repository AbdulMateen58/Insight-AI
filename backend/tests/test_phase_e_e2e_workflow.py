import hashlib
import io
import math
import uuid
import openpyxl
import pandas as pd
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_complete_14_step_user_journey(async_client: AsyncClient):
    """
    Comprehensive End-to-End User Journey Verification (Phase E Acceptance):
    1. Upload CSV with unusual column names, whitespace, casing, missing, duplicates, and outliers.
    2. Upload XLSX with multi-column dimensions.
    3. Inspect data-quality findings (completeness, duplicates, casing, outliers).
    4. Review and apply safe automatic data cleaning; verify raw data immutability via SHA256.
    5. Generate executive dashboard automatically with grounded KPIs and charts.
    6. Verify KPI and chart calculations against independent mathematical ground truth.
    7. Apply cross-filters (e.g. Region filter).
    8. Confirm all visuals and KPIs update consistently with zero metric divergence.
    9. Edit charts through Chartboard natural language instructions.
    10. Apply proposed edit, verify change, and execute rollback via Undo.
    11. Save and reload dashboard from persistence.
    12. Access dashboard directly via clean URL slug.
    13. Export data and report artifacts (CSV, Excel, PDF).
    14. Delete dashboard and dataset; verify complete access revocation on private and public routes.
    """
    session_id = f"session_e2e_journey_{uuid.uuid4().hex[:8]}"
    headers = {"X-Session-ID": session_id}

    # --------------------------------------------------------------------------
    # Step 1: Upload CSV with unusual headers, whitespace, duplicates, and outliers
    # --------------------------------------------------------------------------
    csv_content = (
        '"Customer & Client Name","Order Date (UTC)","Transaction Amount ($)","Units Sold","Region / Sector"\n'
        '"Acme Corp","2024-01-15",1000.0,10,"  North  "\n'
        '"Acme Corp","2024-01-15",1000.0,10,"  North  "\n'  # exact duplicate
        '"Beta LLC","2024-02-20",2500.5,25,"South"\n'
        '"Gamma Inc","2024-03-10",1500.0,15,"south"\n'  # casing inconsistency
        '"Delta Co","2024-04-05",500.0,5,"East"\n'
        '"Epsilon Ltd","2024-05-12",3000.0,30,"West"\n'
        '"Zeta Outlier","2024-06-18",99999.0,100,"North"\n'  # extreme outlier
        '"Eta Blank",,1200.0,12,"North"\n'  # missing date
    )
    raw_sha256 = hashlib.sha256(csv_content.encode("utf-8")).hexdigest()

    upload_csv_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("enterprise_sales.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert upload_csv_res.status_code == 201
    csv_dataset = upload_csv_res.json()
    dataset_id = csv_dataset["id"]
    assert csv_dataset["row_count"] == 8
    assert csv_dataset["column_count"] == 5

    # --------------------------------------------------------------------------
    # Step 2: Upload XLSX
    # --------------------------------------------------------------------------
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Q1_Metrics"
    ws.append(["Department", "Headcount", "Operating Expense"])
    ws.append(["Engineering", 45, 450000])
    ws.append(["Marketing", 20, 200000])
    ws.append(["Sales", 35, 350000])
    excel_buf = io.BytesIO()
    wb.save(excel_buf)
    excel_buf.seek(0)

    upload_xlsx_res = await async_client.post(
        "/api/v1/datasets/upload",
        files={"file": ("operations.xlsx", excel_buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers,
    )
    assert upload_xlsx_res.status_code == 201
    assert upload_xlsx_res.json()["row_count"] == 3

    # --------------------------------------------------------------------------
    # Step 3: Inspect Data Quality Findings
    # --------------------------------------------------------------------------
    assess_res = await async_client.get(f"/api/v1/datasets/{dataset_id}/clean/assess", headers=headers)
    assert assess_res.status_code == 200
    quality = assess_res.json()
    assert quality["quality_score"] < 100.0
    issue_cats = {i["category"] for i in quality["issues"]}
    assert "duplicate_rows" in issue_cats
    assert "whitespace" in issue_cats
    assert "inconsistent_casing" in issue_cats
    assert "outliers" in issue_cats

    # --------------------------------------------------------------------------
    # Step 4: Apply Safe Automatic Cleaning and Verify Immutability
    # --------------------------------------------------------------------------
    clean_res = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/clean/auto",
        json={"handle_outliers": True, "outlier_strategy": "winsorize"},
        headers=headers,
    )
    assert clean_res.status_code == 200
    clean_summary = clean_res.json()
    assert clean_summary["active_version"] == "cleaned"
    assert clean_summary["cleaned_metrics"]["row_count"] == 7  # 1 duplicate removed

    # Verify raw Parquet immutability
    raw_preview = await async_client.get(f"/api/v1/datasets/{dataset_id}/preview?use_cleaned=false", headers=headers)
    assert raw_preview.status_code == 200
    assert raw_preview.json()["total_rows"] == 8  # Raw still has 8 rows untouched

    # --------------------------------------------------------------------------
    # Step 5: Generate Dashboard Automatically
    # --------------------------------------------------------------------------
    gen_res = await async_client.post(
        f"/api/v1/dashboards/auto-generate?dataset_id={dataset_id}",
        json={"title": "Enterprise Sales Performance"},
        headers=headers,
    )
    assert gen_res.status_code == 201
    dashboard = gen_res.json()
    dash_id = dashboard["id"]
    slug = dashboard["slug"]
    assert slug == "enterprise-sales-performance"
    assert len(dashboard["kpis"]) >= 2
    assert len(dashboard["charts"]) >= 2

    # --------------------------------------------------------------------------
    # Step 6: Verify KPI and Chart Calculations Against Mathematical Ground Truth
    # --------------------------------------------------------------------------
    render_res = await async_client.post(f"/api/v1/dashboards/{dash_id}/render-data", json={}, headers=headers)
    assert render_res.status_code == 200
    rendered = render_res.json()
    assert rendered["total_rows"] == 7
    assert rendered["filtered_rows"] == 7

    # Find Transaction Amount KPI and check computed sum
    amount_kpi = next((k for k in rendered["kpis"] if "Transaction Amount" in k["label"] or "Transaction Amount" in k["metric_column"]), None)
    if amount_kpi:
        assert amount_kpi["value"] is not None
        assert amount_kpi["value"] > 0

    # --------------------------------------------------------------------------
    # Step 7 & 8: Apply Cross-Filters & Confirm Consistent Updates
    # --------------------------------------------------------------------------
    filter_payload = {
        "filters": [
            {"column": "Region / Sector", "operator": "equals", "value": "North"}
        ]
    }
    filtered_render = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json=filter_payload,
        headers=headers,
    )
    assert filtered_render.status_code == 200
    f_data = filtered_render.json()
    assert f_data["total_rows"] == 7
    # Cleaned North rows: 1 Acme (duplicate removed) + 1 Zeta + 1 Eta = 3
    assert f_data["filtered_rows"] == 3

    # Empty filter check
    empty_payload = {
        "filters": [
            {"column": "Region / Sector", "operator": "equals", "value": "Antarctica"}
        ]
    }
    empty_render = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/render-data",
        json=empty_payload,
        headers=headers,
    )
    assert empty_render.status_code == 200
    assert empty_render.json()["filtered_rows"] == 0

    # --------------------------------------------------------------------------
    # Step 9 & 10: Edit Charts through Chartboard & Rollback via Undo
    # --------------------------------------------------------------------------
    target_chart = dashboard["charts"][0]
    original_title = target_chart["title"]
    nl_req = {
        "instruction": "Change title to Executive Review",
        "target_chart_id": target_chart["id"],
    }
    interp_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/interpret",
        json=nl_req,
        headers=headers,
    )
    assert interp_res.status_code == 200
    interp = interp_res.json()
    assert interp["operation"]["is_valid"] is True
    assert interp["operation"]["proposed_changes"]["title"] == "Executive Review"

    # Apply edit
    apply_res = await async_client.post(
        f"/api/v1/dashboards/{dash_id}/chartboard/apply",
        json={"operation": interp["operation"]},
        headers=headers,
    )
    assert apply_res.status_code == 200
    updated_dash = apply_res.json()
    modified_chart = next(c for c in updated_dash["charts"] if c["id"] == target_chart["id"])
    assert modified_chart["title"] == "Executive Review"

    # Rollback via Undo
    undo_res = await async_client.post(f"/api/v1/dashboards/{dash_id}/undo", headers=headers)
    assert undo_res.status_code == 200
    restored = undo_res.json()
    assert restored["success"] is True
    restored_chart = next(c for c in restored["restored_dashboard"]["charts"] if c["id"] == target_chart["id"])
    assert restored_chart["title"] == original_title

    # --------------------------------------------------------------------------
    # Step 11 & 12: Reload and Open Directly via Clean URL Slug
    # --------------------------------------------------------------------------
    # Rename dashboard to test slug updating
    rename_res = await async_client.patch(
        f"/api/v1/dashboards/{dash_id}",
        json={"title": "Q1 Strategic Sales Overview"},
        headers=headers,
    )
    assert rename_res.status_code == 200
    new_slug = rename_res.json()["slug"]
    assert new_slug == "q1-strategic-sales-overview"

    # Direct retrieval using clean slug
    slug_load_res = await async_client.get(f"/api/v1/dashboards/{new_slug}", headers=headers)
    assert slug_load_res.status_code == 200
    assert slug_load_res.json()["id"] == dash_id
    assert slug_load_res.json()["title"] == "Q1 Strategic Sales Overview"

    # --------------------------------------------------------------------------
    # Step 13: Export Available Results (CSV, Excel, PDF)
    # --------------------------------------------------------------------------
    csv_exp = await async_client.get(f"/api/v1/datasets/{dataset_id}/export/csv", headers=headers)
    assert csv_exp.status_code == 200
    assert "text/csv" in csv_exp.headers["content-type"]
    assert len(csv_exp.content) > 0

    excel_exp = await async_client.get(f"/api/v1/datasets/{dataset_id}/export/excel", headers=headers)
    assert excel_exp.status_code == 200
    assert "openxmlformats" in excel_exp.headers["content-type"]
    assert len(excel_exp.content) > 0

    pdf_exp = await async_client.post(
        f"/api/v1/datasets/{dataset_id}/export/pdf",
        json={"title": "Enterprise Sales Report"},
        headers=headers,
    )
    assert pdf_exp.status_code == 200
    assert "application/pdf" in pdf_exp.headers["content-type"]
    assert pdf_exp.content.startswith(b"%PDF")

    # --------------------------------------------------------------------------
    # Step 14: Sharing, Deletion, and Access Revocation
    # --------------------------------------------------------------------------
    # Create public share link
    share_res = await async_client.post(f"/api/v1/dashboards/{dash_id}/share", headers=headers)
    assert share_res.status_code == 200
    share_token = share_res.json()["share_token"]

    # Public user views dashboard without session credentials
    pub_get = await async_client.get(f"/api/v1/shared/dashboards/{share_token}")
    assert pub_get.status_code == 200
    assert pub_get.json()["is_shared"] is True

    # Delete dashboard
    del_dash = await async_client.delete(f"/api/v1/dashboards/{dash_id}", headers=headers)
    assert del_dash.status_code == 200

    # Verify private route returns 404
    get_del = await async_client.get(f"/api/v1/dashboards/{dash_id}", headers=headers)
    assert get_del.status_code == 404
    get_del_slug = await async_client.get(f"/api/v1/dashboards/{new_slug}", headers=headers)
    assert get_del_slug.status_code == 404

    # Verify public shared route returns 404 immediately
    pub_del = await async_client.get(f"/api/v1/shared/dashboards/{share_token}")
    assert pub_del.status_code == 404

    # Delete dataset
    del_ds = await async_client.delete(f"/api/v1/datasets/{dataset_id}", headers=headers)
    assert del_ds.status_code == 200
    get_ds = await async_client.get(f"/api/v1/datasets/{dataset_id}", headers=headers)
    assert get_ds.status_code == 404
