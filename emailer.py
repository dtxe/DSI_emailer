#!/usr/bin/env python3
"""Emailer CLI

Features:
- Read student CSV
- Render Jinja2 templates
- Preview emails and confirm send
- Send via Mailgun using credentials from secrets.yml
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, Iterable

from templates import *

import requests
import yaml
import pandas as pd



@dataclass
class MailgunConfig:
    api_key: str
    domain: str
    from_email: str
    cc_emails: list[str] = field(default_factory=list)


def load_secrets(path: Path) -> MailgunConfig:
    """Load Mailgun configuration from YAML.

    Only supports cc emails defined at the root level:
      cc_emails:
        - a@b.com

    If a deprecated nested key mailgun.cc_emails is found, raise an error so
    the user corrects the file (to avoid silent misconfiguration).
    """
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    mg = data.get("mailgun", {}) or {}
    if "cc_emails" in mg:
        raise ValueError(
            "'mailgun.cc_emails' is deprecated. Move it to top-level 'cc_emails'."
        )
    cc_list = data.get("cc_emails") or []
    # Normalize into list[str]
    if isinstance(cc_list, str):  # allow comma-separated or single string
        cc_list = [e.strip() for e in cc_list.split(",") if e.strip()]
    elif not isinstance(cc_list, list):
        cc_list = []
    from_email = mg.get("from_email")
    if not isinstance(from_email, str) or not from_email.strip():
        raise ValueError("'from_email' missing or invalid in secrets file")
    return MailgunConfig(api_key=mg["api_key"],
                         domain=mg["domain"],
                         from_email=from_email,
                         cc_emails=cc_list)


def read_students(csv_path: Path) -> list[Dict[str, Any]]:
    df = pd.read_csv(csv_path)
    # Convert NaNs to empty string for template safety
    df = df.dropna()  # drop rows where all values are NaN
    records: list[Dict[str, Any]] = df.to_dict(orient="records")  # type: ignore
    return records


def send_mailgun(config: MailgunConfig, to_email: str, subject: str,
                 text: str, extra_cc: Iterable[str] | None = None) -> requests.Response:
    url = f"https://api.mailgun.net/v3/{config.domain}/messages"
    auth = ("api", config.api_key)
    data = {
        "from": config.from_email,
        "to": to_email,
        "subject": subject,
        "text": text,
    }
    # Merge configured CC and any per-email CC, preserving order & uniqueness
    merged_cc: list[str] = []
    for addr in list(config.cc_emails) + list(extra_cc or []):
        if addr and addr not in merged_cc:
            merged_cc.append(addr)
    if merged_cc:
        data["cc"] = ", ".join(merged_cc)
    resp = requests.post(url, auth=auth, data=data, timeout=15)
    return resp


def confirm(prompt: str) -> bool:
    ans = input(f"{prompt} [y/N]: ")
    return ans.strip().lower() in ("y", "yes")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Send templated emails to students via Mailgun")
    p.add_argument("csv", type=Path, help="Path to students CSV")
    p.add_argument(
        "--template",
        "-t",
        required=True,
        help="Template filename inside templates/ (e.g. default.txt.jinja)")
    p.add_argument("--secrets",
                   "-s",
                   type=Path,
                   default=Path("secrets.yml"),
                   help="YAML file with mailgun credentials")
    p.add_argument("--dry-run",
                   action="store_true",
                   help="Do not send emails, just preview")
    p.add_argument("--limit",
                   type=int,
                   default=0,
                   help="Limit number of emails to process (0 = all)")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.csv.exists():
        print(f"CSV file not found: {args.csv}")
        return 2

    try:
        config = load_secrets(args.secrets)
    except Exception as exc:
        print(f"Failed to load secrets from {args.secrets}: {exc}")
        return 2

    students = read_students(args.csv)
    total = len(students)
    limit = args.limit or total
    prepared: list[tuple[Dict[str, Any], str, str, list[str]]] = []  # (row, subject, body, extra_cc)

    for i, s in enumerate(students[:limit]):
        ctx = {k: v for k, v in s.items()}
        email: Email | None = None
        try:
            if args.template == "completion":
                email = completion(ctx)
            elif args.template == "assignment_status":
                email = assignment_status(ctx)
            else:
                print(f"Unknown template: {args.template}")
                return 2
        except Exception as exc:
            print(f"Failed to render template for row {i+1}: {exc}")
            continue

        # Determine per-email conditional CC
        extra_cc: list[str] = []
        # If module not complete (final_standing != 'Complete'), CC program email
        # Treat missing final_standing as not complete
        final_standing = str(ctx.get('final_standing') or '').strip()
        if final_standing.lower() != 'complete':
            program_cc = 'courses.dsi@utoronto.ca'
            if program_cc not in config.cc_emails:  # avoid dup if globally configured
                extra_cc.append(program_cc)

        prepared.append((s, email.subject, email.body, extra_cc))

    # Show combined preview summary
    print(
        f"Prepared {len(prepared)} emails (limit={limit}, total_rows={total})."
    )
    for idx, (row, subject, body, extra_cc) in enumerate(prepared, start=1):
        print(f"\n=== Email {idx}/{len(prepared)} ===")
        print(f"To: {row.get('student_email')}")
        combined_cc = []
        for addr in list(config.cc_emails) + extra_cc:
            if addr not in combined_cc:
                combined_cc.append(addr)
        if combined_cc:
            print(f"CC: {', '.join(combined_cc)}")
        print(f"Subject: {subject}")
        print(body)
        print("=== End Email ===")

    if not prepared:
        print("No emails prepared. Exiting.")
        return 0

    if not confirm("Send ALL emails above?"):
        print("Aborted by user.")
        return 0

    if args.dry_run:
        print("Dry-run: no emails sent.")
        return 0

    sent = 0
    for row, subject, body, extra_cc in prepared:
        to_email = row.get("student_email") or ""
        if not to_email:
            print("Skipping row with missing student_email")
            continue
        try:
            resp = send_mailgun(config, to_email, subject, body, extra_cc=extra_cc)
            if resp.status_code == 200:
                sent += 1
                print(f"Sent to {to_email}")
            else:
                print(
                    f"Failed to send to {to_email}: {resp.status_code} {resp.text}"
                )
        except Exception as exc:
            print(f"Error sending to {to_email}: {exc}")

    print(f"Done. Emails sent: {sent}/{len(prepared)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
