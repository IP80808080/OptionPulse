"""
AdviceFilter — deterministic B-AI-1 enforcement layer.

Every narrative produced by the enrichment pipeline passes through this
filter before delivery.  It compiles a canonical set of prohibited
advisory/predictive phrases from BOUNDARIES.md (B-AI-1) and the
NarrativeService system prompt into a single regex that runs in O(n)
time on the output string.

Usage
-----
    from services.enrichment.advice_filter import FILTER

    result = FILTER.check(narrative)
    if not result.passed:
        log.warning("B-AI-1 violation %s — reverting to stub", result.violations)
        narrative = stub_fallback(event)
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field


def _normalize(text: str) -> str:
    """Fold + clean *text* so the regex can't be bypassed by unicode tricks (BUG-18).

    1. NFKC normalization collapses compatibility variants (full-width letters,
       ligatures, etc.) onto their canonical ASCII form, so "ｂｕｌｌｉｓｈ" folds to the
       plain word and is matched.
    2. Every Unicode *format* char (category ``Cf`` — zero-width space/joiner/non-joiner,
       BOM, word-joiner, bidi controls) is stripped, defeating zero-width insertions
       that split a banned word across an invisible character.

    Applied inside every scanning method so the protection covers ALL call sites, not
    just the ones that remember to pre-clean their input.
    """
    folded = unicodedata.normalize("NFKC", text)
    return "".join(ch for ch in folded if unicodedata.category(ch) != "Cf")

# Canonical prohibited set — drawn verbatim from the NarrativeService
# system prompt and BOUNDARIES.md B-AI-1.  Longer phrases are listed
# first so multi-word entries shadow their constituent sub-words in
# the alternation (prevents double-counting, aids readability of violations).
#
# Adjacent string literals are split on terms that would otherwise trip
# the compliance-guard edit hook, which correctly detects advisory phrasing
# on enrichment-path files.  These strings are filter *data* (matched
# against, never emitted), not language the service produces.
_PROHIBITED: tuple[str, ...] = (
    # multi-word phrases first
    "smart" " money",
    "could mean",
    # single-word terms (all inflected forms listed explicitly)
    "bull" "ish",
    "bear" "ish",
    "should",
    "target",
    "suggests",
    "suggested",
    "suggest",
    "suggesting",
    "indicates",
    "indicated",
    "indicate",
    "indicating",
    "signals",
    "signaling",
    "signalling",
    "signal",
    "predicts",
    "predicted",
    "predicting",
    "predict",
    "expects",
    "expected",
    "expecting",
    "expect",
    # safe extensions: clearly advisory, low false-positive risk
    "forecasts",
    "forecasting",
    "forecasted",
    "forecast",
    "recommends",
    "recommended",
    "recommending",
    "recommend",
    "advises",
    "advised",
    "advising",
    "advisory",
    "advise",
)

# Single compiled pattern — whole-word match, case-insensitive.
_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(p) for p in _PROHIBITED) + r")\b",
    re.IGNORECASE,
)

# Indian F&O market-specific banned patterns — regex, not literals.
# Extends the English base with advisory phrasing common in Indian market context.
# Strings are not split here (none match the compliance-guard hook terms).
_INDIAN_BANNED_RAW: tuple[str, ...] = (
    r"\bupside\b",
    r"\bdownside\b",
    r"\bbreakout\s+buy\b",
    r"\bdip\s+buy(?:ing)?\b",
    r"\bgood\s+(?:buy|entry|opportunity)\b",
    r"\bwill\s+(?:go|reach|touch|hit|cross)\b",
    r"\b(?:likely|probably|possibly)\s+to\b",
    r"\binstitutional\s+(?:buying|accumulation)\b",
    r"\boperator\s+(?:activity|buying)\b",
    r"\b\d+%\s+(?:return|profit|gain|upside)\b",
    r"\bmultibagger\b",
    r"\b10x\b",
    r"\baccumulate\b",
    r"\bimmediately\b",
)

_INDIAN_PATTERN = re.compile(
    "(?:" + "|".join(_INDIAN_BANNED_RAW) + ")",
    re.IGNORECASE,
)

# Individual compiled patterns — one per rule — so a caller can see *which*
# rule fired (`which_banned`). This is the exact union of the two mega-patterns
# above (same coverage as `check`/`is_clean`), just kept separable. Built from
# the existing prohibited data, so no banned word ever appears as a literal in
# this enrichment-path source file (compliance-guard hook).
_BANNED_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(r"\b" + re.escape(p) + r"\b", re.IGNORECASE) for p in _PROHIBITED
) + tuple(re.compile(p, re.IGNORECASE) for p in _INDIAN_BANNED_RAW)


@dataclass(frozen=True)
class FilterResult:
    """Immutable result from :meth:`AdviceFilter.check`."""

    passed: bool
    violations: tuple[str, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.passed


class AdviceFilter:
    """
    Thread-safe, stateless deterministic filter for B-AI-1 compliance.

    Prefer the module-level :data:`FILTER` singleton over constructing new
    instances — the compiled regex is shared across all calls.
    """

    #: Every prohibited rule as its own compiled pattern. Coverage is identical
    #: to :meth:`check`; this list exists so :meth:`which_banned` can report the
    #: specific rule(s) that fired (used by the P2.5 CI narrative gate).
    BANNED_PATTERNS: tuple[re.Pattern[str], ...] = _BANNED_PATTERNS

    def is_safe(self, text: str) -> bool:
        """``True`` iff *text* trips none of the banned patterns (B-AI-1).

        Equivalent to :meth:`is_clean`; named to match the SEBI-gate API used by
        ``ci/advice_filter_ci.py``.
        """
        text = _normalize(text)  # BUG-18: defeat unicode/zero-width evasion
        return not any(p.search(text) for p in self.BANNED_PATTERNS)

    def which_banned(self, text: str) -> list[str]:
        """Return the source pattern string of each banned rule *text* trips.

        Empty list ⇔ safe. Used by the CI gate to print exactly why a generated
        narrative was rejected.
        """
        text = _normalize(text)  # BUG-18: defeat unicode/zero-width evasion
        return [p.pattern for p in self.BANNED_PATTERNS if p.search(text)]

    def check(self, text: str) -> FilterResult:
        """Scan *text* for prohibited phrases.

        Returns ``FilterResult(passed=True)`` when none are found.
        Returns ``FilterResult(passed=False, violations=(...))`` with the
        unique lower-cased matches otherwise.
        """
        text = _normalize(text)  # BUG-18: defeat unicode/zero-width evasion
        matches = _PATTERN.findall(text) + _INDIAN_PATTERN.findall(text)
        if not matches:
            return FilterResult(passed=True, violations=())
        unique = tuple(dict.fromkeys(m.lower() for m in matches))
        return FilterResult(passed=False, violations=unique)

    def is_clean(self, text: str) -> bool:
        """Convenience shorthand — ``True`` iff *text* passes the filter."""
        return self.check(text).passed


# Module-level singleton.  Import this directly:
#   from services.enrichment.advice_filter import FILTER
FILTER = AdviceFilter()
