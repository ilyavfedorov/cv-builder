import unittest
from pathlib import Path
import json

from scripts.job_feed import score_row
from scripts.parse_job_alerts import parse_alerts_text


class BroadenedSearchPolicyTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads(
            Path("tanya/search-profile.json").read_text(encoding="utf-8")
        )

    def test_contract_part_time_scores_higher_than_permanent_full_time(self):
        base = {
            "company": "Acme NZ",
            "title": "Senior C# Developer",
            "location": "Auckland CBD",
            "work_mode": "Hybrid 2 days",
            "salary_min_nzd": "155000",
            "salary_max_nzd": "165000",
            "skills_fit_0_5": "4.5",
            "calm_fit_0_5": "4.0",
            "energy_fit_0_5": "4.0",
            "url": "https://example.com/1",
        }
        perm = score_row(dict(base, employment_type="Permanent full-time"), self.profile)
        contract_pt = score_row(
            dict(
                base,
                employment_type="Contract, part-time 3-4 days",
                salary_min_nzd="$120/hr",
                salary_max_nzd="$130/hr",
            ),
            self.profile,
        )
        self.assertGreater(float(contract_pt["total_score_100"]), float(perm["total_score_100"]))
        self.assertTrue(contract_pt["compensation_gate"].startswith("PASS"))
        self.assertEqual(contract_pt["role_track"], "ic_engineering_data")

    def test_role_tiered_compensation_leadership_vs_ic(self):
        # NZ$150k passes IC floor (140k) but fails Leadership floor (160k)
        ic_row = {
            "company": "DataCo",
            "title": "Senior SQL Developer",
            "location": "North Shore, Auckland",
            "work_mode": "Hybrid",
            "employment_type": "Permanent",
            "salary_min_nzd": "145000",
            "salary_max_nzd": "155000",
            "skills_fit_0_5": "4.5",
            "calm_fit_0_5": "4.0",
            "energy_fit_0_5": "4.5",
            "url": "https://example.com/2",
        }
        lead_row = dict(ic_row, title="Engineering Manager")
        ic_res = score_row(ic_row, self.profile)
        lead_res = score_row(lead_row, self.profile)

        self.assertEqual(ic_res["role_track"], "ic_engineering_data")
        self.assertFalse(ic_res["compensation_gate"].startswith("FAIL"))
        self.assertEqual(lead_res["role_track"], "leadership")
        self.assertTrue(lead_res["compensation_gate"].startswith("FAIL"))
        self.assertEqual(lead_res["recommendation"], "NO GO")

    def test_healthcare_is_bonus_not_hard_gate(self):
        row = {
            "company": "FinTech NZ",
            "title": "Technical Lead",
            "location": "Auckland CBD",
            "work_mode": "Remote",
            "employment_type": "Contract",
            "salary_min_nzd": "$125/hr",
            "salary_max_nzd": "$135/hr",
            "skills_fit_0_5": "4.0",
            "calm_fit_0_5": "3.5",
            "energy_fit_0_5": "4.0",
            "url": "https://example.com/3",
        }
        general = score_row(dict(row, mission_connection="unrelated"), self.profile)
        health = score_row(
            dict(
                row,
                mission_connection="healthcare",
                mission_evidence="Official healthcare provider engineering team",
            ),
            self.profile,
        )
        self.assertNotEqual(general["recommendation"], "NO GO")
        self.assertTrue(general["mission_gate"].startswith("PASS"))
        self.assertTrue(health["mission_gate"].startswith("BONUS"))
        self.assertGreater(float(health["total_score_100"]), float(general["total_score_100"]))

    def test_excluded_employer_hard_fails(self):
        row = {
            "company": "Datacom",
            "title": "Technical Lead",
            "location": "Auckland CBD",
            "work_mode": "Remote",
            "employment_type": "Contract",
            "salary_min_nzd": "$130/hr",
            "salary_max_nzd": "$140/hr",
            "skills_fit_0_5": "5.0",
            "calm_fit_0_5": "5.0",
            "energy_fit_0_5": "5.0",
            "url": "https://example.com/datacom",
        }
        res = score_row(row, self.profile)
        self.assertTrue(res["employer_gate"].startswith("FAIL"))
        self.assertEqual(res["recommendation"], "NO GO")

    def test_parse_job_alerts_seek_linkedin_and_noise(self):
        sample = """
From: LinkedIn <messages-noreply@linkedin.com>
Subject: Client Onboarding Executive viewed your profile
Date: Sat, 12 Dec 2026 09:22:01 +0000 (GMT)
---
Someone viewed your profile.

From: LinkedIn Job Alerts <jobalerts-noreply@linkedin.com>
Subject: Technical Lead at Moshtix
Date: Sun, 13 Dec 2026 01:22:01 +0000 (GMT)
---
Hi Tanya,
Moshtix is hiring for a Technical Lead role.
Technical Lead
Moshtix
Auckland
View job: https://www.linkedin.com/comm/jobs/view/4491909747/?trackingId=abc
---------------------------------------------------------
Software Developer | Remote
Crossing Hurdles
New Zealand
Apply with resume & profile
View job: https://www.linkedin.com/comm/jobs/view/4492876848/?trackingId=xyz
---------------------------------------------------------

From: SEEK Job Alerts <jobmail@s.seek.co.nz>
Subject: 2 new jobs for SQL Developer
Date: Sat, 12 Dec 2026 22:27:50 +0000 (UTC)
---
Hi Tanya,
Based on your saved search for SQL Developer, we've found 2 new jobs.

logo
[https://url.s.seek.co.nz/ss/c/logo1]

Software Engineer - Unleashed Software
Access APAC

Strong applicant

Auckland CBD, Auckland

[https://url.s.seek.co.nz/ss/c/job1]

View all matching jobs
[https://url.s.seek.co.nz/ss/c/all]
"""
        parsed = parse_alerts_text(sample)
        self.assertEqual(parsed["skippedNoiseMessages"], 1)
        self.assertEqual(parsed["newCandidateCount"], 3)
        urls = [c["url"] for c in parsed["candidates"]]
        self.assertIn("https://www.linkedin.com/jobs/view/4491909747", urls)
        self.assertIn("https://www.linkedin.com/jobs/view/4492876848", urls)
        self.assertEqual(parsed["candidates"][2]["company"], "Access APAC")
        self.assertEqual(parsed["candidates"][2]["location"], "Auckland CBD, Auckland")


if __name__ == "__main__":
    unittest.main()
