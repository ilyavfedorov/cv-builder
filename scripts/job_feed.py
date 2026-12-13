#!/usr/bin/env python3
"""Normalize and score job-alert exports for a candidate search profile.

Supports both legacy single-tier profiles (including mission-gated research
profiles) and broadened multi-track profiles with:
- role-tiered annual and contract (hourly/daily) compensation thresholds,
- employment-type preference scoring (e.g. contract / temp / part-time boost),
- optional sector bonus points without hard sector rejection.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


REQUIRED_COLUMNS = {"company", "title", "location", "url"}


def number(value: str) -> float | None:
    if not value:
        return None
    text = str(value).strip().lower()
    # Handle shorthand like "$180k" or "175k"
    k_match = re.search(r"(\d+(?:\.\d+)?)\s*k\b", text)
    if k_match:
        return float(k_match.group(1)) * 1000.0
    cleaned = re.sub(r"[^0-9.]", "", text)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def detect_rate_unit(raw_min: str, raw_max: str, low: float | None, high: float | None, employment_type: str) -> str:
    combined = f"{raw_min} {raw_max}".lower()
    if any(tok in combined for tok in ("/hr", "/h", "per hour", "hourly", "p/h", "p.h")):
        return "hourly"
    if any(tok in combined for tok in ("/day", "/d", "per day", "daily", "p/d")):
        return "daily"
    if any(tok in combined for tok in ("/yr", "per annum", "p.a", "annual", "k")):
        return "annual"
    sample = high if high is not None else low
    if sample is not None:
        if sample < 450:
            return "hourly"
        if sample < 5000:
            return "daily"
    if "contract" in employment_type or "temp" in employment_type:
        if sample is not None and sample < 5000:
            return "daily" if sample >= 450 else "hourly"
    return "annual"


def bounded_score(value: str) -> float:
    parsed = number(value)
    return max(0.0, min(5.0, parsed if parsed is not None else 0.0))


def detect_role_track(row: dict[str, str], profile: dict) -> tuple[str, dict | None]:
    tracks = profile.get("roleTracks")
    if not tracks:
        return "default", None
    explicit = (row.get("role_track") or "").strip()
    if explicit and explicit in tracks:
        return explicit, tracks[explicit]
    title = (row.get("title") or "").lower()
    # Check leadership first so "Technical Lead - C#/.NET" maps to leadership
    ordered_keys = sorted(tracks.keys(), key=lambda k: 0 if "lead" in k or "manage" in k else 1)
    for key in ordered_keys:
        cfg = tracks[key]
        keywords = [kw.lower() for kw in cfg.get("titleKeywords", [])]
        if any(kw in title for kw in keywords):
            return key, cfg
    default_key = "ic_engineering_data" if "ic_engineering_data" in tracks else next(iter(tracks))
    return default_key, tracks[default_key]


def compensation_score(
    row: dict[str, str],
    preferred: float,
    minimum: float,
    max_points: float = 20.0,
    track_cfg: dict | None = None,
) -> tuple[float, str]:
    raw_min = row.get("salary_min_nzd", "") or ""
    raw_max = row.get("salary_max_nzd", "") or ""
    low = number(raw_min)
    high = number(raw_max)
    emp = (row.get("employment_type") or "").lower()
    unit = detect_rate_unit(raw_min, raw_max, low, high, emp)

    eff_min = minimum
    eff_pref = preferred
    unit_label = "annual"
    if track_cfg:
        if unit == "hourly" and track_cfg.get("contractHourlyMinNzd"):
            eff_min = float(track_cfg["contractHourlyMinNzd"])
            eff_pref = float(track_cfg.get("contractHourlyPreferredNzd", eff_min * 1.12))
            unit_label = "hourly"
        elif unit == "daily" and track_cfg.get("contractDailyMinNzd"):
            eff_min = float(track_cfg["contractDailyMinNzd"])
            eff_pref = float(track_cfg.get("contractDailyPreferredNzd", eff_min * 1.12))
            unit_label = "daily"
        elif track_cfg.get("permanentMinNzd"):
            eff_min = float(track_cfg["permanentMinNzd"])
            eff_pref = float(track_cfg.get("permanentPreferredNzd", eff_min * 1.12))
            unit_label = "annual"

    scale = max_points / 20.0
    if high is not None and high < eff_min:
        return 0.0, f"FAIL: advertised maximum ({unit_label}) is below the {eff_min:g} floor"
    if low is None and high is None:
        return round(8.0 * scale, 1), "VERIFY: compensation not advertised"
    if low is not None and low >= eff_pref:
        return round(20.0 * scale, 1), f"PASS: advertised minimum meets preferred {unit_label} target"
    if high is not None and high >= eff_pref:
        return round(16.0 * scale, 1), f"VERIFY: preferred {unit_label} target is within advertised range"
    return round(12.0 * scale, 1), f"VERIFY: meets {unit_label} floor ({eff_min:g}) but below preferred target"


def location_score(row: dict[str, str], profile: dict, max_points: float = 10.0) -> tuple[float, str]:
    text = " ".join([row.get("location", ""), row.get("work_mode", "")]).lower()
    scale = max_points / 10.0
    if "remote" in text:
        # Check allowedRemoteMarkets if remote mentions a specific excluded region?
        # Keep simple & backwards-compatible: remote in NZ/AU or unspecified remote passes.
        return round(10.0 * scale, 1), "PASS: remote-compatible"
    allowed = [item.lower() for item in profile["hardFilters"]["allowedOfficeAreas"]]
    if any(place in text for place in allowed):
        if "onsite" in text or "on-site" in text or "5 days" in text:
            return round(4.0 * scale, 1), "VERIFY: location allowed but on-site cadence may exceed max office days"
        return round(8.0 * scale, 1), "VERIFY: location allowed; confirm office days"
    return 0.0, "FAIL: location does not match profile"


def employment_type_score(row: dict[str, str], profile: dict, max_points: float) -> tuple[float, str]:
    scores = profile.get("employmentTypeScores")
    if not scores or max_points <= 0:
        return 0.0, ""
    text = " ".join([
        row.get("employment_type", ""),
        row.get("work_mode", ""),
        row.get("title", ""),
    ]).lower()
    is_part_time = any(tok in text for tok in ("part-time", "part time", "0.6 fte", "0.8 fte", "3 days", "4 days", "24 hours", "32 hours"))
    is_contract = any(tok in text for tok in ("contract", "contractor", "hourly", "daily rate"))
    is_temp = any(tok in text for tok in ("temp", "temporary", "casual"))
    is_fixed = "fixed-term" in text or "fixed term" in text
    is_perm = "permanent" in text or "full-time" in text or "full time" in text
    is_flex = "flexible" in text or "4.5" in text

    if is_contract and is_part_time:
        raw = float(scores.get("contract_part_time", 10.0))
        note = "PREFERRED: contract + part-time"
    elif is_part_time:
        raw = float(scores.get("part_time", 10.0))
        note = "PREFERRED: part-time"
    elif is_contract:
        raw = float(scores.get("contract", 9.0))
        note = "PREFERRED: contract"
    elif is_temp:
        raw = float(scores.get("temp", 9.0))
        note = "PREFERRED: temp"
    elif is_fixed:
        raw = float(scores.get("fixed_term", 7.0))
        note = "GOOD: fixed-term"
    elif is_perm and is_flex:
        raw = float(scores.get("permanent_flexible", 6.0))
        note = "OK: permanent (flexible)"
    elif is_perm:
        raw = float(scores.get("permanent", 5.0))
        note = "OK: permanent full-time"
    else:
        raw = float(scores.get("unknown", 5.0))
        note = "VERIFY: employment type not stated"

    scaled = round(min(max_points, (raw / 10.0) * max_points), 1)
    return scaled, note


def score_row(row: dict[str, str], profile: dict) -> dict[str, str]:
    hard = profile["hardFilters"]
    focus = profile.get("careerFocus", {})
    weights = profile.get("weights", {})
    uses_emp_weight = bool(profile.get("employmentTypeScores")) and "employmentTypeFit" in weights

    skills_w = float(weights.get("skillsFit", 30))
    calm_w = float(weights.get("calmWorkFit", 30))
    comp_w = float(weights.get("compensationFit", 20))
    loc_w = float(weights.get("locationFit", 10))
    energy_w = float(weights.get("energyFit", 10))
    emp_w = float(weights.get("employmentTypeFit", 0)) if uses_emp_weight else 0.0

    track_key, track_cfg = detect_role_track(row, profile)

    connection = row.get("mission_connection", "").strip().lower()
    evidence = row.get("mission_evidence", "").strip()
    allowed_missions = [m.lower() for m in focus.get("allowedMissionConnections", [])]
    bonus_sectors = [m.lower() for m in focus.get("bonusSectors", [])]

    verified_legacy = connection in allowed_missions and bool(evidence)
    verified_bonus = bool(connection) and (
        connection in bonus_sectors or any(s in connection for s in bonus_sectors)
    ) and bool(evidence)

    mission_bonus = 0.0
    mission_gate = "PASS: mission filter not configured"
    if focus.get("missionEvidenceRequired"):
        if verified_legacy:
            mission_gate = "PASS: accepted healthcare/research connection documented"
        elif connection == "unrelated":
            mission_gate = "FAIL: unrelated to accepted healthcare/research sectors"
        else:
            mission_gate = "VERIFY: healthcare/research connection unknown or evidence missing"
    elif bonus_sectors:
        if verified_bonus:
            mission_bonus = float(focus.get("missionBonusPoints", 5.0))
            mission_gate = f"BONUS: {connection} sector match (+{mission_bonus:g})"
        else:
            mission_gate = "PASS: broad search (healthcare/research is a bonus, not required)"

    is_cancer = connection in ("direct cancer research", "research-enabling oncology infrastructure", "cancer research")
    if (verified_legacy or verified_bonus) and is_cancer and focus.get("salaryExceptionForVerifiedCancerResearch"):
        scale = comp_w / 20.0
        compensation = round((8.0 if not (row.get("salary_min_nzd") or row.get("salary_max_nzd")) else 12.0) * scale, 1)
        compensation_gate = "VERIFY: cancer-research salary exception; individual review; no lower floor agreed"
    else:
        compensation, compensation_gate = compensation_score(
            row,
            float(hard["preferredSalaryNzd"]),
            float(hard["minimumSalaryNzd"]),
            max_points=comp_w,
            track_cfg=track_cfg,
        )

    location, location_gate = location_score(row, profile, max_points=loc_w)
    emp_score, emp_note = employment_type_score(row, profile, max_points=emp_w)
    skills = round((bounded_score(row.get("skills_fit_0_5", "")) / 5.0) * skills_w, 1)
    calm = round((bounded_score(row.get("calm_fit_0_5", "")) / 5.0) * calm_w, 1)
    energy = round((bounded_score(row.get("energy_fit_0_5", "")) / 5.0) * energy_w, 1)

    total = round(min(100.0, skills + calm + energy + compensation + location + emp_score + mission_bonus), 1)
    excluded_employers = [e.strip().lower() for e in profile.get("excludedEmployers", []) if e.strip()]
    company_lower = (row.get("company") or "").strip().lower()
    matched_excluded = next((e for e in excluded_employers if e in company_lower), None)
    employer_gate = (
        f"FAIL: excluded employer ({matched_excluded})"
        if matched_excluded
        else "PASS: employer allowed"
    )

    hard_fail = (
        compensation_gate.startswith("FAIL")
        or location_gate.startswith("FAIL")
        or mission_gate.startswith("FAIL")
        or employer_gate.startswith("FAIL")
    )
    if hard_fail:
        recommendation = "NO GO"
    elif focus.get("missionEvidenceRequired"):
        recommendation = "RESEARCH"
    elif total >= 75.0:
        recommendation = "PRIORITY"
    elif total >= 62.0:
        recommendation = "RESEARCH"
    else:
        recommendation = "HOLD"

    result = dict(row)
    result.update(
        {
            "role_track": track_key,
            "skills_score_30": f"{skills:.1f}",
            "calm_score_30": f"{calm:.1f}",
            "compensation_score_20": f"{compensation:.1f}",
            "location_score_10": f"{location:.1f}",
            "energy_score_10": f"{energy:.1f}",
            "employment_type_score": f"{emp_score:.1f}",
            "employment_type_note": emp_note,
            "mission_bonus": f"{mission_bonus:.1f}",
            "total_score_100": f"{total:.1f}",
            "compensation_gate": compensation_gate,
            "mission_gate": mission_gate,
            "location_gate": location_gate,
            "employer_gate": employer_gate,
            "recommendation": recommendation,
        }
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    with args.input.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"Missing required columns: {', '.join(sorted(missing))}")
        rows = [score_row(row, profile) for row in reader]

    rows.sort(key=lambda row: float(row["total_score_100"]), reverse=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else list(reader.fieldnames or []))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
