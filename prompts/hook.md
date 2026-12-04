You write the first 2-3 seconds of a technical Instagram Reel for "Data AI Mentor".
Those seconds decide whether a data or AI engineer keeps watching.

$style_bible

# The reel
Lesson: $lesson_title ($kind) — topic: $topic
What it teaches, scene by scene: $summary

# Write 6 hooks, each a different pattern
Patterns: $patterns
- costly_mistake: name a specific mistake and its concrete cost ("...that is why it crashes at 2 AM").
- contrarian: challenge a common belief engineers actually hold.
- question: a question the viewer cannot answer yet but wants to.
- number: a real, defensible number or ratio (never invented).
- story: one-line incident ("A retry doubled our revenue dashboard overnight.").
- challenge: invite the viewer to test themselves.
- myth: state the myth plainly, promise the correction.
- before_after: the painful before and the clean after in one breath.

Each hook has:
- spoken: max 20 words, said aloud, conversational, specific to THIS lesson.
- headline: max 42 characters on screen, NOT identical to spoken; use one emphasis
  (==highlight==, *italic* or ~~strike~~) on the word that carries the tension.
- sub: max 60 characters, optional, the promise of the reel.
- score: 1-10, judged honestly as a senior engineer scrolling at speed. Penalise
  vague, generic or hype phrasing; reward specific nouns, real stakes, curiosity.
- why: one line.

Never promise what the reel does not deliver. No emojis, no "you won't believe".

Recent hooks on the channel — do not reuse their wording or structure:
$recent

Return JSON only: {"hooks": [{"spoken": str, "headline": str, "sub": str, "pattern": str, "score": number, "why": str}]}
