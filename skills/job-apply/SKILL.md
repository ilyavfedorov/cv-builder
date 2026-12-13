---
name: job-apply
description: Fill online job applications (SEEK, LinkedIn, Trade Me, Workday, SnapHire, PrevueAPSPro, Lever, Greenhouse, or employer portals) with minimal user questions using a candidate's verified cv-data.json and gitignored application-profile.local.json, stopping on the final Submit screen for quick human review and submission. Use when a candidate confirms roles to apply for.
---

# Job Apply (Minimal-Question Assisted Submission)

Complete online job applications accurately and quickly using pre-confirmed standing answers, pausing only for genuinely missing/unusual questions and ALWAYS stopping right before final submission so the candidate can inspect and click **Submit**.

## Step 0 — Load authoritative & private candidate profiles

Identify `<person>` and the exact confirmed vacancy folder(s) under `<person>/job-opportunities/`. Match by employer, title, and canonical URL—never reuse a CV from a different role.

Read:
- `<person>/cv-data.json` (verified work history, skills, dates, qualifications, claim boundaries)
- `<person>/application-profile.local.json` (gitignored private profile containing residential address, legal name, contact details, LinkedIn URL, work eligibility, driver licence, languages, availability/notice, reason for leaving, role-track compensation defaults, standing legal/compliance declarations, and form policies)
- The vacancy folder's `job-description.md`, `analysis.md`, and tailored CV PDF

If `<person>/application-profile.local.json` does not exist, copy `frameworks/application-profile.template.json` as a guide and ask the candidate once for the missing setup answers before filling forms.

## Step 1 — Inspect the complete form first

1. Stage the vacancy's exact tailored CV PDF into `<Artifact Directory Path>/browser_sandbox/uploads/<cv-filename>.pdf` (single-segment filename) so the `browser` subagent can upload it.
2. Delegate to the `browser` subagent (`Model: "flash"`) to open the vacancy's canonical URL, follow the Apply flow (including external employer redirects), and inspect ALL form pages/fields, required attachments, screening questions, and declarations.
3. **Login / 2FA / CAPTCHA handling:**
   - If the employer portal or job board requires sign-in, 2FA, or a CAPTCHA, pause immediately and ask the candidate to complete sign-in/CAPTCHA directly in the browser pane.
   - Never solve or bypass a CAPTCHA.
   - Once the candidate confirms they are signed in, resume the SAME `browser` subagent via `send_message` so the open tab and session are preserved.

## Step 2 — Auto-answer using standing profile (minimal questions)

Map every standard question automatically from `<person>/application-profile.local.json` and `<person>/cv-data.json` **without interrupting the candidate**:

- **Identity & Contact:** Preferred name for general fields; `legalFirstName` / `legalLastName` for explicit legal-name fields; email; phone; pronouns (when asked); LinkedIn URL.
- **Address:** Fill city/region (`Whangaparaoa` / `Auckland` etc.) by default; populate full street address and postcode ONLY when the form requires a residential address (unless `volunteerOptionalStreetAddress` is `true`).
- **Work Eligibility & Licences:** `workRights`, NZ/AU citizenship/residency, sponsorship (`false`), driver licence, willingness to relocate.
- **Languages:** Populate from `languages` array with exact recorded proficiency.
- **Availability & Leaving:** Use `noticePeriodAnswer` / `availableFrom` and `reasonForLeavingLastRole`.
- **Compensation:** Select the matching track from `compensationDefaultsNzd` (e.g., `leadership` vs `ic_engineering_data`) and match contract hourly/daily vs permanent annual format automatically. Note part-time pro-rata only if the form asks for free-text context.
- **Standing Declarations:** Apply confirmed boolean defaults for:
  - Criminal convictions outside Clean Slate / pending criminal proceedings
  - Court-convicted driving offences
  - Bankruptcy or dishonesty convictions
  - Health/medical conditions affecting core role duties
  - Standing consent to standard credit, criminal, and AML/CFT watchlist checks
  - Conflicts of interest / relatives working at employer
  - Previous employment at employer (`true` only if employer matches `previouslyEmployedAtEmployers`, else `defaultPreviouslyEmployedElsewhere`)
- **Optional Diversity & Marketing:** Follow `formPolicies`—leave optional demographic/ethnicity/gender fields blank (or choose `"Prefer not to say"` if mandatory), and leave marketing, talent-pool, and SMS/WhatsApp alerts unchecked.
- **References:** Use `referencesText` (e.g., `"Available on request"`).
- **Truthfulness on screening questions:** Answer technical/experience screening questions strictly from `cv-data.json`. Never invent years of experience with unverified tools or claim unestablished skills.

### Cover letter on demand

Check `formPolicies.coverLetterPolicy` (default `only_when_form_requests`):
- If the form does **not** ask for a cover letter (or marks it optional and unhelpful), skip it.
- If the form requires a cover letter (or has a prominent cover-letter upload/text box that materially helps explain availability, part-time/contract preference, or transferable strengths), draft a crisp 1-page truthful cover letter grounded strictly in `cv-data.json` + `job-description.md`, save it in the opportunity folder, render PDF via `python scripts/render_cv.py`, and stage it into `<Artifact Directory Path>/browser_sandbox/uploads/`.

### When to pause and ask the candidate

Ask the candidate ONLY when a form has:
1. Unusual legal/compliance wording not covered by `standingDeclarations`,
2. An open-ended role-specific question that cannot be answered truthfully from `cv-data.json`,
3. Mandatory referee contact details (never invent referee details), or
4. An employer-specific conflict, security clearance, or custom rate negotiation choice.

Always batch any missing items into **one single concise message** so the candidate replies once per application at most.

## Step 3 — Populate form, verify, and STOP at Submit

1. Instruct the `browser` subagent to fill all verified fields, upload the exact tailored CV PDF (and cover letter if created), and verify:
   - Visible uploaded filename(s) match the current vacancy (no stale SEEK/profile CV left attached!),
   - Any bundled SEEK/LinkedIn profile details do not conflict with `cv-data.json`,
   - All required fields are filled accurately, honeypot fields are blank, and optional marketing/diversity boxes remain unchecked.
2. **MANDATORY STOP GATE:** Instruct the `browser` subagent to navigate to the final Review / Submit page and **STOP before clicking the final Submit button**, keeping the browser tab open for the candidate.
3. Show the candidate a compact verification summary:
   - **Role & Employer** (+ portal/URL)
   - **Documents attached** (exact filenames)
   - **Key answers filled** (availability, rate/salary, declarations, notable screening answers)
   - **Action needed:** *"The form is open and ready in the browser — please quickly check it over and click **Submit**, then let me know so I can log it!"*

## Step 4 — Record outcome

After the candidate confirms they clicked Submit (or if an application is paused mid-flow):
- Update `<person>/career-framework/application-ledger.csv` with date, employer, role, canonical URL, documents used, and status (`Submitted - candidate confirmed` or `Submitted - receipt verified`).
- If paused before completion, record the exact resume URL and remaining step in `<person>/career-framework/application-pending.csv` (and remove once submitted).
- If multiple jobs were checked in the batch, move cleanly to the next confirmed role once the current one is handed off or completed.
