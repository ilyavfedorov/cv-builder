# Onboarding a New Person to `cv-builder`

Want the same automated daily job search, tailored 2-page PDF CVs, checkbox review, and minimal-question application filler? Setup takes about **10 minutes**.

## Before you start (2 minutes)

1. **Have your latest CV ready** (PDF, Word, or Markdown).
2. **Set up a `Job Alerts` label in Gmail** (recommended):
   - Create saved job alerts on **SEEK**, **LinkedIn**, and/or **Trade Me Jobs**.
   - In Gmail, create a filter that automatically applies the label **`Job Alerts`** to emails from `jobmail@s.seek.co.nz`, `jobalerts-noreply@linkedin.com`, etc.
3. **Open this repository in Antigravity** and install the official **Gmail** plugin (the onboarding skill will prompt you with an install card if you haven't yet).

## Run the guided onboarding

Start a new chat in this workspace and say:

> **Onboard me using the `candidate-onboarding` skill.**

The assistant will walk you through:
1. Creating your personal folder (`<your-name>/`) and extracting your factual `cv-data.json` from your existing CV(s).
2. Setting your target roles, contract/part-time/permanent preferences, rate/salary bands, location limits, calm-work criteria, bonus sectors, and excluded employers in `<your-name>/search-profile.json`.
3. Connecting your Gmail `Job Alerts` label.
4. Saving your private contact details, notice period, and standing application declarations into **`<your-name>/application-profile.local.json`** *(automatically gitignored — never committed or pushed to GitHub)*.
5. Running a live test pull on your recent Job Alerts, reviewing your first tailored 2-page PDF CV, and optionally testing `job-apply` (which always stops on the final **Submit** screen for your review).
6. Setting up a daily schedule via `/automation` so fresh matches arrive ready for your checkboxes every morning.

## Privacy note

- Files matching `*.local.json`, `*.local.md`, and `*.local.yaml` are ignored by `.gitignore`.
- Keep residential addresses, legal declarations, and private contact details exclusively inside `<your-name>/application-profile.local.json`.
- If you share this repository with friends/colleagues, avoid committing signed contracts or personal IDs into the repo folder.
