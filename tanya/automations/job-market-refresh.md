# Daily automation: Tanya Gmail Job Alerts refresh

**Schedule:** Daily (recommended 9:00 AM `Pacific/Auckland`, configured via Antigravity `/automation`)
**Project:** Local project `C:\Source\cv-builder`
**Candidate folder:** `tanya`
**Gmail source:** `tt.korenev@gmail.com` → label `Job Alerts` (`label:job-alerts`)

## Prompt

Run the `job-market-refresh` skill for `tanya` in `C:\Source\cv-builder`:

1. Read `tanya/search-profile.json`, `tanya/cv-data.json`, `tanya/job-feed/current-jobs.csv`, `tanya/job-opportunities/generation-log.csv`, `tanya/career-framework/application-ledger.csv`, `tanya/career-framework/current-search-direction.md`, `tanya/career-framework/positioning-briefs.md`, and `tanya/career-framework/tailored-cv-policy.md`.
2. Pull new job alert emails from Gmail (`AGY_ACCOUNT=tt.korenev@gmail.com`, `label:job-alerts`, lookback since last refresh or `newer_than:2d`) and parse job cards with `scripts/parse_job_alerts.py`, ignoring non-job notifications (such as LinkedIn profile views).
3. Deduplicate against `current-jobs.csv`, `generation-log.csv`, and `application-ledger.csv`. Pre-filter obviously incompatible locations before fetching full descriptions.
4. Fetch full vacancy descriptions for promising candidates, score them with `scripts/job_feed.py`, and append genuinely new rows to `tanya/job-feed/current-jobs.csv` and `tanya/job-feed/scored-jobs.csv`.
5. For qualifying roles (score >= 70.0 and no hard location/rate failure), create a short-slug dated folder under `tanya/job-opportunities/`, save `job-description.md` and `analysis.md`, generate a truthful 2-page tailored Markdown CV + PDF via `scripts/render_tanya_cv.py` (do NOT draft cover letters yet — cover letters are only drafted during Apply if requested by the form), verify PDF quality, and log to `tanya/job-opportunities/generation-log.csv`.
6. Present the qualifying roles in a concise summary with clickable job links and tailored CV PDF links, followed by interactive multi-select checkboxes (`ask_question` with `is_multi_select: true`) so Tanya can tick the roles she wants to apply for with the `job-apply` skill.
