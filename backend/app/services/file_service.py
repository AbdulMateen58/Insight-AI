import json
import math
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Tuple

import duckdb
import numpy as np
import openpyxl
import pandas as pd
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.core.logging import logger
from app.core.security import get_session_dir
from app.models.schemas import (
    ColumnMeta,
    DatasetMetadata,
    DatasetPreviewResponse,
)

# Supported extensions
ALLOWED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}
CHUNK_SIZE = 1024 * 1024  # 1MB chunks for streaming


def sanitize_filename(filename: str) -> str:
    """Sanitizes filename, stripping illegal characters and directory separators."""
    base_name = os.path.basename(filename)
    clean_name = re.sub(r'[^\w\-_\. ]', '_', base_name)
    return clean_name.strip() or "uploaded_dataset"


def infer_column_type(series: pd.Series) -> str:
    """Infers user-friendly data type for a Pandas series."""
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    # Try sample parse for strings that might be datetimes
    non_nulls = series.dropna()
    if len(non_nulls) > 0 and len(non_nulls) <= 1000:
        sample_str = str(non_nulls.iloc[0])
        if len(sample_str) >= 8 and any(char in sample_str for char in ["-", "/", ":"]):
            try:
                pd.to_datetime(non_nulls.head(20), format="mixed", errors="raise")
                return "datetime"
            except Exception:
                pass

    return "string"


def extract_column_metadata(df: pd.DataFrame) -> List[ColumnMeta]:
    """Generates column metadata list with inferred types, null counts, and sample values."""
    columns: List[ColumnMeta] = []
    for col_name in df.columns:
        series = df[col_name]
        col_type = infer_column_type(series)
        null_count = int(series.isna().sum())

        # Collect up to 3 non-null sample values converted to JSON primitives
        samples: List[Any] = []
        for val in series.dropna().head(3):
            if pd.isna(val):
                continue
            if isinstance(val, (np.integer, int)):
                samples.append(int(val))
            elif isinstance(val, (np.floating, float)):
                samples.append(round(float(val), 4))
            elif isinstance(val, (datetime, pd.Timestamp)):
                samples.append(val.isoformat())
            else:
                samples.append(str(val))

        columns.append(
            ColumnMeta(
                name=str(col_name),
                inferred_type=col_type,
                null_count=null_count,
                sample_values=samples,
            )
        )
    return columns


def save_df_to_parquet(df: pd.DataFrame, parquet_path: Path):
    """
    Saves a DataFrame to Parquet format using DuckDB's high-performance native C++ engine,
    with Pandas to_parquet as a fallback.
    """
    escaped_path = str(parquet_path).replace("\\", "/")
    try:
        con = duckdb.connect(":memory:")
        con.register("df_export_view", df)
        con.execute(f"COPY df_export_view TO '{escaped_path}' (FORMAT PARQUET, COMPRESSION SNAPPY)")
        con.close()
    except Exception as duck_err:
        logger.warning(f"DuckDB Parquet export failed ({duck_err}), falling back to Pandas...")
        df_clean = df.copy()
        for col in df_clean.columns:
            if df_clean[col].dtype == object:
                df_clean[col] = df_clean[col].astype(str).replace({"nan": None, "None": None})
        df_clean.to_parquet(parquet_path, index=False, compression="snappy")


class FileService:
    @staticmethod
    def get_datasets_base_dir(session_id: str) -> Path:
        """Returns the isolated datasets directory for a session."""
        session_dir = get_session_dir(session_id)
        datasets_dir = session_dir / "datasets"
        datasets_dir.mkdir(parents=True, exist_ok=True)
        return datasets_dir

    @staticmethod
    def get_dataset_dir(session_id: str, dataset_id: str) -> Path:
        """Resolves and validates a specific dataset folder."""
        base_dir = FileService.get_datasets_base_dir(session_id)
        dataset_dir = (base_dir / dataset_id).resolve()
        if not dataset_dir.is_relative_to(base_dir):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Path traversal violation: dataset directory escapes session sandbox.",
            )
        return dataset_dir

    @classmethod
    def get_dataset_parquet_path(
        cls, session_id: str, dataset_id: str, use_cleaned: Optional[bool] = None
    ) -> Path:
        """
        Resolves the appropriate Parquet file (raw or cleaned).
        If use_cleaned is None, checks active_version.txt in dataset directory.
        """
        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        raw_path = dataset_dir / "data.parquet"

        if use_cleaned is True:
            if cleaned_path.exists():
                return cleaned_path
            return raw_path
        elif use_cleaned is False:
            return raw_path

        active_file = dataset_dir / "active_version.txt"
        if active_file.exists():
            try:
                if active_file.read_text(encoding="utf-8").strip() == "cleaned" and cleaned_path.exists():
                    return cleaned_path
            except Exception:
                pass

        return raw_path

    @classmethod
    async def save_and_ingest(
        cls, session_id: str, file: UploadFile
    ) -> DatasetMetadata:
        """
        Streams uploaded file to disk with strict size enforcement (default 50MB),
        validates content, parses schema, and saves as optimized Apache Parquet.
        """
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing filename in upload payload.",
            )

        sanitized_name = sanitize_filename(file.filename)
        ext = os.path.splitext(sanitized_name)[1].lower()

        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. Supported formats: CSV, TSV, XLSX, XLS.",
            )

        dataset_id = str(uuid.uuid4())
        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)
        dataset_dir.mkdir(parents=True, exist_ok=True)

        source_file_path = dataset_dir / f"source{ext}"
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        total_bytes = 0

        # Safe streaming write to avoid full memory duplication
        try:
            with open(source_file_path, "wb") as out_file:
                while True:
                    chunk = await file.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise HTTPException(
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE
                            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
                            else status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=f"File exceeds maximum upload limit of {settings.MAX_UPLOAD_SIZE_MB}MB.",
                        )
                    out_file.write(chunk)
        except Exception:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            raise

        if total_bytes == 0:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty (0 bytes).",
            )

        # Parse and convert to Parquet
        try:
            df, active_sheet, sheets = cls._parse_source_file(source_file_path, ext)
        except HTTPException:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            raise
        except Exception as e:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            logger.warning(f"File parsing error for {sanitized_name}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to parse file '{sanitized_name}'. Ensure it is a valid, uncorrupted CSV or Excel file.",
            )

        if df.shape[1] == 0:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dataset contains no columns.",
            )

        # Ensure column names are unique and strings
        df.columns = [str(c).strip() for c in df.columns]

        # Extract column schema metadata
        columns = extract_column_metadata(df)

        # Persist as Parquet for sub-second DuckDB query execution
        parquet_path = dataset_dir / "data.parquet"
        try:
            save_df_to_parquet(df, parquet_path)
        except Exception as e:
            shutil.rmtree(dataset_dir, ignore_errors=True)
            logger.error(f"Failed to write Parquet for {sanitized_name}: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal error converting dataset to high-performance Parquet format.",
            )

        display_name = os.path.splitext(sanitized_name)[0]
        metadata = DatasetMetadata(
            id=dataset_id,
            session_id=session_id,
            name=display_name,
            original_filename=sanitized_name,
            file_type=ext.replace(".", ""),
            size_bytes=total_bytes,
            created_at=datetime.utcnow().isoformat(),
            active_sheet=active_sheet,
            sheets=sheets,
            row_count=int(df.shape[0]),
            column_count=int(df.shape[1]),
            columns=columns,
        )

        # Save metadata.json
        metadata_path = dataset_dir / "metadata.json"
        with open(metadata_path, "w", encoding="utf-8") as f:
            f.write(metadata.model_dump_json(indent=2))

        logger.info(
            f"Successfully ingested dataset '{sanitized_name}' ({dataset_id}) for session '{session_id}': {df.shape[0]} rows, {df.shape[1]} columns."
        )
        return metadata

    @classmethod
    def _parse_source_file(
        cls, file_path: Path, ext: str
    ) -> Tuple[pd.DataFrame, Optional[str], List[str]]:
        """Parses CSV, TSV, or Excel file into a Pandas DataFrame."""
        active_sheet: Optional[str] = None
        sheets: List[str] = []

        if ext in [".csv", ".tsv"]:
            sep = "\t" if ext == ".tsv" else None
            try:
                # Try auto-detect delimiter or fallback to comma
                df = pd.read_csv(
                    file_path,
                    sep=sep,
                    engine="python" if sep is None else "c",
                    encoding_errors="replace",
                )
            except Exception as e:
                logger.warning(f"CSV read failure: {e}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Corrupted or malformed CSV file. Failed to parse rows.",
                )
            return df, None, []

        elif ext in [".xlsx", ".xls"]:
            try:
                wb = openpyxl.load_workbook(filename=str(file_path), read_only=True)
                sheets = wb.sheetnames
                wb.close()
            except Exception as e:
                logger.warning(f"Excel workbook validation failure: {e}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Corrupted or unreadable Excel workbook.",
                )

            if not sheets:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Excel file contains no accessible worksheets.",
                )

            active_sheet = sheets[0]
            try:
                df = pd.read_excel(
                    file_path,
                    sheet_name=active_sheet,
                    engine="openpyxl",
                )
            except Exception as e:
                logger.warning(f"Excel sheet reading failure: {e}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Failed to read worksheet '{active_sheet}'.",
                )
            return df, active_sheet, sheets

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '{ext}'.",
        )

    @classmethod
    def list_datasets(cls, session_id: str) -> List[DatasetMetadata]:
        """Lists all datasets belonging to the active session."""
        datasets_dir = cls.get_datasets_base_dir(session_id)
        results: List[DatasetMetadata] = []

        if not datasets_dir.exists():
            return results

        for child in datasets_dir.iterdir():
            if child.is_dir():
                meta_file = child / "metadata.json"
                if meta_file.exists():
                    try:
                        with open(meta_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            results.append(DatasetMetadata(**data))
                    except Exception as e:
                        logger.warning(f"Failed to read metadata for {child.name}: {e}")

        # Sort by created_at descending (newest first)
        results.sort(key=lambda d: d.created_at, reverse=True)
        return results

    @classmethod
    def get_dataset(cls, session_id: str, dataset_id: str) -> DatasetMetadata:
        """Retrieves metadata for a specific dataset within the active session."""
        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)
        meta_file = dataset_dir / "metadata.json"

        if not meta_file.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )

        with open(meta_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return DatasetMetadata(**data)

    @classmethod
    def get_preview(
        cls,
        session_id: str,
        dataset_id: str,
        page: int = 1,
        page_size: int = 50,
        use_cleaned: Optional[bool] = None,
    ) -> DatasetPreviewResponse:
        """
        Retrieves paginated row preview from the high-performance Parquet storage
        using in-process DuckDB for sub-millisecond execution.
        """
        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 50
        if page_size > 500:
            page_size = 500

        meta = cls.get_dataset(session_id, dataset_id)
        parquet_path = cls.get_dataset_parquet_path(session_id, dataset_id, use_cleaned=use_cleaned)

        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Dataset data file is missing.",
            )

        offset = (page - 1) * page_size

        try:
            con = duckdb.connect(":memory:")
            # Path safe formatting for DuckDB
            escaped_path = str(parquet_path).replace("\\", "/")
            total_rows = con.execute(f"SELECT count(*) FROM read_parquet('{escaped_path}')").fetchone()[0]
            total_pages = max(1, math.ceil(total_rows / page_size))
            query = f"SELECT * FROM read_parquet('{escaped_path}') LIMIT {page_size} OFFSET {offset}"
            df_slice = con.execute(query).df()
            con.close()

            # Handle NaN / None for valid JSON serialization
            clean_rows = df_slice.replace({np.nan: None}).to_dict(orient="records")
        except Exception as e:
            logger.error(f"DuckDB preview read error for {dataset_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to query preview rows from parquet store.",
            )

        return DatasetPreviewResponse(
            dataset_id=dataset_id,
            name=meta.name,
            page=page,
            page_size=page_size,
            total_rows=total_rows,
            total_pages=total_pages,
            columns=meta.columns,
            rows=clean_rows,
        )

    @classmethod
    def select_sheet(
        cls, session_id: str, dataset_id: str, sheet_name: str
    ) -> DatasetMetadata:
        """
        Switches the active worksheet for an Excel dataset, re-computes schema,
        and regenerates the Parquet storage without re-uploading.
        """
        meta = cls.get_dataset(session_id, dataset_id)

        if meta.file_type not in ["xlsx", "xls"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Worksheet selection is only supported for Excel workbooks.",
            )

        if sheet_name not in meta.sheets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Worksheet '{sheet_name}' not found. Available sheets: {', '.join(meta.sheets)}",
            )

        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)
        source_path = dataset_dir / f"source.{meta.file_type}"

        if not source_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Source Excel file missing from session storage.",
            )

        try:
            df = pd.read_excel(source_path, sheet_name=sheet_name, engine="openpyxl")
        except Exception as e:
            logger.warning(f"Failed to read sheet '{sheet_name}': {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to parse worksheet '{sheet_name}'.",
            )

        if df.shape[1] == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Worksheet '{sheet_name}' contains no columns.",
            )

        df.columns = [str(c).strip() for c in df.columns]
        columns = extract_column_metadata(df)

        parquet_path = dataset_dir / "data.parquet"
        save_df_to_parquet(df, parquet_path)

        # Update metadata
        meta.active_sheet = sheet_name
        meta.row_count = int(df.shape[0])
        meta.column_count = int(df.shape[1])
        meta.columns = columns

        metadata_path = dataset_dir / "metadata.json"
        with open(metadata_path, "w", encoding="utf-8") as f:
            f.write(meta.model_dump_json(indent=2))

        # Invalidate any cached profile for previous worksheet
        profile_cache = dataset_dir / "profile.json"
        if profile_cache.exists():
            profile_cache.unlink()

        logger.info(f"Switched dataset {dataset_id} to sheet '{sheet_name}'.")
        return meta

    @classmethod
    def update_dataset(
        cls, session_id: str, dataset_id: str, name: str
    ) -> DatasetMetadata:
        """Updates the user-facing display name of a dataset."""
        meta = cls.get_dataset(session_id, dataset_id)
        meta.name = name.strip() or meta.name

        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)
        metadata_path = dataset_dir / "metadata.json"
        with open(metadata_path, "w", encoding="utf-8") as f:
            f.write(meta.model_dump_json(indent=2))

        return meta

    @classmethod
    def delete_dataset(cls, session_id: str, dataset_id: str) -> bool:
        """Permanently purges a dataset and its storage files."""
        dataset_dir = cls.get_dataset_dir(session_id, dataset_id)

        if not dataset_dir.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' not found.",
            )

        shutil.rmtree(dataset_dir, ignore_errors=True)
        logger.info(f"Purged dataset '{dataset_id}' for session '{session_id}'.")
        return True
