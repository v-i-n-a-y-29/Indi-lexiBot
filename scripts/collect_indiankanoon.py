#!/usr/bin/env python3
"""Collect a small, deduplicated legal corpus from the Indian Kanoon API.

This script is intentionally independent of the existing PDF ingestion pipeline.
It stores one normalized JSON record per unique Indian Kanoon document and builds
a JSONL corpus that can later be used for embedding or language-model training.

The API token is read from ``INDIAN_KANOON_API_TOKEN`` (or ``--token-env``).
Never pass a token on the command line because command histories are persistent.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv


API_BASE_URL = "https://api.indiankanoon.org"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "indiankanoon"
MANIFEST_NAME = "manifest.json"
CORPUS_NAME = "training_corpus.jsonl"

# Queries are deliberately narrow enough for a first, budget-conscious run.
# Indian Kanoon requires the operators ANDD, ORR and NOTT in uppercase.
DOMAIN_QUERIES: dict[str, str] = {
    "consumer": (
        '"consumer protection" ORR "Consumer Protection Act" '
        'ORR "consumer dispute" ORR "deficiency in service"'
    ),
    "harassment": (
        '"sexual harassment" ORR "dowry harassment" '
        'ORR "Dowry Prohibition Act" ORR "domestic violence"'
    ),
    "traffic": (
        '"Motor Vehicles Act" ORR "motor accident claims" '
        'ORR "road accident" ORR "traffic offence"'
    ),
}

BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "div",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "ol",
    "p",
    "pre",
    "section",
    "table",
    "td",
    "th",
    "tr",
    "ul",
}


class DocumentTextExtractor(HTMLParser):
    """Convert API-provided document HTML into paragraph-preserving text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        tag = tag.lower()
        if tag in {"script", "style"}:
            self.ignored_depth += 1
        elif not self.ignored_depth and tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style"} and self.ignored_depth:
            self.ignored_depth -= 1
        elif not self.ignored_depth and tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.ignored_depth:
            self.parts.append(data)

    def text(self) -> str:
        value = html.unescape("".join(self.parts)).replace("\xa0", " ")
        value = re.sub(r"[ \t]+", " ", value)
        value = re.sub(r" *\n *", "\n", value)
        value = re.sub(r"\n{3,}", "\n\n", value)
        return value.strip()


def html_to_text(value: str) -> str:
    parser = DocumentTextExtractor()
    parser.feed(value)
    parser.close()
    return parser.text()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def atomic_write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(path)


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_version": 1,
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "documents": {},
            "content_hashes": {},
        }
    with path.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    if not isinstance(manifest.get("documents"), dict):
        raise ValueError(f"Invalid manifest: {path}")
    manifest.setdefault("content_hashes", {})
    return manifest


def build_query(base_query: str, from_date: str | None, to_date: str | None) -> str:
    parts = [f"({base_query})", "doctypes:judgments,consumer,laws"]
    if from_date:
        parts.append(f"fromdate:{from_date}")
    if to_date:
        parts.append(f"todate:{to_date}")
    return " ".join(parts)


def validate_date(value: str) -> str:
    try:
        datetime.strptime(value, "%d-%m-%Y")
    except ValueError as exc:
        raise argparse.ArgumentTypeError("dates must use DD-MM-YYYY") from exc
    return value


class IndianKanoonAPIError(RuntimeError):
    pass


@dataclass
class IndianKanoonClient:
    token: str
    request_delay: float = 0.5
    timeout: float = 30.0
    max_retries: int = 3

    def __post_init__(self) -> None:
        self._last_request_at = 0.0

    def _request(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = f"?{urlencode(params)}" if params else ""
        url = f"{API_BASE_URL}{path}{query}"
        headers = {
            "Accept": "application/json",
            "Authorization": f"Token {self.token}",
            "User-Agent": "Indi-lexiBot/1.0 (non-commercial legal research)",
        }

        for attempt in range(self.max_retries + 1):
            elapsed = time.monotonic() - self._last_request_at
            if elapsed < self.request_delay:
                time.sleep(self.request_delay - elapsed)

            request = Request(url, data=b"", headers=headers, method="POST")
            try:
                self._last_request_at = time.monotonic()
                with urlopen(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, dict):
                    raise IndianKanoonAPIError("API returned a non-object JSON response")
                return payload
            except HTTPError as exc:
                if exc.code in {429, 500, 502, 503, 504} and attempt < self.max_retries:
                    time.sleep(2**attempt)
                    continue
                if exc.code in {401, 403}:
                    raise IndianKanoonAPIError(
                        "Indian Kanoon rejected the token or the account lacks API access"
                    ) from exc
                raise IndianKanoonAPIError(f"Indian Kanoon API returned HTTP {exc.code}") from exc
            except (URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt < self.max_retries:
                    time.sleep(2**attempt)
                    continue
                raise IndianKanoonAPIError(f"Indian Kanoon request failed: {exc}") from exc

        raise IndianKanoonAPIError("Indian Kanoon request failed after retries")

    def search(self, query: str, page_number: int) -> dict[str, Any]:
        return self._request(
            "/search/", {"formInput": query, "pagenum": page_number}
        )

    def document(self, document_id: str) -> dict[str, Any]:
        return self._request(f"/doc/{document_id}/")

    def original_document(self, document_id: str) -> dict[str, Any]:
        """Return the base64-encoded original court copy and its content type."""
        return self._request(f"/origdoc/{document_id}/")


def extract_document_id(search_item: dict[str, Any]) -> str | None:
    value = search_item.get("tid") or search_item.get("id") or search_item.get("docid")
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def normalize_document(
    document_id: str,
    domain: str,
    search_item: dict[str, Any],
    response: dict[str, Any],
) -> dict[str, Any]:
    raw_html = response.get("doc", "")
    if not isinstance(raw_html, str):
        raw_html = str(raw_html)
    text = html_to_text(raw_html)
    if not text:
        raise ValueError(f"Document {document_id} contains no extractable text")

    title = response.get("title") or search_item.get("title") or ""
    source = response.get("docsource") or search_item.get("docsource") or ""
    return {
        "schema_version": 1,
        "source": "indiankanoon",
        "external_id": document_id,
        "source_url": f"https://indiankanoon.org/doc/{document_id}/",
        "domains": [domain],
        "title": str(title),
        "document_source": str(source),
        "fetched_at": utc_now(),
        "content_sha256": sha256_text(text),
        "text": text,
        "api_metadata": {
            key: value
            for key, value in response.items()
            if key != "doc" and isinstance(value, (str, int, float, bool, list, dict, type(None)))
        },
        "search_metadata": search_item,
    }


def iter_search_results(
    client: IndianKanoonClient, query: str, max_pages: int
) -> Iterable[dict[str, Any]]:
    for page_number in range(max_pages):
        response = client.search(query, page_number)
        documents = response.get("docs", [])
        if not isinstance(documents, list):
            raise IndianKanoonAPIError("Search response has an invalid 'docs' field")
        if not documents:
            break
        for item in documents:
            if isinstance(item, dict):
                yield item


def add_domain(entry: dict[str, Any], domain: str) -> bool:
    domains = entry.setdefault("domains", [])
    if domain in domains:
        return False
    domains.append(domain)
    domains.sort()
    return True


def rebuild_corpus(output_dir: Path, manifest: dict[str, Any]) -> int:
    corpus_path = output_dir / CORPUS_NAME
    records: list[dict[str, Any]] = []
    for document_id, entry in sorted(manifest["documents"].items()):
        if entry.get("duplicate_of"):
            continue
        relative_path = entry.get("file")
        if not relative_path:
            continue
        record_path = output_dir / relative_path
        if not record_path.exists():
            print(f"Warning: manifest record is missing: {record_path}", file=sys.stderr)
            continue
        with record_path.open("r", encoding="utf-8") as handle:
            record = json.load(handle)
        record["domains"] = entry.get("domains", record.get("domains", []))
        records.append(record)

    corpus_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=corpus_path.parent, delete=False, suffix=".tmp"
    ) as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        temp_path = Path(handle.name)
    temp_path.replace(corpus_path)
    return len(records)


def collect(args: argparse.Namespace) -> int:
    load_dotenv()
    token = os.getenv(args.token_env, "").strip()
    if not token:
        print(
            f"Missing API token. Set {args.token_env} in the environment or .env file.",
            file=sys.stderr,
        )
        return 2

    output_dir: Path = args.output_dir
    manifest_path = output_dir / MANIFEST_NAME
    documents_dir = output_dir / "documents"
    manifest = load_manifest(manifest_path)
    client = IndianKanoonClient(
        token=token,
        request_delay=args.request_delay,
        timeout=args.timeout,
        max_retries=args.max_retries,
    )

    upper_search_cost = len(args.domains) * args.max_pages * 0.50
    upper_document_cost = len(args.domains) * args.max_documents_per_domain * 0.20
    print(f"Domains: {', '.join(args.domains)}")
    print(f"Maximum search pages per domain: {args.max_pages}")
    print(f"Maximum new documents per domain: {args.max_documents_per_domain}")
    print(
        "Estimated maximum API charge for this run: "
        f"Rs. {upper_search_cost + upper_document_cost:.2f} "
        "(actual cost is normally lower because duplicates are not fetched)"
    )
    if not args.yes:
        answer = input("Continue? [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Cancelled.")
            return 0

    stats = {
        "downloaded": 0,
        "known_ids_skipped": 0,
        "duplicate_content_skipped": 0,
        "missing_ids_skipped": 0,
        "failed": 0,
    }

    for domain in args.domains:
        query = build_query(DOMAIN_QUERIES[domain], args.from_date, args.to_date)
        print(f"\n[{domain}] Searching: {query}")
        fetched_for_domain = 0
        try:
            results = iter_search_results(client, query, args.max_pages)
            for search_item in results:
                document_id = extract_document_id(search_item)
                if not document_id:
                    stats["missing_ids_skipped"] += 1
                    continue

                existing = manifest["documents"].get(document_id)
                if existing is not None:
                    if add_domain(existing, domain):
                        manifest["updated_at"] = utc_now()
                    stats["known_ids_skipped"] += 1
                    continue

                if fetched_for_domain >= args.max_documents_per_domain:
                    break

                try:
                    fetched_for_domain += 1
                    response = client.document(document_id)
                    record = normalize_document(document_id, domain, search_item, response)
                except (IndianKanoonAPIError, ValueError) as exc:
                    stats["failed"] += 1
                    print(f"  Failed document {document_id}: {exc}", file=sys.stderr)
                    continue

                content_hash = record["content_sha256"]
                duplicate_of = manifest["content_hashes"].get(content_hash)
                if duplicate_of:
                    manifest["documents"][document_id] = {
                        "domains": [domain],
                        "duplicate_of": duplicate_of,
                        "content_sha256": content_hash,
                        "source_url": record["source_url"],
                        "title": record["title"],
                        "fetched_at": record["fetched_at"],
                    }
                    add_domain(manifest["documents"][duplicate_of], domain)
                    stats["duplicate_content_skipped"] += 1
                    print(f"  Duplicate content: {document_id} -> {duplicate_of}")
                else:
                    relative_path = Path("documents") / f"{document_id}.json"
                    atomic_write_json(output_dir / relative_path, record)
                    manifest["documents"][document_id] = {
                        "domains": [domain],
                        "file": relative_path.as_posix(),
                        "content_sha256": content_hash,
                        "source_url": record["source_url"],
                        "title": record["title"],
                        "fetched_at": record["fetched_at"],
                    }
                    manifest["content_hashes"][content_hash] = document_id
                    stats["downloaded"] += 1
                    print(f"  Saved {document_id}: {record['title'][:80]}")

                manifest["updated_at"] = utc_now()
                atomic_write_json(manifest_path, manifest)
        except IndianKanoonAPIError as exc:
            print(f"[{domain}] Search failed: {exc}", file=sys.stderr)
            stats["failed"] += 1

    manifest["updated_at"] = utc_now()
    atomic_write_json(manifest_path, manifest)
    corpus_count = rebuild_corpus(output_dir, manifest)

    print("\nCollection complete")
    print(f"  New unique documents: {stats['downloaded']}")
    print(f"  Known document IDs skipped: {stats['known_ids_skipped']}")
    print(f"  Duplicate document contents skipped: {stats['duplicate_content_skipped']}")
    print(f"  Failed requests/documents: {stats['failed']}")
    print(f"  Corpus records: {corpus_count}")
    print(f"  Corpus: {output_dir / CORPUS_NAME}")
    return 1 if stats["failed"] else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch and deduplicate Indian Kanoon documents for corpus preparation."
    )
    parser.add_argument(
        "--domains",
        nargs="+",
        choices=sorted(DOMAIN_QUERIES),
        default=sorted(DOMAIN_QUERIES),
    )
    parser.add_argument("--from-date", type=validate_date, help="DD-MM-YYYY")
    parser.add_argument("--to-date", type=validate_date, help="DD-MM-YYYY")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--max-documents-per-domain", type=int, default=25)
    parser.add_argument("--request-delay", type=float, default=0.5)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--max-retries", type=int, default=3)
    parser.add_argument("--token-env", default="INDIAN_KANOON_API_TOKEN")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--yes", action="store_true", help="Skip the cost confirmation prompt")
    args = parser.parse_args(argv)

    if args.max_pages < 1:
        parser.error("--max-pages must be at least 1")
    if args.max_documents_per_domain < 1:
        parser.error("--max-documents-per-domain must be at least 1")
    if args.request_delay < 0:
        parser.error("--request-delay cannot be negative")
    if args.from_date and args.to_date:
        start = datetime.strptime(args.from_date, "%d-%m-%Y")
        end = datetime.strptime(args.to_date, "%d-%m-%Y")
        if start > end:
            parser.error("--from-date cannot be after --to-date")
    return args


def main(argv: list[str] | None = None) -> int:
    return collect(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
