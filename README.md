# Deal Screener Agent

Merry Shipmas 2026 entry. Main challenge: Fetch.ai / ASI:One. Power-up: Luxor Agent Cloud.

Solo builders drown in "free credits" posts; most are unclaimable for them
(region locks, student-only, card required, in-person check-in, expired).
Deal Screener takes deal posts + your real constraints and returns
claimable / verify / blocked verdicts with one-line reasons and next steps,
sorted by deadline. It never auto-registers, binds cards, or bypasses checks.

## Run the demo (no dependencies)

    python3 screener.py samples.json   # CLI screening on 10 real deals
    python3 app.py                     # web UI at http://127.0.0.1:8765
    python3 -m pytest tests/ -q        # rule-engine tests

## Architecture

- `screener.py` — deterministic rule engine + optional Nebius Token Factory
  extraction (OpenAI-compatible, set `NEBIUS_API_KEY`) that turns raw post
  text into structured deals.
- `agentverse_agent.py` — Fetch.ai uAgents wrapper exposing the screener
  to ASI:One chat (`pip install uagents`).
- `app.py` — stdlib single-page demo UI.
- `samples.json` — 10 real deals from Dec 2026 with a real builder profile.

## Status

Working: deterministic rule engine, 10 real samples, web UI, 5 rule tests,
public GitHub repo, and a live Hosted Agent on Agentverse (ASI:One link
below, Active). Inference is intentionally local/rules-based — no paid
model calls. Pending: Luxor sandbox demo link, demo video, final
submission (deadline 2026-12-19 23:59 PT).

## Live agent

- Demo (Luxor sandbox): https://deal-screener--j8ax5h.us.sb.luxor.sh
- ASI:One: https://asi1.ai/ai/agent1qv0g7ja7es78t6kj6dmctwjn3kg942ths4ctzu3jd94klqmc3myzjmxv2t9
- Agentverse: https://agentverse.ai/agents/details/agent1qv0g7ja7es78t6kj6dmctwjn3kg942ths4ctzu3jd94klqmc3myzjmxv2t9/profile
- Agent address: `agent1qv0g7ja7es78t6kj6dmctwjn3kg942ths4ctzu3jd94klqmc3myzjmxv2t9`
