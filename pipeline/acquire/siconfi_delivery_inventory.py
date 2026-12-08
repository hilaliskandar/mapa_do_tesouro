"""Capture complete, immutable metadata inventories from SICONFI extrato_entregas."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from pipeline.sources.siconfi import SiconfiClient


API_BASE_URL = "https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt"
ROSTER_PATH = Path("governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv")
MAX_RESPONSE_BYTES = 20_000_000
RETRYABLE_HTTP = {429, 500, 502, 503, 504}


def load_roster(path: Path = ROSTER_PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter=";"))
    roster = [
        {
            "codigo_ibge": str(row.get("codigo_ibge", "")).strip(),
            "municipio": str(row.get("municipio", "")).strip(),
        }
        for row in rows
    ]
    codes = [row["codigo_ibge"] for row in roster]
    if len(roster) != 645 or any(len(code) != 7 or not code.isdigit() for code in codes):
        raise ValueError("SP645 roster must contain exactly 645 valid IBGE7 codes")
    if len(set(codes)) != len(codes) or any(not row["municipio"] for row in roster):
        raise ValueError("SP645 roster contains duplicate codes or missing names")
    return sorted(roster, key=lambda row: row["codigo_ibge"])


class DeliveryInventoryClient:
    """Rate-limited reader retaining exact response hashes and ORDS pagination."""

    def __init__(
        self,
        *,
        base_url: str = API_BASE_URL,
        min_interval: float = 1.05,
        timeout: int = 60,
        max_retries: int = 3,
        retry_backoff: float = 1.0,
        opener: Callable[..., Any] = urlopen,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.min_interval = max(1.0, float(min_interval))
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff = max(0.0, float(retry_backoff))
        self.opener = opener
        self.sleep = sleep
        self.clock = clock
        self.last_request_at: float | None = None
        self.request_count = 0

    def _get_page(self, code: str, year: int, offset: int, limit: int) -> tuple[dict, bytes]:
        query = urlencode(
            {
                "id_ente": code,
                "an_referencia": year,
                "limit": limit,
                "offset": offset,
            }
        )
        request = Request(
            f"{self.base_url}/extrato_entregas?{query}",
            headers={
                "Accept": "application/json",
                "User-Agent": "financas-municipais-sp-siconfi-delivery-inventory/1.0",
            },
        )
        for attempt in range(self.max_retries + 1):
            if self.last_request_at is not None:
                elapsed = self.clock() - self.last_request_at
                if elapsed < self.min_interval:
                    self.sleep(self.min_interval - elapsed)
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    if response.status != 200:
                        raise RuntimeError(f"unexpected_http_status:{response.status}")
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ValueError("response_size_exceeded")
                payload = json.loads(raw.decode("utf-8-sig"))
                if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
                    raise ValueError("invalid_siconfi_payload")
                return payload, raw
            except HTTPError as exc:
                if exc.code not in RETRYABLE_HTTP or attempt >= self.max_retries:
                    raise
                self.sleep(self.retry_backoff * (2**attempt))
            except (URLError, TimeoutError):
                if attempt >= self.max_retries:
                    raise
                self.sleep(self.retry_backoff * (2**attempt))
            finally:
                self.last_request_at = self.clock()
                self.request_count += 1
        raise RuntimeError("SICONFI retry loop ended unexpectedly")

    def fetch_municipality(self, code: str, year: int, *, page_limit: int = 5000) -> dict[str, Any]:
        if page_limit <= 0:
            raise ValueError("page_limit must be greater than zero")
        items: list[dict[str, Any]] = []
        page_hashes: list[str] = []
        response_digest = hashlib.sha256()
        seen_offsets: set[int] = set()
        offset = 0
        while True:
            if offset in seen_offsets:
                raise RuntimeError(f"pagination_loop:{offset}")
            seen_offsets.add(offset)
            payload, raw = self._get_page(code, year, offset, page_limit)
            page_hashes.append(hashlib.sha256(raw).hexdigest())
            response_digest.update(raw)
            page_items = payload["items"]
            if any(not isinstance(row, dict) for row in page_items):
                raise ValueError("invalid_delivery_record")
            items.extend(page_items)
            next_offset = SiconfiClient._next_offset(payload)
            if next_offset is None:
                break
            if next_offset <= offset:
                raise RuntimeError(f"invalid_next_offset:{next_offset}")
            offset = next_offset

        return {
            "status": "responded" if items else "empty_not_zero",
            "pagination_complete": True,
            "pages": len(page_hashes),
            "response_sha256": response_digest.hexdigest(),
            "page_sha256": page_hashes,
            "deliveries": items,
        }


def capture_inventory(
    roster: list[dict[str, str]],
    year: int,
    *,
    client: DeliveryInventoryClient,
    limit_codes: int | None = None,
) -> dict[str, Any]:
    if not 2000 <= year <= 2100:
        raise ValueError(f"invalid fiscal year: {year}")
    if limit_codes is not None and limit_codes <= 0:
        raise ValueError("limit_codes must be greater than zero")
    selected = roster[:limit_codes] if limit_codes else roster
    full_universe = len(selected) == 645 and len(roster) == 645
    results: list[dict[str, Any]] = []
    for municipality in selected:
        code = municipality["codigo_ibge"]
        try:
            record = client.fetch_municipality(code, year)
        except Exception as exc:  # continue to preserve a complete failure ledger
            record = {
                "status": "unavailable",
                "pagination_complete": False,
                "pages": 0,
                "response_sha256": None,
                "page_sha256": [],
                "deliveries": [],
                "error": f"{type(exc).__name__}: {str(exc)[:300]}",
            }
        results.append(
            {
                "codigo_ibge": code,
                "municipio": municipality["municipio"],
                **record,
            }
        )

    successful = sum(row["status"] != "unavailable" for row in results)
    complete = full_universe and successful == 645 and all(
        row["pagination_complete"] for row in results
    )
    return {
        "schema_version": "1.0",
        "source": "SICONFI",
        "endpoint": "GET /extrato_entregas",
        "api_base_url": client.base_url,
        "exercise": year,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "universe_id": "SP645_IBGE7_2026_11_14",
        "roster_municipalities": len(roster),
        "requested_municipalities": len(selected),
        "successful_municipalities": successful,
        "unavailable_municipalities": len(results) - successful,
        "complete": complete,
        "pagination_complete": complete,
        "minimum_interval_seconds": client.min_interval,
        "request_count": client.request_count,
        "municipalities": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--api-base-url", default=API_BASE_URL)
    parser.add_argument("--min-interval", type=float, default=1.05)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--max-retries", type=int, default=3)
    parser.add_argument("--limit-codes", type=int, help="Diagnostic sample; never complete SP645")
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()

    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite an existing snapshot: {args.output}")
    roster = load_roster()
    client = DeliveryInventoryClient(
        base_url=args.api_base_url,
        min_interval=args.min_interval,
        timeout=args.timeout,
        max_retries=args.max_retries,
    )
    inventory = capture_inventory(roster, args.year, client=client, limit_codes=args.limit_codes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {key: inventory[key] for key in (
                "exercise", "requested_municipalities", "successful_municipalities",
                "unavailable_municipalities", "complete", "pagination_complete", "request_count",
            )},
            ensure_ascii=False,
        )
    )
    if not inventory["complete"] and not args.allow_incomplete:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
