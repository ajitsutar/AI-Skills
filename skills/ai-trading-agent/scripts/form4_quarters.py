"""Compare the selected issuer submissions inventory to retained SEC Form 3/4/5 quarterly archives."""
import csv
from datetime import date, datetime
import io
from pathlib import Path
import re
import zipfile

from evidence_storage import bounded_read, sha
from quant_data_contracts import require


def check_quarters(report, paths):
    first = date.fromisoformat(report["filing_window"]["first_inclusive"])
    end = date.fromisoformat(report["filing_window"]["end_exclusive"])
    issuers = {r["issuer_cik"]: {f["accession"] for f in r["filings"]} for r in report["ledgers"]}
    found = {k:set() for k in issuers}
    evidence = {}
    for path in paths:
        name = Path(path).name
        require(re.fullmatch(r"\d{4}q[1-4]_form345.zip",name) and name not in evidence,
                "EXPECTED_DISTINCT_SEC_QUARTER_ARCHIVES")
        raw = bounded_read(path,64*1024*1024)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            matches = [x for x in z.infolist() if x.filename.lower()=="submission.tsv"]
            require(len(matches)==1 and matches[0].file_size <= 128*1024*1024, "SUBMISSION_TSV_REQUIRED")
            seen = 0
            with z.open(matches[0]) as buf, io.TextIOWrapper(buf,encoding="utf-8-sig",newline="") as f:
                rows=csv.DictReader(f,delimiter="\t",quoting=csv.QUOTE_NONE)
                fields={"ACCESSION_NUMBER","DOCUMENT_TYPE","FILING_DATE","ISSUERCIK"}
                require(rows.fieldnames and fields <= set(rows.fieldnames) and
                        len(rows.fieldnames)==len(set(rows.fieldnames)), "INVALID_SEC_QUARTER_COLUMNS")
                for r in rows:
                    seen += 1
                    require(None not in r and all(r.get(k) for k in fields), "INCOMPLETE_SEC_QUARTER_ROW")
                    if r["DOCUMENT_TYPE"] not in ("4","4/A"): continue
                    issuer = str(int(r["ISSUERCIK"]))
                    if issuer not in issuers: continue
                    filing_date = datetime.strptime(r["FILING_DATE"],"%d-%b-%Y").date()
                    if first <= filing_date < end:
                        a = r["ACCESSION_NUMBER"]
                        require(re.fullmatch(r"\d{10}-\d{2}-\d{6}",a),"MALFORMED_SEC_QUARTER_ACCESSION")
                        found[issuer].add(a)
            require(seen>0, "EMPTY_SEC_QUARTER")
        evidence[name]={"sha256":sha(raw),"submission_rows":seen}
    require(evidence,"AT_LEAST_ONE_QUARTER_REQUIRED")
    return {"scope":"Compared within supplied quarterly editions only; quarter boundaries, amendments, feed visibility and extraction completeness require independent review.",
            "archives":evidence,"by_issuer":[{"issuer_cik":k,"shared":sorted(found[k]&v),
            "quarter_only":sorted(found[k]-v),"issuer_inventory_only":sorted(v-found[k])} for k,v in sorted(issuers.items())]}
