#!/usr/bin/env python3
"""Parse job alert email dumps (SEEK, LinkedIn, Trade Me, etc.) into deduplicated JSON candidates.

Designed to consume plain-text output from `gmail readonly read` or `gmail readonly get`.
Filters out non-job notifications (such as LinkedIn profile views) and deduplicates
against existing candidate CSV files (current-jobs.csv, generation-log.csv, application-ledger.csv).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path


NOISE_SUBJECT_PATTERNS = (
    r"viewed your profile",
    r"appeared in .* searches",
    r"wants to connect",
    r"sent you a message",
    r"accepted your invitation",
    r"new notifications?",
)

NOISE_SENDER_SUBSTRINGS = (
    "messages-noreply@linkedin.com",
    "notifications-noreply@linkedin.com",
    "invitations@linkedin.com",
    "hit-reply@linkedin.com",
)

SEEK_SKIP_TITLES = {
    "seek",
    "logo",
    "take your next career step",
    "explore now",
    "jobs you may have missed",
    "view all matching jobs",
    "download seek app",
    "apple store",
    "google play",
    "edit this alert",
    "unsubscribe from this alert",
    "privacy",
    "contact us",
}


def canonicalize_url(url: str) -> str:
    url = url.strip().strip("[]()<>.,;")
    li_match = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)", url)
    if li_match:
        return f"https://www.linkedin.com/jobs/view/{li_match.group(1)}"
    seek_match = re.search(r"(?:nz\.seek\.com|seek\.com\.au)/job/(\d+)", url)
    if seek_match:
        host = "seek.com.au" if "seek.com.au" in url else "nz.seek.com"
        return f"https://{host}/job/{seek_match.group(1)}"
    tm_match = re.search(r"(https?://(?:www\.)?trademe\.co\.nz/a/jobs/[^\s?#]+)", url)
    if tm_match:
        return tm_match.group(1)
    return url


def normalize_key(company: str, title: str, location: str) -> tuple[str, str, str]:
    def norm(s: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (s or "").lower())).strip()
    return (norm(company), norm(title), norm(location))


def split_messages(raw_text: str) -> list[dict[str, str]]:
    """Split concatenated `gmail readonly read` or `gmail readonly get` output into messages."""
    # `gmail readonly read` separates messages with headers starting with Message ID / From / Subject / Date
    blocks = re.split(r"(?m)^(?=(?:Message ID:|ID:|=== [^\n]+ ===|From: |Date: ))", raw_text)
    messages: list[dict[str, str]] = []
    current: dict[str, str] = {"from": "", "subject": "", "date": "", "id": "", "body": ""}
    in_body = False

    for line in raw_text.splitlines():
        stripped = line.strip()
        if re.match(r"^(?:={3,}\s*.*={3,}|-{10,}\s*Message\s+\d+)", stripped):
            if current["body"].strip() or current["subject"]:
                messages.append(current)
                current = {"from": "", "subject": "", "date": "", "id": "", "body": ""}
                in_body = False
            continue
        if not in_body and stripped == "---":
            in_body = True
            continue
        if in_body and re.match(r"^(?:Message ID:|From:\s+.+@.+|Date:\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),)", line):
            # Start of a new message in multi-message read output
            if current["body"].strip():
                messages.append(current)
                current = {"from": "", "subject": "", "date": "", "id": "", "body": ""}
                in_body = False
        if not in_body:
            if line.startswith("From:"):
                current["from"] = line.split(":", 1)[1].strip()
            elif line.startswith("Subject:"):
                current["subject"] = line.split(":", 1)[1].strip()
            elif line.startswith("Date:"):
                current["date"] = line.split(":", 1)[1].strip()
            elif line.startswith("ID:") or line.startswith("Message ID:"):
                current["id"] = line.split(":", 1)[1].strip()
            elif stripped == "" and (current["from"] or current["subject"]):
                in_body = True
        else:
            current["body"] += line + "\n"

    if current["body"].strip() or current["subject"]:
        messages.append(current)
    return messages


def is_noise_message(msg: dict[str, str], extra_ignore_senders: list[str] | None = None) -> bool:
    sender = msg.get("from", "").lower()
    subject = msg.get("subject", "").lower()
    ignore_senders = list(NOISE_SENDER_SUBSTRINGS) + [s.lower() for s in (extra_ignore_senders or [])]
    if any(s in sender for s in ignore_senders):
        return True
    if any(re.search(pat, subject) for pat in NOISE_SUBJECT_PATTERNS):
        return True
    return False


def parse_linkedin_body(msg: dict[str, str]) -> list[dict[str, str]]:
    jobs: list[dict[str, str]] = []
    body = msg.get("body", "")
    # Split on LinkedIn dashed dividers
    sections = re.split(r"-{20,}", body)
    for sec in sections:
        url_match = re.search(r"View job:\s*(https?://\S+)", sec)
        if not url_match:
            continue
        raw_url = url_match.group(1).strip()
        canon = canonicalize_url(raw_url)
        lines = [ln.strip() for ln in sec[: url_match.start()].splitlines() if ln.strip()]
        # Drop greeting / alert preamble lines
        cleaned = [
            ln for ln in lines
            if not ln.startswith("Hi ")
            and not ln.startswith("This is based on your alert")
            and "is hiring for" not in ln
            and not ln.lower().startswith("apply with resume")
            and not ln.lower().startswith("easy apply")
            and not ln.lower().startswith("actively recruiting")
            and not ln.lower().startswith("top applicant")
            and not ln.lower().startswith("be an early applicant")
            and not ln.lower().startswith("fast growing")
        ]
        if len(cleaned) < 2:
            continue
        title = cleaned[0]
        company = cleaned[1]
        location = cleaned[2] if len(cleaned) >= 3 else ""
        jobs.append(
            {
                "source": "LinkedIn Job Alert",
                "title": title,
                "company": company,
                "location": location,
                "url": canon,
                "raw_url": raw_url,
                "posted_hint": "",
                "email_subject": msg.get("subject", ""),
                "email_date": msg.get("date", ""),
                "email_id": msg.get("id", ""),
            }
        )
    return jobs


def parse_seek_body(msg: dict[str, str]) -> list[dict[str, str]]:
    jobs: list[dict[str, str]] = []
    body = msg.get("body", "")
    # Start after the greeting/intro sentence so email preheaders never bleed into card 1
    intro_match = re.search(r"right for you\.?\s*", body, flags=re.IGNORECASE)
    if intro_match:
        body = body[intro_match.end():]
    # Stop before footer
    footer_idx = body.find("View all matching jobs")
    if footer_idx != -1:
        body = body[:footer_idx]

    lines = [ln.strip() for ln in body.splitlines()]
    card_lines: list[str] = []
    for ln in lines:
        if not ln:
            continue
        if ln.startswith("%%") or ln.startswith("Hi ") or ln.startswith("Based on your saved search"):
            card_lines = []
            continue
        if ln.lower() in ("jobs you may have missed", "take your next career step") or ln.lower().startswith("matches your preference"):
            card_lines = []
            continue
        url_only = re.match(r"^\[(https?://[^\]]+)\]$", ln)
        if url_only:
            raw_url = url_only.group(1)
            # Skip logo image URLs (immediately preceded by "logo")
            if card_lines and card_lines[-1].lower() == "logo":
                card_lines = []
                continue
            filtered = [
                c for c in card_lines
                if c.lower() not in SEEK_SKIP_TITLES
                and not c.lower().startswith("matches your preference")
                and not c.lower().startswith("your destination for")
                and not c.endswith("have new roles for you.")
                and not c.startswith("http")
                and "we’ve found" not in c.lower()
                and "we've found" not in c.lower()
                and "right for you." not in c.lower()
            ]
            posted_hint = ""
            non_badge: list[str] = []
            for item in filtered:
                if item.lower() in ("strong applicant", "early applicant", "new"):
                    continue
                if item.lower().startswith("posted on "):
                    posted_hint = item
                    continue
                non_badge.append(item)

            if len(non_badge) >= 3:
                title = non_badge[0]
                company = non_badge[1]
                location = non_badge[2]
                salary_hint = non_badge[3] if len(non_badge) >= 4 else ""
                if title.lower() not in SEEK_SKIP_TITLES:
                    jobs.append(
                        {
                            "source": "SEEK Job Alert",
                            "title": title,
                            "company": company,
                            "location": location,
                            "salary_hint": salary_hint,
                            "url": canonicalize_url(raw_url),
                            "raw_url": raw_url,
                            "posted_hint": posted_hint,
                            "email_subject": msg.get("subject", ""),
                            "email_date": msg.get("date", ""),
                            "email_id": msg.get("id", ""),
                        }
                    )
            card_lines = []
        else:
            if ln.lower() == "logo":
                card_lines = ["logo"]
            else:
                card_lines.append(ln)
    return jobs


def parse_generic_body(msg: dict[str, str]) -> list[dict[str, str]]:
    jobs: list[dict[str, str]] = []
    body = msg.get("body", "")
    for match in re.finditer(
        r"https?://(?:(?:nz\.)?seek\.com(?:\.au)?/job/\d+|(?:www\.)?trademe\.co\.nz/a/jobs/[^\s)>\]]+|(?:nz\.)?indeed\.com/viewjob\?[^\s)>\]]+|(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/\d+[^\s)>\]]*)",
        body,
    ):
        raw_url = match.group(0)
        jobs.append(
            {
                "source": msg.get("from", "Email Job Alert"),
                "title": msg.get("subject", "Untitled role"),
                "company": "",
                "location": "",
                "url": canonicalize_url(raw_url),
                "raw_url": raw_url,
                "posted_hint": "",
                "email_subject": msg.get("subject", ""),
                "email_date": msg.get("date", ""),
                "email_id": msg.get("id", ""),
            }
        )
    return jobs


def load_existing_keys(csv_paths: list[Path]) -> tuple[set[str], set[tuple[str, str, str]]]:
    urls: set[str] = set()
    triples: set[tuple[str, str, str]] = set()
    for p in csv_paths:
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                u = (row.get("url") or row.get("job_url") or row.get("canonical_url") or "").strip()
                if u:
                    urls.add(canonicalize_url(u))
                comp = row.get("company") or row.get("employer") or ""
                title = row.get("title") or row.get("role") or ""
                loc = row.get("location") or ""
                if comp and title:
                    triples.add(normalize_key(comp, title, loc))
    return urls, triples


def parse_alerts_text(
    raw_text: str,
    existing_csvs: list[Path] | None = None,
    extra_ignore_senders: list[str] | None = None,
) -> dict:
    messages = split_messages(raw_text)
    existing_urls, existing_triples = load_existing_keys(existing_csvs or [])

    seen_urls: set[str] = set(existing_urls)
    seen_triples: set[tuple[str, str, str]] = set(existing_triples)
    candidates: list[dict[str, str]] = []
    skipped_noise = 0
    skipped_duplicates = 0

    for msg in messages:
        if is_noise_message(msg, extra_ignore_senders):
            skipped_noise += 1
            continue
        sender = msg.get("from", "").lower()
        if "linkedin.com" in sender:
            extracted = parse_linkedin_body(msg)
        elif "seek.co.nz" in sender or "seek.com" in sender:
            extracted = parse_seek_body(msg)
        else:
            extracted = parse_generic_body(msg)

        for job in extracted:
            canon = job["url"]
            triple = normalize_key(job["company"], job["title"], job["location"])
            # Deduplicate by canonical URL (except opaque SEEK redirect links which differ per email)
            is_opaque_redirect = "url.s.seek.co.nz" in canon
            if (not is_opaque_redirect and canon in seen_urls) or (
                triple[0] and triple[1] and triple in seen_triples
            ):
                skipped_duplicates += 1
                continue
            if not is_opaque_redirect:
                seen_urls.add(canon)
            if triple[0] and triple[1]:
                seen_triples.add(triple)
            candidates.append(job)

    return {
        "messagesParsed": len(messages),
        "skippedNoiseMessages": skipped_noise,
        "skippedDuplicates": skipped_duplicates,
        "newCandidateCount": len(candidates),
        "candidates": candidates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Path to raw Gmail text dump (defaults to stdin)")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    parser.add_argument(
        "--existing-csv",
        action="append",
        type=Path,
        default=[],
        help="Existing CSV(s) for deduplication (may be passed multiple times)",
    )
    parser.add_argument("--profile", type=Path, help="Optional search-profile.json for ignoreSenders")
    args = parser.parse_args()

    raw_text = args.input.read_text(encoding="utf-8", errors="replace") if args.input else sys.stdin.read()
    ignore_senders: list[str] = []
    if args.profile and args.profile.exists():
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
        ignore_senders = profile.get("gmailAlerts", {}).get("ignoreSenders", [])

    result = parse_alerts_text(raw_text, existing_csvs=args.existing_csv, extra_ignore_senders=ignore_senders)
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload)


if __name__ == "__main__":
    main()
