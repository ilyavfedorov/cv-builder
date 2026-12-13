---
name: seek-apply
description: Review saved SEEK jobs and prepare or complete SEEK and SEEK-linked employer applications using verified cv-data.json and gitignored application-profile.local.json. Delegates core minimal-question form filling and final-Submit handoff to the job-apply workflow. Use when asked to assess saved SEEK roles, continue a SEEK application, apply through SEEK, or verify its status.
---

# SEEK Apply

Handle a SEEK or SEEK-redirected employer application end to end while preserving the distinction between a draft, a SEEK "applied / visited employer site" marker, and an actual employer-confirmed submission.

## Shared minimal-question workflow

Follow `skills/job-apply/SKILL.md` for loading `<person>/cv-data.json` and `<person>/application-profile.local.json`, auto-filling all standing identity/eligibility/compensation/declaration defaults, drafting cover letters only when requested, staging uploads into `<Artifact Directory Path>/browser_sandbox/uploads/`, and **stopping on the final Review/Submit screen** for the candidate to verify and click **Submit**.

## SEEK-specific checks

1. **External redirects:** Many SEEK listings redirect to an employer ATS (Workday, SnapHire, SuccessFactors, PrevueAPSPro, Lever, etc.). Follow the redirect completely—a SEEK "visited employer site" marker does not mean an application was submitted.
2. **Saved CV slot limit & stale attachments:** SEEK caps saved CVs (typically 10) and often auto-selects the most recently uploaded CV from a prior role. Always replace the pre-selected CV with the exact tailored PDF for this vacancy and verify the visible filename before stopping at Submit. If the 10-CV limit is hit:
   - Check `formPolicies.autoDeleteOldestSeekResumeWhenFull` in `<person>/application-profile.local.json`.
   - When `true`, verify a local copy exists in `<person>/job-opportunities/`, delete the oldest non-default saved SEEK CV automatically (reporting which one was removed), and proceed with upload.
   - Otherwise, pause and ask the candidate which saved CV to delete.
3. **SEEK profile consistency:** Check any SEEK profile summary/history bundled alongside the application against `<person>/cv-data.json`. Flag material conflicts (such as outdated end dates or mismatched titles) rather than silently publishing conflicting history.
4. **Employer screening questions:** Answer SEEK Quick Apply screening questions truthfully from `cv-data.json` and `application-profile.local.json`. Only pause to ask the candidate if a question falls outside verified evidence or standing declarations.
5. **Post-submission ledger:** After the candidate clicks Submit and confirms receipt, log the application in `<person>/career-framework/application-ledger.csv` (and clear any entry in `application-pending.csv`).
