# uno

An agent skill (for Gemini CLI / Claude Code style `SKILL.md` skills) with one goal: a perfect grade by studying exactly for the exam, using the most effective and efficient study techniques available (retrieval practice, spacing, interleaving, immediate feedback, exam-format practice). It covers:

- weekly explainer notes from slides and lecture transcripts, plus one complete course content file built from all sources
- past exams: a one-to-one transcript with full solutions for each, and one analysis of how the exam is asked
- Socratic deepening and zero-spoiler tutorial correction
- Notion weekly checkbox sync
- Anki cards, handed entirely to your own `anki-flashcards` skill, plus an Anki MCP helper (exam-day forgetting check, apply & sync)
- exam practice in the final 2–3 weeks, in any form that fits, always at least at past-exam level, with the focus on deep understanding and reasoning

## Install

Copy this folder into your skills directory, e.g. `~/.gemini/config/skills/uno` or `~/.claude/skills/uno`.

`scripts/anki.py` talks to an Anki MCP server at `http://127.0.0.1:3141/` (override with `ANKI_MCP_URL`). Python 3.9+ stdlib only.

## Prerequisites

You need two other skills installed next to this one, plus one Anki add-on:

1. **Socratic tutor:** Jane Street's [`socratic-tutor`](https://github.com/janestreet/agent_skills/tree/master/socratic-tutor) (MIT). uno uses it for all Socratic explaining, checks and repair.
2. **An Anki card skill** named `anki-flashcards` that describes the cards *you* want (format, length, deck, tags, style). uno sets no card rules of its own and leaves everything about cards to that skill, so write one that matches your own taste.
3. **Anki MCP Server add-on** by [ankimcp.ai](https://ankimcp.ai), AnkiWeb code [`124672614`](https://ankiweb.net/shared/info/124672614). In Anki Desktop: *Tools → Add-ons → Get Add-ons…*, paste the code, restart. With default settings it serves MCP at `http://127.0.0.1:3141/` while Anki is open, which is what `scripts/anki.py` talks to.

## Optional tools

- **Lecture transcription (on-device):** [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) and `ffmpeg` to download recordings, and a local Whisper model to transcribe them, e.g. on Apple Silicon:

  ```bash
  yt-dlp -x --audio-format m4a -o "lecture.%(ext)s" "<url>"
  uvx --from mlx-whisper mlx_whisper lecture.m4a --model mlx-community/whisper-large-v3-turbo --language de --output-format txt
  ```

- **Printable mock exams:** any HTML-to-PDF route works, e.g. headless Chrome with `--print-to-pdf`.
