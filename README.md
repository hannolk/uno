# uni-bot

An agent skill (for Gemini CLI / Claude Code style `SKILL.md` skills) that coaches university self-study and exam prep:

- weekly explainer notes from slides and lecture transcripts
- Socratic deepening and zero-spoiler tutorial correction
- Notion weekly checkbox sync
- short atomic Anki cards (8–15 s recall) via an Anki MCP helper
- faithful timed mock exams in the final 2–3 weeks

## Install

Copy this folder into your skills directory, e.g. `~/.gemini/config/skills/uni-bot` or `~/.claude/skills/uni-bot`.

`scripts/anki.py` talks to an Anki MCP server at `http://127.0.0.1:3141/` (override with `ANKI_MCP_URL`). Python 3.9+ stdlib only.

The skill expects a companion `anki-flashcards` skill for card-writing rules.
