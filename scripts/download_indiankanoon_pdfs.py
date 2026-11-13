#!/usr/bin/env python3
"""Download unique Indian Kanoon court-copy PDFs into the existing data folders.

The default target is 100 unique PDFs in each of Consumer, Harrassment, and
Traffic, counting PDFs that are already present. Documents are deduplicated
globally by Indian Kanoon ID and SHA-256 file content, so the same judgment is
not deliberately added to two domain folders.

Indian Kanoon charges separately for search, document, and original-document
requests. The script therefore prints a conservative upper cost estimate and
requires confirmation before making any API calls.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from collect_indiankanoon import (
    DOMAIN_QUERIES,
    IndianKanoonAPIError,
    IndianKanoonClient,
    PROJECT_ROOT,
    atomic_write_json,
    extract_document_id,
    html_to_text,
    utc_now,
    validate_date,
)


DOMAIN_FOLDERS: dict[str, str] = {
    "consumer": "Consumer",
    "harassment": "Harrassment",  # Preserve the existing project directory.
    "traffic": "Traffic",
}
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_MANIFEST = DEFAULT_DATA_DIR / "indiankanoon_pdf_manifest.json"
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_version": 1,
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "documents": {},
        }
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value.get("documents"), dict):
        raise ValueError(f"Invalid PDF manifest: {path}")
    return value


def scan_existing_pdfs(
    data_dir: Path,
) -> tuple[dict[str, int], dict[str, str]]:
    """Count globally unique existing PDFs and return hash-to-path mappings."""
    counts = {domain: 0 for domain in DOMAIN_FOLDERS}
    hashes: dict[str, str] = {}

    for domain, folder_name in DOMAIN_FOLDERS.items():
        folder = data_dir / folder_name
        folder.mkdir(parents=True, exist_ok=True)
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix.lower() != ".pdf":
                continue
            digest = sha256_file(path)
            if digest in hashes:
                continue
            hashes[digest] = str(path)
            counts[domain] += 1
    return counts, hashes


def response_content_type(response: dict[str, Any]) -> str:
    for key, value in response.items():
        if key.lower() == "content-type":
            return str(value).split(";", 1)[0].strip().lower()
    return ""


def decode_pdf_response(response: dict[str, Any]) -> bytes | None:
    if response.get("errmsg"):
        return None
    encoded = response.get("doc")
    if not isinstance(encoded, str) or not encoded:
        return None
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        return None
    content_type = response_content_type(response)
    if content_type and content_type != "application/pdf":
        return None
    if b"%PDF-" not in content[:1024]:
        return None
    return content


def clean_filename_part(value: str, max_length: int = 120) -> str:
    value = html_to_text(value)
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", value)
    value = re.sub(r"\s+", "_", value).strip(" ._")
    value = re.sub(r"_+", "_", value)
    value = value[:max_length].rstrip(" ._") or "Judgment"
    if value.upper() in WINDOWS_RESERVED_NAMES:
        value = f"_{value}"
    return value


def make_pdf_filename(document_id: str, item: dict[str, Any]) -> str:
    title = clean_filename_part(str(item.get("title") or "Judgment"))
    publish_date = str(item.get("publishdate") or "").strip()
    if publish_date:
        date_part = clean_filename_part(publish_date, max_length=30)
        return f"IK_{document_id}_{title}_on_{date_part}.pdf"
    return f"IK_{document_id}_{title}.pdf"


def build_judgment_query(
    domain: str, from_date: str | None, to_date: str | None
) -> str:
    doctypes = "judgments,consumer" if domain == "consumer" else "judgments"
    parts = [f"({DOMAIN_QUERIES[domain]})", f"doctypes:{doctypes}"]
    if from_date:
        parts.append(f"fromdate:{from_date}")
    if to_date:
        parts.append(f"todate:{to_date}")
    return " ".join(parts)


def atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False, suffix=".part") as handle:
        handle.write(content)
        temp_path = Path(handle.name)
    temp_path.replace(path)


def domain_unique_count(counts: dict[str, int], domain: str) -> int:
    return counts.get(domain, 0)


def download(args: argparse.Namespace) -> int:
    load_dotenv()
    token = os.getenv(args.token_env, "").strip()
    if not token:
        print(
            f"Missing API token. Set {args.token_env} in the environment or .env file.",
            file=sys.stderr,
        )
        return 2

    manifest = load_manifest(args.manifest)
    counts, content_hashes = scan_existing_pdfs(args.data_dir)
    known_ids = set(manifest["documents"])

    selected_domains = args.domains
    remaining = {
        domain: max(0, args.target_per_domain - domain_unique_count(counts, domain))
        for domain in selected_domains
    }
    candidate_limit = {
        domain: args.max_candidates_per_domain if remaining[domain] > 0 else 0
        for domain in selected_domains
    }

    print("Existing globally unique PDF counts:")
    for domain in selected_domains:
        print(
            f"  {DOMAIN_FOLDERS[domain]}: {counts[domain]} "
            f"(needs {remaining[domain]} to reach {args.target_per_domain})"
        )

    # Search is Rs. 0.50/page. A candidate can use a Rs. 0.20 document call
    # and a Rs. 0.50 original-document call. Rates are current as of 2026-11-13.
    maximum_candidates = sum(candidate_limit.values())
    maximum_search_pages = len(selected_domains) * args.max_search_pages
    estimated_maximum = maximum_search_pages * 0.50 + maximum_candidates * 0.70
    print(f"Maximum candidate document attempts: {maximum_candidates}")
    print(f"Conservative maximum API charge: Rs. {estimated_maximum:.2f}")
    print("The actual amount should be lower when known document IDs are encountered.")

    if not any(remaining.values()):
        print("All selected domain folders already meet the target. No API calls are needed.")
        return 0
    if not args.yes:
        answer = input("Continue with paid API requests? [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Cancelled.")
            return 0

    client = IndianKanoonClient(
        token=token,
        request_delay=args.request_delay,
        timeout=args.timeout,
        max_retries=args.max_retries,
    )
    stats = {
        "downloaded": 0,
        "known_ids": 0,
        "duplicate_content": 0,
        "no_pdf": 0,
        "failed": 0,
    }

    for domain in selected_domains:
        if remaining[domain] <= 0:
            continue
        query = build_judgment_query(domain, args.from_date, args.to_date)
        folder = args.data_dir / DOMAIN_FOLDERS[domain]
        candidates_attempted = 0
        print(f"\n[{DOMAIN_FOLDERS[domain]}] Target: {args.target_per_domain} unique PDFs")

        for page_number in range(args.max_search_pages):
            if counts[domain] >= args.target_per_domain:
                break
            if candidates_attempted >= args.max_candidates_per_domain:
                break
            try:
                search_response = client.search(query, page_number)
            except IndianKanoonAPIError as exc:
                print(f"  Search page {page_number} failed: {exc}", file=sys.stderr)
                stats["failed"] += 1
                break

            items = search_response.get("docs", [])
            if not isinstance(items, list) or not items:
                break

            for item in items:
                if counts[domain] >= args.target_per_domain:
                    break
                if candidates_attempted >= args.max_candidates_per_domain:
                    break
                if not isinstance(item, dict):
                    continue
                document_id = extract_document_id(item)
                if not document_id:
                    continue
                if document_id in known_ids:
                    stats["known_ids"] += 1
                    continue

                candidates_attempted += 1
                try:
                    document_response = client.document(document_id)
                    if document_response.get("courtcopy") is False:
                        manifest["documents"][document_id] = {
                            "status": "no_court_copy",
                            "domain": domain,
                            "checked_at": utc_now(),
                        }
                        known_ids.add(document_id)
                        stats["no_pdf"] += 1
                        continue

                    original_response = client.original_document(document_id)
                    pdf = decode_pdf_response(original_response)
                    if pdf is None:
                        manifest["documents"][document_id] = {
                            "status": "not_a_pdf",
                            "domain": domain,
                            "checked_at": utc_now(),
                            "content_type": response_content_type(original_response),
                        }
                        known_ids.add(document_id)
                        stats["no_pdf"] += 1
                        continue
                except IndianKanoonAPIError as exc:
                    print(f"  Failed {document_id}: {exc}", file=sys.stderr)
                    stats["failed"] += 1
                    continue

                digest = hashlib.sha256(pdf).hexdigest()
                duplicate_path = content_hashes.get(digest)
                if duplicate_path:
                    manifest["documents"][document_id] = {
                        "status": "duplicate_content",
                        "domain": domain,
                        "duplicate_of_path": duplicate_path,
                        "sha256": digest,
                        "checked_at": utc_now(),
                    }
                    known_ids.add(document_id)
                    stats["duplicate_content"] += 1
                    print(f"  Duplicate PDF skipped: {document_id}")
                else:
                    path = folder / make_pdf_filename(document_id, item)
                    atomic_write_bytes(path, pdf)
                    content_hashes[digest] = str(path)
                    counts[domain] += 1
                    stats["downloaded"] += 1
                    known_ids.add(document_id)
                    manifest["documents"][document_id] = {
                        "status": "downloaded",
                        "domain": domain,
                        "path": str(path),
                        "sha256": digest,
                        "title": html_to_text(str(item.get("title") or "")),
                        "publish_date": item.get("publishdate"),
                        "court": item.get("docsource"),
                        "source_url": f"https://indiankanoon.org/doc/{document_id}/",
                        "downloaded_at": utc_now(),
                    }
                    print(
                        f"  Saved {counts[domain]}/{args.target_per_domain}: {path.name}"
                    )

                manifest["updated_at"] = utc_now()
                atomic_write_json(args.manifest, manifest)

        print(
            f"[{DOMAIN_FOLDERS[domain]}] Finished with "
            f"{counts[domain]}/{args.target_per_domain} unique PDFs."
        )

    manifest["updated_at"] = utc_now()
    atomic_write_json(args.manifest, manifest)
    print("\nPDF collection complete")
    print(f"  New PDFs downloaded: {stats['downloaded']}")
    print(f"  Known IDs skipped: {stats['known_ids']}")
    print(f"  Duplicate PDF contents skipped: {stats['duplicate_content']}")
    print(f"  Results without a PDF court copy: {stats['no_pdf']}")
    print(f"  Failed requests: {stats['failed']}")
    for domain in selected_domains:
        print(f"  {DOMAIN_FOLDERS[domain]}: {counts[domain]} unique PDFs")
    return 1 if stats["failed"] else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download unique Indian Kanoon court-copy PDFs into data domain folders."
    )
    parser.add_argument(
        "--domains",
        nargs="+",
        choices=sorted(DOMAIN_FOLDERS),
        default=sorted(DOMAIN_FOLDERS),
    )
    parser.add_argument("--target-per-domain", type=int, default=100)
    parser.add_argument("--max-search-pages", type=int, default=15)
    parser.add_argument("--max-candidates-per-domain", type=int, default=125)
    parser.add_argument("--from-date", type=validate_date, help="DD-MM-YYYY")
    parser.add_argument("--to-date", type=validate_date, help="DD-MM-YYYY")
    parser.add_argument("--request-delay", type=float, default=0.5)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--max-retries", type=int, default=3)
    parser.add_argument("--token-env", default="INDIAN_KANOON_API_TOKEN")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--yes", action="store_true", help="Skip the cost confirmation prompt")
    args = parser.parse_args(argv)

    if args.target_per_domain < 1:
        parser.error("--target-per-domain must be at least 1")
    if args.max_search_pages < 1:
        parser.error("--max-search-pages must be at least 1")
    if args.max_candidates_per_domain < 1:
        parser.error("--max-candidates-per-domain must be at least 1")
    if args.request_delay < 0:
        parser.error("--request-delay cannot be negative")
    if args.from_date and args.to_date:
        start = datetime.strptime(args.from_date, "%d-%m-%Y")
        end = datetime.strptime(args.to_date, "%d-%m-%Y")
        if start > end:
            parser.error("--from-date cannot be after --to-date")
    return args


def main(argv: list[str] | None = None) -> int:
    return download(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
