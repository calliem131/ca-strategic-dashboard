"""
Turn the dashboard workbook into the one data file every page reads.

    python scripts/build_data.py "C:\\path\\to\\Strategic Goals Dashboard Data.xlsx"

What it does:
  1. Reads the Goals, Inputs, History, and Inputs History tabs.
  2. Checks the data (required columns, Status wording, GoalIDs that match).
     If anything is wrong it lists the problems and writes nothing.
  3. Encrypts the data with the board passphrase and writes data/dashboard.js.

Upload the new data/dashboard.js to GitHub and the whole site updates.
The workbook itself never goes to GitHub.

Passphrase: the script asks for it. To skip the prompt, set the
DASHBOARD_PASSPHRASE environment variable first.

Options:
  --check      Check the workbook only; don't write anything.
  --out PATH   Write somewhere other than data/dashboard.js.

Needs: pip install openpyxl cryptography
"""

import argparse
import base64
import datetime as dt
import getpass
import json
import os
import secrets
import sys
from pathlib import Path

try:
    import openpyxl
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
except ImportError:
    sys.exit("Missing packages. Run:  pip install openpyxl cryptography")

STATUSES = {"Improving", "Stable", "Requires Attention"}
PBKDF2_ITERATIONS = 600_000
MIN_PASSPHRASE = 12

# tab name -> (output key, required columns, columns to keep)
TABS = {
    "Goals": ("goals",
              ["GoalID", "GoalName", "Status"],
              ["GoalID", "GoalName", "Status", "TrendExplanation", "SupportingEvidence",
               "BoardConsideration", "BoardQuestion", "LastUpdated"]),
    "Inputs": ("inputs",
               ["GoalID", "Category", "InputName", "Value"],
               ["GoalID", "Category", "InputName", "Value", "Detail", "LastUpdated"]),
    "History": ("history",
                ["Date", "GoalID", "Status"],
                ["Date", "GoalID", "GoalName", "Status"]),
    "Inputs History": ("inputsHistory",
                       ["Date", "GoalID", "Category", "InputName", "Value"],
                       ["Date", "GoalID", "Category", "InputName", "Value", "Detail"]),
}
DATE_COLUMNS = {"Date", "LastUpdated"}


def clean(value, column):
    """Turn a cell into text the page can show as-is."""
    if value is None:
        return ""
    if isinstance(value, (dt.datetime, dt.date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    if column in DATE_COLUMNS and len(text) >= 10 and text[4] == "-":
        text = text[:10]
    return text


def read_tab(wb, tab, required, keep, problems):
    if tab not in wb.sheetnames:
        problems.append(f'Missing tab "{tab}".')
        return []
    rows = wb[tab].iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(rows, [])]
    missing = [c for c in required if c not in header]
    if missing:
        problems.append(f'"{tab}" tab is missing column(s): {", ".join(missing)}.')
        return []
    idx = {c: header.index(c) for c in keep if c in header}
    out = []
    for n, row in enumerate(rows, start=2):
        if row is None or all(v is None or str(v).strip() == "" for v in row):
            continue
        rec = {c: clean(row[i] if i < len(row) else None, c) for c, i in idx.items()}
        for c in required:
            if not rec.get(c):
                problems.append(f'"{tab}" row {n}: {c} is blank.')
        rec["_row"] = n
        out.append(rec)
    return out


def validate(data, problems):
    goal_ids = []
    for g in data["goals"]:
        if g["GoalID"] in goal_ids:
            problems.append(f'"Goals" row {g["_row"]}: GoalID {g["GoalID"]} is used twice.')
        goal_ids.append(g["GoalID"])
    for tab, key in (("Goals", "goals"), ("History", "history")):
        for r in data[key]:
            if r.get("Status") and r["Status"] not in STATUSES:
                problems.append(f'"{tab}" row {r["_row"]}: Status "{r["Status"]}" must be one of '
                                f'{", ".join(sorted(STATUSES))}.')
    for tab, key in (("Inputs", "inputs"), ("History", "history"), ("Inputs History", "inputsHistory")):
        for r in data[key]:
            if r.get("GoalID") and r["GoalID"] not in goal_ids:
                problems.append(f'"{tab}" row {r["_row"]}: GoalID {r["GoalID"]} is not on the Goals tab.')


def encrypt(payload: bytes, passphrase: str) -> dict:
    salt = secrets.token_bytes(16)
    iv = secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=PBKDF2_ITERATIONS).derive(passphrase.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, payload, None)
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": PBKDF2_ITERATIONS,
            "salt": b64(salt), "iv": b64(iv), "ct": b64(ct)}


def get_passphrase() -> str:
    env = os.environ.get("DASHBOARD_PASSPHRASE")
    if env:
        return env
    first = getpass.getpass("Board passphrase: ")
    second = getpass.getpass("Type it again: ")
    if first != second:
        sys.exit("The two passphrases didn't match. Nothing was written.")
    return first


def main():
    repo_root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Build data/dashboard.js from the dashboard workbook.")
    ap.add_argument("workbook", help="Path to Strategic Goals Dashboard Data.xlsx")
    ap.add_argument("--check", action="store_true", help="Check the workbook only; write nothing.")
    ap.add_argument("--out", default=str(repo_root / "data" / "dashboard.js"))
    args = ap.parse_args()

    wb = openpyxl.load_workbook(args.workbook, data_only=True, read_only=True)
    problems = []
    data = {}
    for tab, (key, required, keep) in TABS.items():
        data[key] = read_tab(wb, tab, required, keep, problems)
    validate(data, problems)

    if problems:
        print("Fix these in the workbook, then run the script again. Nothing was written.\n")
        for p in problems:
            print("  - " + p)
        sys.exit(1)

    for rows in data.values():
        for r in rows:
            r.pop("_row", None)

    counts = ", ".join(f"{len(v)} {k}" for k, v in data.items())
    if args.check:
        print(f"Workbook looks good: {counts}.")
        return

    passphrase = get_passphrase()
    if len(passphrase) < MIN_PASSPHRASE:
        sys.exit(f"Use a passphrase of at least {MIN_PASSPHRASE} characters. Nothing was written.")

    data["publishedAt"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    data["schemaVersion"] = 1
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    blob = encrypt(payload, passphrase)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "// Generated by scripts/build_data.py. Do not edit by hand.\n"
        "// Encrypted dashboard data; the pages decrypt it with the board passphrase.\n"
        "window.DASHBOARD_ENC = " + json.dumps(blob) + ";\n",
        encoding="utf-8",
    )
    print(f"Wrote {out} ({counts}).")
    print("Next: upload this file to the data folder in GitHub.")


if __name__ == "__main__":
    main()
