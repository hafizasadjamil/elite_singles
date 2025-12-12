"""
src/swiping/preference_matcher.py

Production matcher:
- Score-based + configurable thresholds
- Handles missing fields gracefully
"""

from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional, Set

logger = logging.getLogger(__name__)


class PreferenceMatcher:
    def __init__(self, preferences: Dict[str, Any]):
        self.preferences = preferences or {}
        self.min_score = int(self.preferences.get("min_score", 3))

    def score_profile(self, profile_info: Dict[str, Any]) -> Dict[str, Any]:
        score = 0
        reasons: List[str] = []

        # Age
        age_range = self.preferences.get("age_range")  # (min,max)
        age = profile_info.get("age")
        if age_range and isinstance(age_range, (list, tuple)) and len(age_range) == 2 and isinstance(age, int):
            mn, mx = int(age_range[0]), int(age_range[1])
            if mn <= age <= mx:
                score += 2
                reasons.append(f"Age OK ({age})")
            else:
                reasons.append(f"Age out of range ({age})")

        # Distance
        max_distance = self.preferences.get("max_distance")
        dist = profile_info.get("distance")
        if max_distance is not None and isinstance(dist, int):
            try:
                md = int(max_distance)
                if dist <= md:
                    score += 2
                    reasons.append(f"Distance OK ({dist})")
                else:
                    reasons.append(f"Too far ({dist})")
            except Exception:
                pass

        # Gender
        preferred = self.preferences.get("gender_preference")
        g = (profile_info.get("gender") or "").strip().lower()
        if preferred and g:
            pref_set: Set[str] = set([str(x).strip().lower() for x in preferred])
            if g in pref_set:
                score += 1
                reasons.append(f"Gender match ({g})")
            else:
                reasons.append(f"Gender mismatch ({g})")

        # Interests overlap (soft)
        pref_interests = set([str(x).strip().lower() for x in self.preferences.get("interests", [])])
        prof_interests = set([str(x).strip().lower() for x in profile_info.get("interests", [])])
        common = pref_interests & prof_interests
        if common:
            score += 1
            reasons.append("Common interests: " + ", ".join(sorted(common)[:5]))

        return {"score": score, "reasons": reasons}

    def should_swipe_yes(self, profile_info: Dict[str, Any]) -> bool:
        result = self.score_profile(profile_info)
        logger.debug("Preference score=%s reasons=%s", result["score"], result["reasons"])
        return result["score"] >= self.min_score
