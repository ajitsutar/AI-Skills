"""Read a slice of a verified original portfolio source without a recommendation."""
import argparse
import json
from pathlib import Path
import re

from evidence_storage import bounded_read, safe_path, sha
from filing_documents import _decode, _HTMLText, _normalize
from point_in_time_data import strict_load
from quant_data_contracts import require


def inspect(bundle, relative, expected, *, view="text", find=None, offset=0, limit=2400):
    """Offsets refer to Unicode characters in the chosen view of this exact source."""
    require(view in {"text", "raw"} and type(offset) is int and offset >= 0 and
            type(limit) is int and 1 <= limit <= 16000, "INVALID_VIEW_OR_PAGE")
    require(find is None or isinstance(find, str) and 0 < len(find) <= 256, "INVALID_SEARCH")
    require(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "EXPECTED_SHA256_REQUIRED")
    require(re.fullmatch(r"raw/[A-Za-z0-9_.-]+\.raw", relative), "RAW_SOURCE_PATH_REQUIRED")
    manifest = strict_load(bounded_read(safe_path(bundle, "manifest.json"), 8_000_000))
    matches = [r for r in manifest["source_files"] if r.get("raw_path") == relative]
    require(len(matches) == 1 and matches[0].get("status") == "ok", "ORIGINAL_SOURCE_UNAVAILABLE")
    row = matches[0]
    require(row["raw_sha256"] == expected and type(row["bytes"]) is int and row["bytes"] > 0,
            "MANIFEST_SOURCE_MISMATCH")
    raw = bounded_read(safe_path(bundle, relative), 32_000_000, row["bytes"])
    require(sha(raw) == expected, "RAW_SOURCE_DIGEST_MISMATCH")
    text, encoding = _decode(raw, "")
    if view == "text" and re.search(r"<(?:!doctype\s+html|html)(?:\s|>)", text[:2048], re.I):
        html = _HTMLText()
        html.feed(text)
        html.close()
        text = _normalize("".join(html.parts))
    require(offset <= len(text), "OFFSET_OUTSIDE_VIEW")
    found = None
    begin = offset
    if find is not None:
        pattern = re.compile(re.escape(find), re.I)
        hit = pattern.search(text, offset)
        found = hit.start() if hit else None
        begin = max(offset, found - min(limit // 4, 200)) if hit else len(text)
    end = min(len(text), begin + limit)
    return {"source_id":row["source_id"], "url":row["url"], "observed_at":row["checked_at"],
            "symbols":row["symbols"], "raw_path":relative, "sha256":expected, "original_bytes":len(raw),
            "format":view, "encoding":encoding, "length":len(text), "offset":begin, "end":end,
            "next_offset":end if end < len(text) else None, "match_offset":found,
            "next_search_offset":found + len(find) if found is not None else None,
            "text":text[begin:end]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("relative_path")
    parser.add_argument("sha256")
    parser.add_argument("--format", choices=("text", "raw"), default="text")
    parser.add_argument("--find")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=2400)
    args = parser.parse_args()
    try:
        out = inspect(args.bundle, args.relative_path, args.sha256, view=args.format,
                      find=args.find, offset=args.offset, limit=args.limit)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(out, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
