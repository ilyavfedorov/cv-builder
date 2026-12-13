---
name: candidate-onboarding
description: Guide a new person step-by-step through setting up their complete automated job search in cv-builder: extracting cv-data.json from their existing CVs, configuring search-profile.json, connecting Gmail Job Alerts, populating their private gitignored application-profile.local.json for minimal-question applications, running a live test pull, and optionally scheduling a daily automation. Use when onboarding a new colleague or setting up a new candidate folder.
---

# Candidate Onboarding

Onboard a new candidate cleanly in ~10 minutes using an interactive, low-friction interview. Keep ALL personal data strictly inside `<person>/` (and private PII/declarations inside gitignored `<person>/application-profile.local.json`) so shared skills and scripts remain 100% generic.

## Stage 1 — Create candidate workspace & extract `cv-data.json`

1. Ask the candidate for:
   - Their preferred **full name** and short lowercase **folder slug** (e.g., `alex`)
   - Their existing CV file(s) (PDF, DOCX, or Markdown) — either dropped into `<person>/cv-history/` or attached directly in chat.
2. Scaffold their folder structure and canonical CSV headers deterministically:
   ```
   python scripts/init_candidate.py --slug <slug> --name "<Full Name>"
   ```
3. Read all provided CV files thoroughly and build `<person>/cv-data.json` following the verified-evidence schema (`contact`, `careerPreferences`, `summary`, `workExperience` newest-first with exact dates/titles/highlights/skills, `education`, `certifications`, `technicalToolkit`, and `developmentEvidence` / claim boundaries).
   - **Truthfulness rule:** Never invent dates, employers, skills, or metrics. Confirm any ambiguous end dates (especially their most recent role!) and explicit skill boundaries (things they do NOT want claimed on CVs).

## Stage 2 — Configure search criteria (`<person>/search-profile.json`)

Ask one compact grouped batch of questions (offer sensible local market suggestions if they are unsure about rates/salaries!):
1. **Target role families** (and whether they want separate rate/salary tracks, e.g. Leadership vs IC).
2. **Employment-type preferences**: permanent, contract, temp, fixed-term, or part-time (and preferred days/week if part-time). Set `employmentTypeScores` so their preferred work patterns rank highest.
3. **Compensation targets**: annual FTE floor & preferred, and contract hourly/daily floor & preferred (if open to contracting).
4. **Location & office limits**: allowed cities/suburbs, maximum office days/week, and allowed remote markets.
5. **Work style, bonus sectors & exclusions**:
   - Calm-work / culture priorities and red-flag signals,
   - Any **bonus sectors** (extra points without rejecting other industries) or strict sector requirements,
   - Any **excluded employers** (`excludedEmployers`, e.g., companies they never want to apply to),
   - Cover letter policy (default `only_when_form_requests`).

Write `<person>/search-profile.json`, update `<person>/career-framework/current-search-direction.md`, and draft 2–4 truthful briefs in `<person>/career-framework/positioning-briefs.md` tailored to their target role families.

## Stage 3 — Connect Gmail Job Alerts

1. Check `list_plugin_accounts` to see whether the official **Gmail** plugin (`antigravity-plugins-official/plugin/gmail`) is installed and connected to the candidate's job-search email address.
2. If not installed, recommend it with `<plugin-card catalog-id="antigravity-plugins-official/plugin/gmail"></plugin-card>` and pause while they install and sign into their job-search Gmail account.
3. Ask which Gmail label holds their job alert emails (recommend creating a Gmail filter for SEEK / LinkedIn / Trade Me job alert senders → label **`Job Alerts`**).
4. Verify the label exists using `gmail readonly labels` (with `AGY_ACCOUNT=<their-email>`) and update `gmailAlerts` in `<person>/search-profile.json`.

## Stage 4 — Populate private minimal-question Apply profile

Explain clearly that `<person>/application-profile.local.json` is **gitignored** (`*.local.json`) so personal PII and legal declarations never leave their machine or enter git.

Collect in one concise grouped message (so `job-apply` asks almost nothing on future forms):
1. **Identity & contact**: Preferred name, legal first/last name (if different), pronouns, phone, email, LinkedIn URL, GitHub/portfolio URL, residential address (clarifying street address is only entered when mandatory).
2. **Eligibility & languages**: Work rights / citizenship / sponsorship needed, driver licence class, languages + proficiency.
3. **Availability & leaving**: Notice period dropdown default (e.g. `2 weeks` or `4 weeks`), preferred start date, reason for leaving current/last employer, willingness to relocate.
4. **Standing legal & compliance defaults** (offer standard defaults so they can reply `"all defaults ok"` or note exceptions):
   - Criminal convictions outside Clean Slate / pending proceedings (`false`)
   - Court-convicted driving offences (`false`)
   - Bankruptcy or dishonesty convictions (`false`)
   - Health/medical conditions affecting core role duties (`false`)
   - Standing consent to standard credit, criminal, and AML/CFT checks (`true`)
   - Conflicts of interest / relatives at prospective employers (`false`)
   - Optional diversity/demographics (`leave_blank_or_prefer_not_to_say`) & marketing/talent pools (`false`)
   - References (`Available on request`)
   - Auto-delete oldest backed-up non-default SEEK CV if SEEK's 10-CV limit is hit (`true`/`false`).

Write `<person>/application-profile.local.json` and **verify it is gitignored**:
```
git check-ignore -v <person>/application-profile.local.json
```

## Stage 5 — Live smoke test & browser setup tips

1. Run the `job-market-refresh` skill once on `<person>`'s real Gmail `Job Alerts` (last 2–3 days) to confirm email parsing, deduplication, scoring, and tailored 2-page PDF CV generation via `scripts/render_cv.py` work end-to-end.
2. Let them inspect a generated CV PDF and test the `job-apply` skill on one role (confirming it stops right on the final **Submit** screen).
3. Share the 30-second Antigravity browser tip: add their main job boards (`https://nz.seek.com`, `https://www.linkedin.com`, `https://www.trademe.co.nz`, `https://url.s.seek.co.nz`) under **Settings → Browser → Browser Subagent → Browser Actuation Rules** to minimise repeat site prompts.

## Stage 6 — Optional daily automation

Once they are happy with the live test, offer to set up a daily scheduled pull using the built-in **`automation`** skill (reading `automation/SKILL.md` and creating a scheduled automation in their local timezone — never enabling it automatically; always pointing them to `[Open Automations Dashboard](sidecar://dashboard)` to turn it on).
