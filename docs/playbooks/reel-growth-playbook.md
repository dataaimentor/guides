# Reel growth playbook (added 25 Dec 2026)

Source: the owner's analysis of a reference creator and his free-guide library (Claude Doc "Reference creator breakdown and dataaitelugu playbook", 25 Dec 2026), rewritten in English for @dataaimentor and mapped to the guides agents. These are notes for the agents and for whoever edits their prompts; nothing here changes code. Borrow structures, never words, visuals or notes; never name or tag the reference creator.

## Standing rules from the owner

- Never tag, mention, @ or involve any other account in a post, caption, reply, PDF or reel unless the owner names that account himself.
- No comments or likes on other accounts' posts, no cold DMs, no follow/unfollow, no pods or bought engagement.
- Nothing is posted by hand; only the workflow posts.
- Every number on screen is computed or cited with the date it was checked; no made-up results.

## What made the reference creator's breakouts work

Two reels broke out (171K and 87K plays): a big, specific result in the first 2 seconds, a method that was free and needed no skill, a tangible PDF scrolling on screen, a one-word keyword, and under a minute. The next ones faded when the method started costing money, the same script ran three times, length rose to 74-78 s, and one reel dropped the caption keyword.

## Topic Scout and Research

- Look for reels from the last 7 to 30 days that beat their creator's usual views by 3x or more in Data & AI education; note hook pattern, format, length and why it worked; group them into 3 to 5 patterns; propose 5 new angles. Patterns only, never scripts or visuals.
- Weekly growth audit: group the last 30 posts by hook pattern and format against reach, saves, shares and new followers; rewrite the 10 weakest hooks; run a 3-second profile test (bio, name field, highlights) and write up keyword changes for the owner to make.

## Hook Specialist

- Use the 21 patterns in `hooks.md` plus the existing hook rules. Write 15 hooks across 3 patterns, keep the best 3.
- "Personal result", "friend's result" and "exact result" hooks only when the result is real and measured. No money hype, no "guaranteed".

## Scriptwriter

- Shape: 0-3 s hook, 3-10 s setup, 10-20 s example or proof, last 5 s keyword CTA. One idea per line, written the way it is spoken.
- Never the same script twice in a row; reuse a winning reel's structure (not its words) with a fresh example a few days later; keep the method free to try; keep reels under a minute.
- The reel teaches something on its own; the DM PDF is a bonus.
- Formats worth trying: one idea at 4 levels (a 10-year-old, a student, an engineer, an expert); a career roadmap as game levels with a task to clear each; cost-saving maths with the sum on screen; "reply with which topic you want first".

## Art Director and Video Producer

- Change the visual every 3 to 6 seconds; slow zoom on stills; cut dead pauses.
- Frame 0 is already complete, so the cover never shows a blank frame.
- Each element animates in under a second with ease-out timing.
- Motion vocabulary: word-by-word title for the hook, word-pop captions with key words in one accent colour, bars that count up for numbers, a ring counter for progress, a cursor zoom for tool demos.
- One accent colour per frame; headline under 8 words, body under 25 words; keep the top and bottom safe zones clear.
- Voice: the owner's cloned voice by IndicF5 first, then Kokoro, then Piper (owner, 25 Dec: Chatterbox doesn't sound like him) (see `engine/voice_clone.py`); short chunks, punctuation for pauses, respell terms that come out wrong.

## Video QA

- Check the first, middle and last frame of every scene for cut-off or misspelt text.
- Every claim true, every link working; logos and screenshots only where allowed; music synthesised or licensed; realistic AI visuals carry Instagram's AI label.
- The reel teaches something even if nobody comments.

## Captions, keyword DMs and PDFs (Publisher, Lead Magnet, Engagement)

- Caption: hook on line 1, keyword CTA within the first 3 lines, a line with the number or payoff, numbered items 1/ 2/, dates on numbers, one question at the end, then a humanizer pass (no "not X but Y", no dramatic one-line closers, no stock AI words).
- One keyword per reel; the PDF carries the reel's number so the DM always matches the reel. On carousels, the keyword small on every slide.
- DM PDF: opens with "you commented KEYWORD, here's everything", a contents list, numbered sections with copy-paste blocks, and a last page with the follow ask plus a question to reply to.
- Keep every past guide reachable (Gumroad library, bio link). Affiliate codes stay out unless the owner decides.
- Measure comments as a share of plays (the reference creator's breakouts ran at about 3 to 4.5%, normal reels 2 to 3%), plus DMs sent, PDF downloads and sales per keyword.

## Do not copy or use

Film or superhero clips, face-swaps of real people, people-search, temporary-number or pirate-book sites, anyone's handwritten notes or scans, recruiter contact lists, and job links (they go stale in days).

## Skill repos the analysis names (checked 25 Dec 2026, none installed)

heygen-com/hyperframes (Apache-2.0, free local renderer), lottiefiles/motion-design-skill (MIT, markdown only), blader/humanizer (MIT, ships scripts), Jakeschincariol/instagram-agent-skill (MIT, local Python tools, never posts), coreyhaines31/marketingskills, anthropics/skills, remotion-dev/skills. Read a repo's scripts before installing it; none may post, like, follow or DM from our account. Nothing paid.

## Sound like the owner explaining (added 25 Dec 2026)

- Narration is written the way he talks: short spoken sentences, one idea per line, contractions.
- Every scene has a mood: excited (hook, call to action), curious (questions), surprised (the reveal), serious (warnings), calm (the fix). A scene can set `emotion` itself; otherwise `engine/expressive.py` tags it.
- Pauses after each scene are uneven on purpose: longer after a question and before the reveal, short inside an explanation.
- His cloned voice follows the mood: Chatterbox acts it out more or less; IndicF5 uses his clip for that mood when he records one (secrets `VOICE_REF_EXCITED_B64`, `VOICE_REF_CURIOUS_B64`, `VOICE_REF_CALM_B64`, `VOICE_REF_SURPRISED_B64`, `VOICE_REF_SERIOUS_B64`). Kokoro, the backup, changes pace with the mood.
- Never robotic: a clone that comes out flat (pitch spread under 1 semitone) is skipped for the next voice.
- Sound: the existing ambient bed under the whole reel, a whoosh on each scene change, a pop on key lines, one reaction sound at the reveal, a chime on the fix, all well under the voice.
- Sound effects only from `engine/sfx.py` (synthesised by us: faaah, bruh, boom, sad trombone, buzzer, correct, record scratch, dun-dun, crickets, ta-da, whoosh, pop) or CC0 / royalty-free files listed in `assets/sfx/library.json`. Never ripped film, TV, song or meme audio.
- Switches: `VOICE_EXPRESSIVE=off`, `SFX=off`.

## News-style reels (added 25 Dec 2026)

- A funny hook about the news, our own stickers and animations, and a take that starts a debate.
- The take is framed as an opinion or a question ("Hot take: ...?"), never stated as fact.
- Facts stay exact: source and date on screen, no exaggerated numbers for the joke.
- Never tag, mention or show another account's content unless the owner names it; never mock a real person.
