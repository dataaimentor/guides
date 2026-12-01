# Global audience growth plan

## Objective

Grow an organic audience of data engineers, analytics engineers and AI engineers, prioritising the US and UK while keeping the material useful internationally. Posting time is only one signal; the creative, topic relevance, retention and shares matter more than trying to force a country label onto a post.

## Publishing experiment

The workflow now has three fixed UTC slots:

| UTC | IST | UK winter | US Eastern winter | Test purpose |
|---|---:|---:|---:|---|
| 09:00 | 14:30 | 09:00 GMT | 04:00 EST | UK morning |
| 14:00 | 19:30 | 14:00 GMT | 09:00 EST | US morning / UK afternoon |
| 17:30 | 23:00 | 17:30 GMT | 12:30 EST | US midday / UK evening |

Run this schedule for at least 2-3 weeks before judging it. Do not assume that the slots are permanently optimal. GitHub Actions uses UTC; UK and US daylight-saving changes happen on different dates, so local clock times shift seasonally. Recalculate the table when clocks change.

Keep the existing publishing gate, manual preview path, Release creation, Zapier trigger and Instagram action unchanged. The workflow still publishes only when `AUTO_PUBLISH=true` for scheduled runs.

## Editorial mix

Use this as a rolling target across the content calendar, not a rigid requirement for every day:

| Pillar | Target | What to publish |
|---|---:|---|
| Practical tutorials | 45% | Python, SQL, PySpark, Spark tuning, Airflow, dbt, data modelling, debugging and step-by-step builds |
| Production engineering | 25% | Architecture, reliability, data quality, observability, performance, cloud cost and real failure modes |
| AI engineering | 20% | RAG, MCP, agents, vector search, LLM evaluation, deployment and guardrails |
| Career and interviews | 10% | SQL interview problems, data-engineering system design, project walkthroughs and practical career preparation |

Prioritise concrete engineering problems over generic motivational posts. Explain the reason behind each technique, show a real pattern or code example, and name the failure it prevents.

## Reel creative rules

- Put the problem or payoff in the first 1-2 seconds. Prefer a specific engineering pain point over a generic introduction.
- Make every scene teach one new idea. Narration should explain the code or architecture rather than read visible text.
- Use internationally understood English, with consistent US technical spelling. Avoid local slang, local salary claims and country-specific assumptions.
- Keep code readable on a phone. Show a small working example, one key pitfall and a practical takeaway.
- Add accurate, readable subtitles. Do not add fake statistics or unverified performance claims.
- Keep the current Data AI Mentor visual identity and guide-grounded scriptwriter. Do not change the Kokoro-primary / Edge-emergency audio strategy as part of audience targeting.

## Caption and discovery rules

- Start with the natural topic phrase people might search for, such as "Python for data engineers", "Apache Spark performance" or "RAG evaluation".
- Use the topic name naturally in the first lines and describe what the viewer will learn. Do not keyword-stuff.
- Keep the existing comment keyword CTA for the matching PDF guide; add a save/share prompt only where it fits naturally.
- Use a small set of specific topic hashtags. The generator currently caps hashtags at five; do not add generic hashtag piles.
- Use English captions and subtitles. Do not add a fake location tag or imply the content is locally produced in the US or UK.

## Distribution and community

- Reply to substantive comments with useful answers and follow-up examples.
- Leave thoughtful comments on relevant US and UK data-engineering and AI creator posts; avoid spammy engagement pods.
- Test collaborations with small creators who teach SQL, Python, Spark, cloud data and AI engineering.
- Use question-led hooks and invite viewers to share a real production problem. Make the post worth saving or sending to a teammate.
- Do not buy followers, use engagement bots or spoof location.

## Measurement

Record the post-level metrics in `analytics/instagram_weekly_metrics_template.csv` using Instagram Insights. Capture results after a consistent age window (recommended: 7 days after publishing), not at arbitrary times.

Track:
- Audience geography: US audience %, UK audience %, and other countries. Use the country breakdown available in Insights; country-level audience data may be account-level rather than attributable to each individual Reel.
- Reach and plays/views.
- Average watch time and total watch time, when available.
- Shares, saves, likes, comments, profile visits and follows attributed to the Reel, when available.
- Shares per reach, saves per reach and follows per reach.

Use these formulas where the denominator is available:
- Shares per reach = shares / reach.
- Saves per reach = saves / reach.
- Follows per reach = follows attributed to the post / reach.
- US/UK audience share = audience in that country / total audience represented in the Insights breakdown.

Compare posts by slot, topic pillar and format. After 2-3 weeks, keep the slots that produce better US/UK reach and stronger retention/sharing; move one slot at a time so the experiment remains interpretable. Review the results weekly and adjust the editorial mix based on actual audience response.

## Automation boundary

This repository can schedule publishing and generate globally relevant creative, but it does not currently retrieve Instagram Insights. Country-level audience and post-performance metrics must be entered from Instagram Insights unless a separately authorised Meta Graph API / Insights integration is added. Do not treat missing metrics as zero.
