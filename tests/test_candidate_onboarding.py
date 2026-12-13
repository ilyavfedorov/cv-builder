import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.init_candidate import init_candidate, sanitize_slug
from scripts.job_feed import score_row


class CandidateOnboardingTests(unittest.TestCase):
    def test_sanitize_slug_rejects_reserved_names(self):
        self.assertEqual(sanitize_slug("  Alex Smith! "), "alex-smith")
        for reserved in ("scripts", "skills", "frameworks", "tests"):
            with self.assertRaises(ValueError):
                sanitize_slug(reserved)

    def test_init_candidate_scaffolds_valid_profile_and_csvs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            # Copy real templates into temp root
            fw = tmp_root / "frameworks"
            fw.mkdir()
            for name in ("search-profile.template.json", "application-profile.template.json"):
                (fw / name).write_text(
                    (Path("frameworks") / name).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )

            result = init_candidate("alex", "Alex Smith", root=tmp_root)
            self.assertEqual(result["slug"], "alex")

            person = tmp_root / "alex"
            sp = json.loads((person / "search-profile.json").read_text(encoding="utf-8"))
            self.assertEqual(sp["candidate"], "Alex Smith")
            self.assertIn("excludedEmployers", sp)

            ap = json.loads((person / "application-profile.local.json").read_text(encoding="utf-8"))
            self.assertEqual(ap["identity"]["preferredFullName"], "Alex Smith")
            self.assertEqual(ap["identity"]["preferredFirstName"], "Alex")
            self.assertEqual(ap["identity"]["preferredLastName"], "Smith")

            # Verify scaffolded profile scores cleanly with job_feed.score_row
            scored = score_row(
                {
                    "company": "ExampleCo",
                    "title": "Software Engineer",
                    "location": "Auckland",
                    "work_mode": "Hybrid",
                    "employment_type": "Permanent",
                    "salary_min_nzd": "135000",
                    "salary_max_nzd": "145000",
                    "skills_fit_0_5": "4.0",
                    "calm_fit_0_5": "4.0",
                    "energy_fit_0_5": "4.0",
                    "url": "https://example.com/job/1",
                },
                sp,
            )
            self.assertIn("total_score_100", scored)
            self.assertNotEqual(scored["recommendation"], "NO GO")

            # Verify CSV headers exist and parse cleanly
            for rel in (
                "job-feed/current-jobs.csv",
                "job-opportunities/generation-log.csv",
                "career-framework/application-ledger.csv",
            ):
                with (person / rel).open("r", encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertTrue(len(reader.fieldnames or []) >= 5)

            # Second call is idempotent (creates 0 new files)
            second = init_candidate("alex", "Alex Smith", root=tmp_root)
            self.assertEqual(second["createdFiles"], [])


if __name__ == "__main__":
    unittest.main()
