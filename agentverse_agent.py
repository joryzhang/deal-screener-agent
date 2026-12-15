"""Fetch.ai / ASI:One wrapper (Agentverse chat protocol).

Run on Agentverse or locally with:  pip install uagents && python agentverse_agent.py
The screening logic lives in screener.py and has no dependencies;
this file only adapts it to the ASI:One chat interface.
"""
from screener import Deal, Profile, screen_all, verdicts_to_markdown, extract_deals_llm

try:
    from uagents import Agent, Context, Model

    class ScreenRequest(Model):
        posts: str                 # raw deal posts, or JSON array of deals
        region: str = "CN"
        student: bool = False
        student_region: str | None = None
        willing_card: bool = False

    class ScreenResponse(Model):
        report: str

    agent = Agent(name="deal-screener", mailbox=True)

    @agent.on_message(model=ScreenRequest, replies=ScreenResponse)
    async def handle(ctx: Context, sender: str, msg: ScreenRequest):
        profile = Profile(region=msg.region, student=msg.student,
                          student_region=msg.student_region,
                          willing_card=msg.willing_card)
        try:
            deals = extract_deals_llm(msg.posts)
        except Exception as e:  # no Nebius key yet -> say so, don't fake it
            await ctx.send(sender, ScreenResponse(
                report=f"LLM extraction unavailable: {e}"))
            return
        report = verdicts_to_markdown(screen_all(deals, profile))
        await ctx.send(sender, ScreenResponse(report=report))

    if __name__ == "__main__":
        agent.run()
except ImportError:
    print("uagents not installed: pip install uagents (only needed for Agentverse)")
