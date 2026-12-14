"""
Contact Import, Normalization, Deduplication & Merge Preview Pipeline.

Keeps parsing, validation, and deduplication strictly separate from database mutation.
Never mutates the database before explicit operator confirmation.
"""

import csv
import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple


def normalize_phone(raw: str) -> str:
    """Normalizes a phone number to digits-only E.164-compatible form (no leading +)."""
    if not raw:
        return ""
    s = str(raw).strip()
    digits = re.sub(r"[^\d]", "", s)
    if len(digits) < 7 or len(digits) > 15:
        return ""
    return digits


def normalize_email(raw: str) -> str:
    if not raw:
        return ""
    s = str(raw).strip().lower()
    if "@" in s and "." in s.split("@")[-1]:
        return s
    return ""


def normalize_display_name(raw: str) -> str:
    if not raw:
        return ""
    return " ".join(str(raw).strip().split())


def parse_csv_bytes(data: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    headers = list(reader.fieldnames or [])
    rows = [dict(r) for r in reader]
    return headers, rows


def parse_xlsx_bytes(data: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        raw_headers = next(rows_iter)
    except StopIteration:
        return [], []
    headers = [str(h).strip() if h is not None else f"col_{i}" for i, h in enumerate(raw_headers)]
    rows: List[Dict[str, str]] = []
    for r in rows_iter:
        if all(v is None or str(v).strip() == "" for v in r):
            continue
        row_dict = {headers[i]: (str(r[i]).strip() if i < len(r) and r[i] is not None else "") for i in range(len(headers))}
        rows.append(row_dict)
    wb.close()
    return headers, rows


def preview_contact_import(
    rows: List[Dict[str, Any]],
    column_mapping: Dict[str, str],
    existing_contacts: List[Dict[str, Any]],
    suppressed_phones: Optional[set] = None,
    default_group: str = "Default",
    default_consent_status: str = "opted_in",
    default_consent_source: str = "csv_import",
) -> Dict[str, Any]:
    """
    Normalizes, validates, deduplicates, and classifies rows into:
    - valid_new: ready to insert
    - existing_merges: matches an existing contact by normalized channel identity
    - duplicates_in_file: duplicate channel identity within the import batch
    - invalid_rows: missing/invalid channel identity
    - suppressed_rows: matches global suppression list
    """
    suppressed_phones = suppressed_phones or set()
    existing_by_phone = {normalize_phone(c.get("phone", "")): c for c in existing_contacts if normalize_phone(c.get("phone", ""))}
    existing_by_tg = {str(c.get("telegram_chat_id", "")).strip(): c for c in existing_contacts if str(c.get("telegram_chat_id", "")).strip()}

    seen_phones = set()
    seen_tg = set()

    valid_new: List[Dict[str, Any]] = []
    existing_merges: List[Dict[str, Any]] = []
    duplicates_in_file: List[Dict[str, Any]] = []
    invalid_rows: List[Dict[str, Any]] = []
    suppressed_rows: List[Dict[str, Any]] = []

    name_col = column_mapping.get("name", "name")
    phone_col = column_mapping.get("phone", "phone")
    email_col = column_mapping.get("email", "email")
    tg_col = column_mapping.get("telegram_chat_id", "telegram_chat_id")
    group_col = column_mapping.get("group_name", "group_name")
    tags_col = column_mapping.get("tags", "tags")

    for idx, raw in enumerate(rows, start=1):
        raw_phone = raw.get(phone_col, "")
        norm_phone = normalize_phone(raw_phone)
        tg_id = str(raw.get(tg_col, "") or "").strip()
        disp_name = normalize_display_name(raw.get(name_col, "")) or norm_phone or tg_id
        email = normalize_email(raw.get(email_col, ""))
        group_name = str(raw.get(group_col, "") or "").strip() or default_group
        raw_tags = str(raw.get(tags_col, "") or "").strip()
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()] if raw_tags else []

        if not norm_phone and not tg_id:
            invalid_rows.append({"row_index": idx, "raw": raw, "reason": "Missing valid phone number or Telegram chat_id"})
            continue

        # Deduplicate by normalized channel identity (not display name)
        if norm_phone and norm_phone in seen_phones:
            duplicates_in_file.append({"row_index": idx, "phone": norm_phone, "name": disp_name, "reason": "Duplicate phone in file"})
            continue
        if not norm_phone and tg_id and tg_id in seen_tg:
            duplicates_in_file.append({"row_index": idx, "telegram_chat_id": tg_id, "name": disp_name, "reason": "Duplicate telegram_chat_id in file"})
            continue

        if norm_phone:
            seen_phones.add(norm_phone)
        if tg_id:
            seen_tg.add(tg_id)

        known_cols = {name_col, phone_col, email_col, tg_col, group_col, tags_col}
        custom_fields = {k: v for k, v in raw.items() if k not in known_cols and v not in (None, "")}

        normalized = {
            "name": disp_name,
            "phone": norm_phone,
            "email": email,
            "telegram_chat_id": tg_id,
            "group_name": group_name,
            "tags": tags,
            "custom_fields": custom_fields,
            "consent_status": default_consent_status,
            "consent_source": default_consent_source,
            "last_validation_status": "valid",
        }

        if norm_phone and norm_phone in suppressed_phones:
            suppressed_rows.append({"row_index": idx, **normalized, "reason": "Globally suppressed"})

        existing = (existing_by_phone.get(norm_phone) if norm_phone else None) or (existing_by_tg.get(tg_id) if tg_id else None)
        if existing:
            existing_merges.append({"row_index": idx, "existing_id": existing.get("id"), "incoming": normalized})
        else:
            valid_new.append({"row_index": idx, **normalized})

    return {
        "total_rows": len(rows),
        "valid_new_count": len(valid_new),
        "existing_merges_count": len(existing_merges),
        "duplicates_count": len(duplicates_in_file),
        "invalid_count": len(invalid_rows),
        "suppressed_count": len(suppressed_rows),
        "valid_new": valid_new,
        "existing_merges": existing_merges,
        "duplicates_in_file": duplicates_in_file,
        "invalid_rows": invalid_rows,
        "suppressed_rows": suppressed_rows,
    }
