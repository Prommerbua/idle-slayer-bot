# idle-slayer-bot

Python bot for the game Idle Slayer. Started as a copy of santiguti/idle-slayer-bot (MIT, no shared history);
improvements from the earlier AutoIt bot (Prommerbua/Idle_Slayer_Script, branch
`fix/chest-hunt-focus-and-pause`) are being ported in.

- **What to do next:** `docs/porting-plan.md` (order, sources, all measured values).
- **Words:** `GLOSSARY.md`. Use its terms in code, logs and messages.
- **Decisions:** `docs/adr/`.

## Rules

- Where this bot and the AutoIt bot solve the same thing, this bot's solution stays; port ours only where
  something is missing or theirs is shown to fail on our setup.
- Coordinates given to `Game` are AutoIt coordinates (client + 8 px, + 31 px); colours `0xRRGGBB`.
- Windows is the main platform. The existing Linux (X11) support stays; new features may be Windows-only.
- `upstream` is santiguti's repo, read-only (push disabled). Their later fixes are carried over by hand.
- Bot logic stays independent of the UI; the UI (to be rewritten in PySide6) uses a narrow interface.

## Commands (uv, Python 3.12+)

```powershell
uv sync                              # create .venv with the dependencies from pyproject.toml
uv run python -m idle_runner         # start the bot with its window
uv run python -m idle_runner probe   # window info, grab timings, probe.png
uv run pytest                        # tests
```

## Agent skills

### Issue tracker

GitHub Issues on `Prommerbua/idle-slayer-bot` (never upstream). See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
