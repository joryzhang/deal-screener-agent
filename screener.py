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


@dataclass
class Verdict:
    deal: str
    status: str        # claimable | blocked | verify
    reason: str
    next_step: str
    deadline: str | None = None


def screen(deal: Deal, profile: Profile, today: date | None = None) -> Verdict:
    today = today or date.today()

    if deal.deadline:
        try:
            if date.fromisoformat(deal.deadline) < today:
                return Verdict(deal.name, "blocked",
                               f"已过期（截止 {deal.deadline}）",
                               "跳过，别浪费时间", deal.deadline)
        except ValueError:
            return Verdict(deal.name, "verify",
                           f"截止日写法无法解析：{deal.deadline}",
                           "去原帖确认截止时间", deal.deadline)

    if deal.in_person_city and deal.in_person_city not in profile.in_person_cities:
        return Verdict(deal.name, "blocked",
                       f"仅限 {deal.in_person_city} 现场签到，线上领不了",
                       "跳过；除非能到现场", deal.deadline)

    if deal.regions and profile.region not in deal.regions:
        return Verdict(deal.name, "blocked",
                       f"地区限制 {deal.regions}，你不在范围内",
                       "跳过，或确认是否有合规的地区版本", deal.deadline)

    if deal.requires_student:
        if not profile.student:
            return Verdict(deal.name, "blocked",
                           "需要学生身份验证，你没有学生邮箱",
                           "跳过", deal.deadline)
        if deal.student_regions:
            school = profile.student_region or profile.region
            if school not in deal.student_regions:
                return Verdict(deal.name, "blocked",
                               f"学生优惠只认 {deal.student_regions} 学校，你的是 {school}",
                               "跳过", deal.deadline)

    if deal.requires_card and not profile.willing_card:
        return Verdict(deal.name, "verify",
                       "要绑卡才能领，你设了不绑卡",
                       "确认绑卡是否有预授权/自动续费，再决定", deal.deadline)

    bits = []
    if deal.requires_card:
        bits.append("需绑卡（留意自动续费开关）")
    if deal.requires_student:
        bits.append("用学生邮箱验证")
    if deal.deadline:
        bits.append(f"截止 {deal.deadline}")
    return Verdict(deal.name, "claimable",
                   "条件都对得上" + ("；" + "，".join(bits) if bits else ""),
                   "按原帖步骤领取，领完截图留证", deal.deadline)


def screen_all(deals: list[Deal], profile: Profile,
               today: date | None = None) -> list[Verdict]:
    verdicts = [screen(d, profile, today) for d in deals]
    order = {"claimable": 0, "verify": 1, "blocked": 2}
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
    icon = {"claimable": "✅ 能领", "verify": "⚠️ 待核实", "blocked": "⛔ 不能领"}
    lines = []
    for v in verdicts:
        lines.append(f"- {icon[v.status]} **{v.deal}** — {v.reason}。下一步：{v.next_step}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    with open(sys.argv[1] if len(sys.argv) > 1 else "samples.json") as f:
        payload = json.load(f)
    profile = Profile(**payload["profile"])
    deals = [Deal(**d) for d in payload["deals"]]
    print(verdicts_to_markdown(screen_all(deals, profile)))
