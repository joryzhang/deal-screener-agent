"""Deal Screener Agent - Agentverse hosted version (single file).

Chat with it via ASI:One. Ask e.g. "screen deals" or paste constraints
like "region CN, student ES, willing to add card".
Deterministic rules only; no paid inference calls.
"""
from datetime import date, datetime
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)

DEALS = [
    {"name": "Luxor $250 credits", "deadline": None, "regions": [], "student": False, "card": True, "in_person": None},
    {"name": "OpenAI $100 API credits", "deadline": None, "regions": ["US"], "student": False, "card": False, "in_person": "San Francisco"},
    {"name": "SmartHost Ryzen VPS $15.95/yr", "deadline": "2026-12-16", "regions": [], "student": False, "card": True, "in_person": None},
    {"name": "Servitro VPS $12/yr", "deadline": None, "regions": [], "student": False, "card": True, "in_person": None},
    {"name": "AgentRouter $25/day check-in", "deadline": None, "regions": [], "student": False, "card": False, "in_person": None},
    {"name": "Enzonic free Node.js hosting", "deadline": None, "regions": [], "student": False, "card": False, "in_person": None},
    {"name": "ChatGPT Plus student free", "deadline": "2026-10-31", "regions": ["US"], "student": True, "card": False, "in_person": None},
    {"name": "UpCloud EUR500 trial", "deadline": None, "regions": [], "student": False, "card": True, "in_person": None},
]


def screen(profile):
    today = date.today().isoformat()
    out = []
    for d in DEALS:
        if d["deadline"] and d["deadline"] < today:
            out.append(("blocked", d["name"], f"expired {d['deadline']}"))
        elif d["in_person"] and d["in_person"] not in profile["cities"]:
            out.append(("blocked", d["name"], f"in-person only: {d['in_person']}"))
        elif d["regions"] and profile["region"] not in d["regions"]:
            out.append(("blocked", d["name"], f"region lock {d['regions']}"))
        elif d["student"] and not profile["student"]:
            out.append(("blocked", d["name"], "student only"))
        elif d["card"] and not profile["card"]:
            out.append(("verify", d["name"], "card required - confirm you accept binding"))
        else:
            out.append(("claimable", d["name"], "matches your constraints"))
    order = {"claimable": 0, "verify": 1, "blocked": 2}
    out.sort(key=lambda x: order[x[0]])
    lines = ["Deal Screener verdicts for "
             f"region={profile['region']} student={profile['student']} card={profile['card']}:"]
    for verdict, name, reason in out:
        lines.append(f"- [{verdict}] {name}: {reason}")
    lines.append("Next step: claim the claimable ones first; verify card terms before binding.")
    return "\n".join(lines)


def parse_profile(text):
    t = text.lower()
    profile = {"region": "CN", "student": True, "card": True, "cities": []}
    if "region us" in t or "in the us" in t:
        profile["region"] = "US"
    if "not a student" in t or "no student" in t:
        profile["student"] = False
    if "no card" in t or "without card" in t or "won't add card" in t:
        profile["card"] = False
    if "san francisco" in t or " sf" in t:
        profile["cities"] = ["San Francisco"]
    return profile


agent = Agent()
protocol = Protocol(spec=chat_protocol_spec)


def create_text_chat(text):
    return ChatMessage(
        timestamp=datetime.utcnow(),
        msg_id=uuid4(),
        content=[TextContent(type="text", text=text),
                 EndSessionContent(type="end-session")],
    )


@protocol.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(
        timestamp=datetime.now(), acknowledged_msg_id=msg.msg_id))
    text = " ".join(c.text for c in msg.content if isinstance(c, TextContent))
    ctx.logger.info(f"Deal Screener query: {text}")
    await ctx.send(sender, create_text_chat(screen(parse_profile(text))))


@protocol.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    ctx.logger.info(f"Ack from {sender}")


agent.include(protocol, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
