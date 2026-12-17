"""Deal Screener Agent core.

Screens free-credit / promo deals against a builder's real constraints
(region, student status, card willingness, deadlines) and returns
claimable / blocked / verify verdicts with one-line reasons.

Rule engine is dependency-free and deterministic (demo-safe).
An optional LLM pass (Nebius Token Factory, OpenAI-compatible) can
extract structured deals from raw post text when NEBIUS_API_KEY is set.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import date


@dataclass
class Profile:
    region: str = "CN"                 # ISO country the builder is in
    student: bool = False              # has a verifiable student email
    student_region: str | None = None  # country of the school, if different
    willing_card: bool = False         # willing to bind a payment card
    in_person_cities: list[str] = field(default_factory=list)


@dataclass
class Deal:
    name: str
    value: str = ""
    url: str = ""
    deadline: str | None = None        # ISO date, None = no stated deadline
    regions: list[str] | None = None   # None = worldwide / unstated
    requires_student: bool = False
    student_regions: list[str] | None = None
    requires_card: bool = False
    in_person_city: str | None = None  # must physically check in here
    notes: str = ""
    source_url: str = ""          # verify-this link (review feedback)
    last_checked: str | None = None  # ISO date the rule was last verified
    uncertain: bool = False       # limited/random entry -> "maybe" verdict


@dataclass
class Verdict:
    deal: str
    status: str        # claimable | blocked | verify
    reason: str
    next_step: str
    deadline: str | None = None
    source_url: str = ""
    last_checked: str | None = None


def screen(deal: Deal, profile: Profile, today: date | None = None) -> Verdict:
    today = today or date.today()

    if deal.deadline:
        try:
            if date.fromisoformat(deal.deadline) < today:
                return Verdict(deal.name, "blocked",
                               f"expired (deadline {deal.deadline})",
                               "skip it", deal.deadline, deal.source_url, deal.last_checked)
        except ValueError:
            return Verdict(deal.name, "verify",
                           f"unparseable deadline: {deal.deadline}",
                           "check the source post", deal.deadline, deal.source_url, deal.last_checked)

    if deal.in_person_city and deal.in_person_city not in profile.in_person_cities:
        return Verdict(deal.name, "blocked",
                       f"in-person check-in only ({deal.in_person_city}); not claimable online",
                       "skip unless you can be there", deal.deadline, deal.source_url, deal.last_checked)

    if deal.regions and profile.region not in deal.regions:
        return Verdict(deal.name, "blocked",
                       f"region-locked to {deal.regions}; you are in {profile.region}",
                       "skip, or check for a compliant regional version", deal.deadline, deal.source_url, deal.last_checked)

    if deal.requires_student:
        if not profile.student:
            return Verdict(deal.name, "blocked",
                           "requires student verification; no student email on profile",
                           "skip it", deal.deadline, deal.source_url, deal.last_checked)
        if deal.student_regions:
            school = profile.student_region or profile.region
            if school not in deal.student_regions:
                return Verdict(deal.name, "blocked",
                               f"student offer only for {deal.student_regions} schools; yours is {school}",
                               "skip it", deal.deadline, deal.source_url, deal.last_checked)

    if deal.requires_card and not profile.willing_card:
        return Verdict(deal.name, "verify",
                       "card required, but profile says no card binding",
                       "check for holds/auto-renew before binding", deal.deadline, deal.source_url, deal.last_checked)

    if deal.uncertain:
        return Verdict(deal.name, "maybe",
                       "limited/random entry; approval is not guaranteed"
                       + (f" ({deal.notes})" if deal.notes else ""),
                       "apply if cheap to try; do not count on it",
                       deal.deadline, deal.source_url, deal.last_checked)
    if deal.regions is None:
        return Verdict(deal.name, "maybe",
                       "no region data stated; availability in "
                       f"{profile.region} is unverified",
                       "verify region availability at the source link first",
                       deal.deadline, deal.source_url, deal.last_checked)
    bits = []
    if deal.requires_card:
        bits.append("card required (watch auto-renew)")
    if deal.requires_student:
        bits.append("verify with student email")
    if deal.deadline:
        bits.append(f"deadline {deal.deadline}")
    return Verdict(deal.name, "claimable",
                   "matches your constraints" + ("; " + "，".join(bits) if bits else ""),
                   "claim via the source post; screenshot proof", deal.deadline, deal.source_url, deal.last_checked)


def screen_all(deals: list[Deal], profile: Profile,
               today: date | None = None) -> list[Verdict]:
    verdicts = [screen(d, profile, today) for d in deals]
    order = {"claimable": 0, "maybe": 1, "verify": 2, "blocked": 3}
    return sorted(verdicts,
                  key=lambda v: (order[v.status], v.deadline or "9999-12-31"))


EXTRACT_PROMPT = """Extract every free-credit / promo deal from the posts below.
Return ONLY a JSON array. Each item:
{"name": str, "value": str, "url": str, "deadline": "YYYY-MM-DD"|null,
 "regions": [ISO country codes]|null, "requires_student": bool,
 "student_regions": [ISO codes]|null, "requires_card": bool,
 "in_person_city": str|null, "notes": str}
Use null when a post does not state a condition. Never invent deadlines.

Posts:
"""


def extract_deals_llm(posts_text: str) -> list[Deal]:
    """Nebius Token Factory (OpenAI-compatible). Needs NEBIUS_API_KEY."""
    key = os.environ.get("NEBIUS_API_KEY")
    if not key:
        raise RuntimeError("NEBIUS_API_KEY not set (register at dev.nebius.com first)")
    base = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.us-north1.nebius.com/v1")
    model = os.environ.get("NEBIUS_MODEL", "zai-org/GLM-5.4")
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": EXTRACT_PROMPT + posts_text}],
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions", data=body,
        headers={"Authorization": f"Bearer {key}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    text = data["choices"][0]["message"]["content"]
    start, end = text.find("["), text.rfind("]") + 1
    return [Deal(**{k: v for k, v in item.items() if k in Deal.__dataclass_fields__})
            for item in json.loads(text[start:end])]


def verdicts_to_markdown(verdicts: list[Verdict]) -> str:
    icon = {"claimable": "CLAIMABLE", "maybe": "MAYBE",
            "verify": "VERIFY", "blocked": "BLOCKED"}
    lines = []
    for v in verdicts:
        line = f"- [{icon[v.status]}] {v.deal} - {v.reason}. Next: {v.next_step}"
        if v.source_url:
            line += f" Verify: {v.source_url}"
        if v.last_checked:
            line += f" (last checked {v.last_checked})"
        lines.append(line)
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    with open(sys.argv[1] if len(sys.argv) > 1 else "samples.json") as f:
        payload = json.load(f)
    profile = Profile(**payload["profile"])
    deals = [Deal(**d) for d in payload["deals"]]
    print(verdicts_to_markdown(screen_all(deals, profile)))
