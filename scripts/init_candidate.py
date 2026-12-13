#!/usr/bin/env python3
"""Scaffold a new candidate workspace in cv-builder with consistent schemas.

Idempotent by default: creates missing directories, CSV logs with canonical
headers, starter markdown docs, and template JSON configs without overwriting
existing candidate data unless --force is specified.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

CSV_HEADERS = {
    "job-feed/current-jobs.csv": (
        "captured_date,source,company,title,location,work_mode,employment_type,"
        "salary_min_nzd,salary_max_nzd,url,skills_fit_0_5,calm_fit_0_5,energy_fit_0_5,"
        "calm_evidence,calm_risks,status,mission_connection,mission_evidence\n"
    ),
    "job-feed/scored-jobs.csv": (
        "captured_date,source,company,title,location,work_mode,employment_type,"
        "salary_min_nzd,salary_max_nzd,url,skills_fit_0_5,calm_fit_0_5,energy_fit_0_5,"
        "calm_evidence,calm_risks,status,mission_connection,mission_evidence,"
        "role_track,skills_score_30,calm_score_30,compensation_score_20,location_score_10,"
        "energy_score_10,employment_type_score,employment_type_note,mission_bonus,"
        "total_score_100,compensation_gate,mission_gate,location_gate,employer_gate,recommendation\n"
    ),
    "job-opportunities/generation-log.csv": (
        "generated_date,company,title,url,score,decision,positioning_brief,"
        "folder,markdown_cv,pdf_cv,verification_status\n"
    ),
    "career-framework/application-ledger.csv": (
        "company,role,submitted_date,submission_evidence,outcome,outcome_as_of,"
        "interview_meetings_documented,days_since_submission,source,vacancy_url,"
        "cv_used,next_action,seek_last_observed_status\n"
    ),
    "career-framework/application-pending.csv": (
        "company,role,portal_url,status,remaining_step,updated_date\n"
    ),
}


def sanitize_slug(slug: str) -> str:
    cleaned = re.sub(r"[^a-z0-9-]+", "-", slug.strip().lower()).strip("-")
    if not cleaned:
        raise ValueError("Candidate slug must contain at least one alphanumeric character.")
    if cleaned in {"scripts", "skills", "frameworks", "tests", "tmp", "output", "validation"}:
        raise ValueError(f"'{cleaned}' is a reserved project folder name.")
    return cleaned


def write_if_missing(path: Path, content: str, force: bool = False) -> bool:
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def init_candidate(slug: str, full_name: str, root: Path = ROOT, force: bool = False) -> dict:
    clean_slug = sanitize_slug(slug)
    person_dir = root / clean_slug
    today = date.today().isoformat()
    created: list[str] = []

    for sub in ("cv-history", "career-framework", "job-feed", "job-opportunities", "automations"):
        (person_dir / sub).mkdir(parents=True, exist_ok=True)

    # 1. Starter CSV files with canonical headers
    for rel, header in CSV_HEADERS.items():
        p = person_dir / rel
        if write_if_missing(p, header, force=force):
            created.append(str(p.relative_to(root)))

    # 2. Starter search-profile.json from template
    search_tpl = root / "frameworks/search-profile.template.json"
    if search_tpl.exists():
        profile = json.loads(search_tpl.read_text(encoding="utf-8"))
        profile["candidate"] = full_name
        profile["marketDate"] = today
        profile["careerFocus"]["confirmedDate"] = today
        sp_path = person_dir / "search-profile.json"
        if write_if_missing(sp_path, json.dumps(profile, indent=2) + "\n", force=force):
            created.append(str(sp_path.relative_to(root)))

    # 3. Starter private gitignored application-profile.local.json from template
    app_tpl = root / "frameworks/application-profile.template.json"
    if app_tpl.exists():
        app_prof = json.loads(app_tpl.read_text(encoding="utf-8"))
        app_prof["lastConfirmedDate"] = today
        app_prof["identity"]["preferredFullName"] = full_name
        parts = full_name.strip().split()
        if parts:
            app_prof["identity"]["preferredFirstName"] = parts[0]
            app_prof["identity"]["preferredLastName"] = " ".join(parts[1:]) if len(parts) > 1 else ""
        ap_path = person_dir / "application-profile.local.json"
        if write_if_missing(ap_path, json.dumps(app_prof, indent=2) + "\n", force=force):
            created.append(str(ap_path.relative_to(root)))

    # 4. Starter markdown framework docs
    docs = {
        "career-framework/current-search-direction.md": f"""# Current search direction — {full_name}

Confirmed {today}.

- **Target role families:** *(populated during onboarding)*
- **Preferred employment types:** *(populated during onboarding)*
- **Rate / salary targets:** *(populated during onboarding)*
- **Location & office limits:** *(populated during onboarding)*
- **Bonus sectors & excluded employers:** *(populated during onboarding)*
- **Skills boundaries:** Use only verified facts from `../cv-data.json`.
""",
        "career-framework/positioning-briefs.md": f"""# CV positioning briefs — {full_name}

Every claim must trace strictly to `../cv-data.json`. Never invent skills, dates, titles, or metrics.

## Primary Role Brief

**Promise:** *(Tailored during onboarding from verified CV history.)*

Lead with:
- *(Top 4-5 verified strengths and outcomes)*

## Selection rule

Choose one primary positioning brief that matches the vacancy's core outcome.
""",
        "career-framework/tailored-cv-policy.md": """# Tailored CV policy

## Generation trigger
- Newly discovered vacancy scoring >= `cvGenerationThreshold` (default 70.0/100) without a hard location, rate, or excluded-employer failure.
- Canonical URL not already in `../job-opportunities/generation-log.csv`.

## Truthfulness & formatting rules
1. Use only facts verified in `../cv-data.json`. Never change titles, employers, dates, or qualifications.
2. Target 2 A4 pages (max 3). Render via `python scripts/render_cv.py <input.md> <output.pdf>`.
3. Never include private salary targets, calm-work notes, internal scores, or recruiter questions in the CV.
4. Keep cover letters deferred until an application form requests one (unless `coverLetterPolicy` specifies otherwise).
""",
        "automations/job-market-refresh.md": f"""# Daily automation: {full_name} Gmail Job Alerts refresh

**Schedule:** Daily (recommended 9:00 AM local time via Antigravity `/automation`)
**Candidate folder:** `{clean_slug}`

## Prompt

Run the `job-market-refresh` skill for `{clean_slug}`:
1. Read `{clean_slug}/search-profile.json`, `{clean_slug}/cv-data.json`, `{clean_slug}/job-feed/current-jobs.csv`, `{clean_slug}/job-opportunities/generation-log.csv`, and `{clean_slug}/career-framework/application-ledger.csv`.
2. Pull recent job alerts from the configured Gmail account and label using `gmail readonly`, parse and deduplicate with `scripts/parse_job_alerts.py`.
3. Fetch full job descriptions for promising matches, score with `scripts/job_feed.py`, and prepare verified 2-page PDF CVs via `scripts/render_cv.py` for qualifying roles.
4. Present the shortlist with clickable job and PDF links plus interactive multi-select checkboxes (`ask_question`) to kick off `job-apply` for confirmed roles.
""",
    }
    for rel, body in docs.items():
        p = person_dir / rel
        if write_if_missing(p, body, force=force):
            created.append(str(p.relative_to(root)))

    return {
        "slug": clean_slug,
        "fullName": full_name,
        "directory": str(person_dir),
        "createdFiles": created,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True, help="Lowercase folder slug for the candidate (e.g. alex)")
    parser.add_argument("--name", required=True, help="Candidate full name (e.g. 'Alex Smith')")
    parser.add_argument("--force", action="store_true", help="Overwrite existing starter files")
    args = parser.parse_args()

    result = init_candidate(args.slug, args.name, force=args.force)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
