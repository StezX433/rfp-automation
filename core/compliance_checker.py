"""
core/compliance_checker.py
─────────────────────────────────────────────────────────────────────────────
Deterministic, rule-based compliance pre-check.

Runs BEFORE the LawyerAgent's LLM invocation.
Verifies presence of mandatory banking procurement clauses using
keyword matching against the MANDATORY_COMPLIANCE_CHECKS registry.

This layer is NOT probabilistic. Pass/Fail is deterministic.
The LLM provides commentary; this module provides certification.
─────────────────────────────────────────────────────────────────────────────
"""

from dataclasses import dataclass, field
from typing import List
from core.config import MANDATORY_COMPLIANCE_CHECKS


@dataclass
class CheckResult:
    check_id: str
    label: str
    rbi_ref: str
    passed: bool
    matched_keyword: str = ""
    recommendation: str = ""


@dataclass
class ComplianceReport:
    overall_pass: bool
    score: int                      # Percentage of checks passed
    total_checks: int
    passed_checks: int
    failed_checks: int
    results: List[CheckResult] = field(default_factory=list)

    def to_structured_text(self) -> str:
        lines = [
            "═══════════════════════════════════════════════════",
            "  DETERMINISTIC COMPLIANCE PRE-CHECK REPORT",
            f"  Score: {self.passed_checks}/{self.total_checks} checks passed ({self.score}%)",
            f"  Overall Status: {'✅ PASS' if self.overall_pass else '❌ FAIL — MANDATORY CLAUSES MISSING'}",
            "═══════════════════════════════════════════════════",
        ]
        for r in self.results:
            status = "✅ PRESENT" if r.passed else "❌ MISSING"
            lines.append(f"\n[{r.check_id}] {r.label}")
            lines.append(f"  Status    : {status}")
            lines.append(f"  RBI Ref   : {r.rbi_ref}")
            if r.passed:
                lines.append(f"  Matched   : '{r.matched_keyword}'")
            else:
                lines.append(f"  Action    : INSERT mandatory clause per {r.rbi_ref}")

        lines.append("\n═══════════════════════════════════════════════════")
        if not self.overall_pass:
            lines.append("  ⚠️  DRAFT MUST NOT BE PUBLISHED UNTIL ALL CHECKS PASS.")
        return "\n".join(lines)


class ComplianceChecker:
    """
    Keyword-based deterministic compliance checker.
    All checks run against lowercased draft text.
    """

    def run(self, draft_text: str) -> ComplianceReport:
        text_lower = draft_text.lower()
        results: List[CheckResult] = []

        for check in MANDATORY_COMPLIANCE_CHECKS:
            matched_kw = ""
            passed = False

            for kw in check["keywords"]:
                if kw.lower() in text_lower:
                    matched_kw = kw
                    passed = True
                    break

            results.append(CheckResult(
                check_id=check["id"],
                label=check["label"],
                rbi_ref=check["rbi_ref"],
                passed=passed,
                matched_keyword=matched_kw,
                recommendation="" if passed else (
                    f"Add clause referencing {check['rbi_ref']}"
                ),
            ))

        total     = len(results)
        passed_n  = sum(1 for r in results if r.passed)
        score     = int((passed_n / total) * 100) if total else 0

        return ComplianceReport(
            overall_pass=(passed_n == total),
            score=score,
            total_checks=total,
            passed_checks=passed_n,
            failed_checks=total - passed_n,
            results=results,
        )
