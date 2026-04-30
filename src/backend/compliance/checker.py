"""Compliance checker — owned by Beta agent.

Receives parsed Excel data, runs Korean law + FDA Food Code rule engines,
and returns a combined RuleSet.

S1: All results are Draft. S2: Warn when law text not cross-verified via API.
"""

from __future__ import annotations

import logging
from typing import Any

from compliance.fda_food_code import (
    check_haccp_principles,
    check_sanitation_frequency,
    get_fda_food_code_summary,
)
from compliance.rules import (
    CheckResult,
    RuleSet,
    Verdict,
    check_display_fields,
    check_haccp_required,
)

logger = logging.getLogger("food-safety-inspector")


class ComplianceChecker:
    """Excel data → Korean law + FDA Food Code cross-check → RuleSet."""

    def __init__(
        self,
        law_api_available: bool = False,
        include_fda_cross_check: bool = True,
    ) -> None:
        self.law_api_available = law_api_available
        self.include_fda_cross_check = include_fda_cross_check

    def check(
        self,
        data: dict[str, list[dict[str, str]]],
        business_type: str = "",
    ) -> dict[str, Any]:
        ruleset = RuleSet()

        for sheet_name, rows in data.items():
            for i, row in enumerate(rows):
                logger.debug("Checking: sheet=%s row=%d", sheet_name, i + 1)

                # Korean law checks
                ruleset.add(check_display_fields(row))
                if business_type:
                    ruleset.add(check_haccp_required(row, business_type))

                # FDA Food Code 2022 cross-check (reference only)
                if self.include_fda_cross_check:
                    for result in check_haccp_principles(row):
                        ruleset.add(result)
                    ruleset.add(check_sanitation_frequency(row))

        if not self.law_api_available:
            ruleset.add(
                CheckResult(
                    rule_id="S2_WARNING",
                    law_name="System",
                    article="S2 Invariant",
                    verdict=Verdict.WARNING,
                    reason=(
                        "[Unverified] LAW_OC env var not set — cannot cross-verify law text. "
                        "Get free API key at https://open.law.go.kr and add to .env."
                    ),
                )
            )

        result: dict[str, Any] = {
            "summary": ruleset.summary(),
            "results": [r.as_dict() for r in ruleset.results],
            "draft_notice": "[초안 — 이 결과는 법적 효력이 없습니다. 전문가 최종 검토 필요]",
        }

        if self.include_fda_cross_check:
            result["fda_food_code_reference"] = get_fda_food_code_summary()

        return result
