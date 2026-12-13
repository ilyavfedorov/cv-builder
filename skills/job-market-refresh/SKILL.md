---
name: job-market-refresh
description: Pull new job opportunities from a candidate's Gmail Job Alerts (and configured boards when enabled), deduplicate and score live vacancies against search-profile.json, generate truthful tailored PDF CVs for qualifying roles, and present an interactive checkbox review to kick off applications. Use for daily or on-demand job pulls.
---

# Job Market Refresh

Run a repeatable, evidence-based daily job pull driven entirely by `<person>/search-profile.json` and `<person>/cv-data.json`. Keep all personal rules inside the candidate folder—never hardcode personal preferences in this skill.

## Step 0 — Load candidate context

Identify the candidate folder (`<person>`). If multiple candidate folders exist and the target candidate is unclear, ask which one to run.

Read:
- `<person>/search-profile.json` (Gmail alert settings, role tracks, rate/salary thresholds, employment-type preferences, location limits, calm-work signals, sector bonuses, CV threshold, cover-letter policy)
- `<person>/cv-data.json` (authoritative career facts and boundaries)
- `<person>/career-framework/current-search-direction.md`, `positioning-briefs.md`, and `tailored-cv-policy.md` (when present)
- `<person>/job-feed/current-jobs.csv`, `<person>/job-opportunities/generation-log.csv`, and `<person>/career-framework/application-ledger.csv` (for deduplication)

## Step 1 — Pull and parse Gmail Job Alerts

When `gmailAlerts.enabled` is `true`:
1. Use the Gmail plugin CLI (`gmail`) with the configured account (`gmailAlerts.account`) and label (`gmailAlerts.label`, e.g., `job-alerts`):
   - On Windows PowerShell: `$env:AGY_ACCOUNT = "<account>"; gmail readonly search "label:<label> newer_than:<lookbackDays>d" --max 25`
   - Never put double quotes `"` inside Windows query strings.
   - Check `list_plugin_accounts` first if unsure whether the candidate's Gmail account is connected; if not connected, ask them to connect it in Plugins Manager.
2. Read the recent job-alert emails in batch (`gmail readonly read "label:<label> newer_than:<lookbackDays>d" --max 15` or targeted `gmail readonly get <id>` calls for non-noise senders) and save the plain-text output to a scratch file under `<Artifact Directory Path>/scratch/job-alerts-raw.txt`.
3. Parse, filter out non-job notifications (such as LinkedIn profile views), and deduplicate against existing CSVs with:
   ```
   python scripts/parse_job_alerts.py --input <raw-file> --profile <person>/search-profile.json --existing-csv <person>/job-feed/current-jobs.csv --existing-csv <person>/job-opportunities/generation-log.csv --existing-csv <person>/career-framework/application-ledger.csv
   ```
4. If `gmailAlerts.sourcesOnly` is `false` and `requiredJobBoards` are configured, also search each configured job board separately and merge deduplicated leads.

## Step 2 — Pre-screen and fetch full vacancy details

1. Quickly pre-filter extracted alert cards to skip obvious non-matches before fetching pages (for example: employers listed in `excludedEmployers`, cities outside `allowedOfficeAreas` with no remote option, or clearly mismatched junior/unrelated domains). Keep a brief count of skipped items for transparency.
2. For every promising candidate, fetch the live vacancy details to obtain the **canonical URL**, full job description, employment type (contract / temp / part-time / fixed-term / permanent), work mode & office days, advertised rate/salary, calm-work signals/risks, and closing date:
   - Prefer `search_web` first for publicly indexed SEEK, LinkedIn, Trade Me, or employer listings.
   - When an opaque tracking redirect (such as `url.s.seek.co.nz/...`) or JS-rendered page cannot be resolved cleanly via search, use the `browser` subagent (`Model: "flash"`) to open the link and read the live advert.
3. Never invent salary, contract rate, work mode, office-day limits, or calm-work evidence. Preserve unknowns explicitly as verification questions.

## Step 3 — Score and record

1. Append genuinely new vacancies to `<person>/job-feed/current-jobs.csv` using its existing column schema (including `employment_type`, `salary_min_nzd`, `salary_max_nzd`, `skills_fit_0_5`, `calm_fit_0_5`, `energy_fit_0_5`, `calm_evidence`, `calm_risks`, `mission_connection`, `mission_evidence`).
2. Run the project scorer:
   ```
   python scripts/job_feed.py --profile <person>/search-profile.json --input <person>/job-feed/current-jobs.csv --output <person>/job-feed/scored-jobs.csv
   ```
3. Inspect the scored output and verify role-track detection, compensation/location gates, employment-type preference weighting, and any sector bonus.

## Step 4 — Prepare truthful tailored CVs for qualifying roles

For each newly discovered role that clears `cvGenerationThreshold` (default `70.0`) without a hard `FAIL` on location or compensation (and whose canonical URL is not already in `generation-log.csv`):

1. Create a dated opportunity folder under `<person>/job-opportunities/`:
   - Format: `YYYY-MM-DD <short-slug> - PREPARED`
   - **Cap `<short-slug>` to at most 45 characters** (lowercase, hyphenated) so Windows file paths stay safely under MAX_PATH.
2. Save:
   - `job-description.md` (canonical URL, capture date, source, and full extracted description)
   - `analysis.md` (score breakdown, detected role track, employment type, salary/rate evidence, calm-work signals & risks, sector bonus if any, and verification questions for recruiter/interview)
   - `<Candidate_Name>_CV_<ShortCompany>.md` — a truthful, 2-page tailored Markdown CV using one primary positioning brief from `positioning-briefs.md` and strictly grounded in `<person>/cv-data.json`.
     - Never invent skills, dates, titles, employers, or metrics.
     - Keep internal scores, salary expectations, calm-work notes, and verification questions OUT of the CV.
3. Render the PDF with:
   ```
   python scripts/render_cv.py "<input.md>" "<output.pdf>"
   ```
4. Verify the PDF opens cleanly, contains the candidate's name, and is 2 pages (or at most 3) with no blank trailing pages.
5. **Cover letter policy:** Check `coverLetterPolicy` in `search-profile.json`. When set to `only_when_form_requests`, do **not** generate cover letters during refresh—defer cover letter drafting to `job-apply` only if the application form requests one.
6. Append the result to `<person>/job-opportunities/generation-log.csv`.

## Step 5 — Interactive review and checkbox approval

1. Present a concise, scannable review of the qualifying new roles showing for each:
   - Score, role track, and employment type badge (e.g., `Contract · Part-time`, `Contract`, `Permanent`)
   - Company, title, location/work mode, and advertised rate/salary (or `Not stated`)
   - 1–2 line fit summary + calm-work signals/risks + healthcare/research bonus if applicable
   - Clickable canonical job URL and clickable `file:///` link to the tailored CV PDF
2. Briefly note how many alert emails were scanned, how many non-job/duplicate/out-of-scope cards were filtered out, and any borderline `RESEARCH` roles worth a glance. If nothing clears the bar, say so plainly.
3. When one or more qualifying roles are prepared, immediately call `ask_question` with `is_multi_select: true` presenting each qualifying role as a checkbox option (plus `"None right now — keep drafts only"`), asking which roles the candidate confirms **Yes** to apply for.
4. For every role the candidate ticks **Yes**, immediately proceed with the `job-apply` skill.

Preparing local drafts NEVER authorises uploading documents, submitting applications, or contacting employers/recruiters until the candidate confirms via the checkboxes and reviews the populated form.
