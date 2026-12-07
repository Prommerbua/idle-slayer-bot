# Porting plan

This repository starts from a copy of [santiguti/idle-slayer-bot](https://github.com/santiguti/idle-slayer-bot)
(commit `088e0ea`, 2026-11-30). The improvements made earlier to the AutoIt bot
[Prommerbua/Idle_Slayer_Script](https://github.com/Prommerbua/Idle_Slayer_Script) (branch
`fix/chest-hunt-focus-and-pause`) are ported here where this bot does not already cover them.

Rule: where both bots solve the same thing, **this bot's solution stays** (it is tested here and often more
complete). Ours only goes in where something is missing, or where a test on our setup shows theirs fails.

## Order

1. **Play Bonus Stage 1** (this bot skips it)
2. **Souls multiplier check** before ascending
3. **+15 ms per key hold** and the **fail dialog found with tolerance** (bonus stages)
4. **Pause hotkey** that stops every action
5. **New UI in PySide6** (see [ADR 0001](adr/0001-own-ui-in-pyside6-fresh-history.md)), including the
   **ascension estimate**
6. Later, optional: keep jumping during auto upgrade and the ascension check

Steps 1-4 change bot logic only and were done in the old tkinter UI. Step 5 replaced the UI (done: PySide6 is the
only window, issue #12).

## Coordinates

`Game` takes **AutoIt coordinates** (window coordinates, i.e. client area + 8 px border, + 31 px title bar) and
converts them itself (see `idle_runner/game.py`). All values below are AutoIt coordinates and can be used as
they are. (Screenshots taken with AutoIt's `_ScreenCapture_CaptureWnd` are 7 px narrower on the left; values
measured in those were converted.)

Colours are `0xRRGGBB`; "tol N" is AutoIt's shade variation (each channel within ±N).

## Already covered here (keep this bot's version)

| Topic | Here | AutoIt version |
|---|---|---|
| Chest hunt: missing life saver, abort, give up | `minigames/chest_hunt.py` (skips the saver, aborts on focus loss, 5 min limit) | skip saver, abort on pause/focus, 3 grid retries |
| Bonus Stage 2 section 1 sync | `bonus_stage.py` `S1_SYNC` (151-220, 465) | 9 px range 216-224 |
| Bonus Stage 2 section 2 sync | `S2_SYNC` pit edges (767,631)+(508,631) `0x151515` | cave rock `0x452030` + 1680 ms |
| Ascend at a % | `ascend_bonus.py`, `bonus_glyphs.py` | `ReadDigits.ps1` (5x7 templates) |
| Minions without Leadership Master | `minions.py` (claims, sends, daily bonus) | clicks every green button |
| Debug capture | `blackbox.py` frame recorder | ffmpeg video |

If this bot's ascension % reader misreads on our setup, the AutoIt reader is the fallback: it reads the
**CpS line**, falls back to the **Souls line**, and treats a difference over 0.15 between the two as a
misread (the game rounds them separately, e.g. 8.7 % / 8.8 %).

## 1. Play Bonus Stage 1

Where: `idle_runner/minigames/bonus_stage.py`, `bonus_stage()`: `if skip or stage == 1: do_nothing(...)`.
This bot already recognises Stage 1 before the swipe (`stage_number`, sky (108,114) `0x1E131F`). The AutoIt
bot recognised it after the swipe by its pink sky; either works.

Source: AutoIt `Libraries/BonusStage.au3`, `#Region BonusStage1` (commit `33bb2fe`).

**Stage 1 sky** (after the swipe, for the whole stage): `0xFA9BFF` tol 6 in all three boxes
(307-327, 45-55), (647-667, 45-55), (987-1007, 45-55).

**Section sync** (each of the 4 sections): the first pit reaching the right screen edge.
- Pit: dark colour `0x101820` tol 32 in **both** rows (1280-1284, 678-684) and (1280-1284, 720-726).
  The lower row stays above the in-game FPS counter (black box from y ~740).
- Confirm: check again **100 ms** later; the sync time is the *first* hit. Real pits stay > 170 ms;
  dark water edges flash up to ~66 ms.
- Before section 1 the wait starts right after the swipe; between sections, after the last press of the
  previous section + ~1.2 s. Timeout 30 s.

**Presses**: for each press, wait until `sync + at + offset`, then hold Up for `hold + hold_extra`.
- `offset = +15 ms` (the AutoIt run was ~30-45 ms early with -25).
- `hold_extra = +15 ms` (presses act 10-20 ms shorter than sent on this setup).
- Time everything against one timer: coarse sleep, then a short busy wait (Sleep's error adds up).

| Section | at (ms after sync) | hold (ms) |
|---|---|---|
| 1 | 2067, 3867, 4934, 6867, 9700, 11467, 12534, 14367, 17267, 19034, 20134, 22034 | 160 × 12 |
| 2 | 1600, 2933, 3867, 4800, 5367, 7667, 9067, 9867, 10867, 11367, 13667, 15067, 16000, 16900, 17400, 19667, 21067, 21867 | 160, 95, 72, 62, 237, 160, 38, 72, 32, 237, 160, 160, 43, 30, 237, 160, 40, 160 |
| 3 | 1333, 1867, 3033, 3767, 4500, 5000, 6933, 8000, 8567, 9667, 10400, 11200, 11633, 13567, 14633, 15200, 16267, 16967, 17800, 18300, 20167, 21200, 21767, 22900, 23633 | 47, 37, 67, 44, 30, 237, 160, 46, 46, 33, 44, 33, 237, 160, 63, 104, 32, 30, 44, 137, 160, 49, 170, 30, 73 |
| 4 | 1100, 1600, 2433, 3433, 4033, 5300, 5866, 6700, 7700, 8300, 9600, 10133, 10966, 12000, 12566, 13800, 14333, 15166, 16233, 16800, 18133, 18700, 19500, 20900, 21500, 22766, 23300 | 30, 37, 30, 30, 160, 45, 30, 30, 46, 160, 45, 30, 30, 30, 160, 46, 38, 30, 30, 160, 47, 37, 30, 30, 160, 30, 204 |

How they were measured, so they can be re-measured if the game changes:
- From a flawless reference run (1280x720, 30 fps): take-off frames per press, relative to the section's
  first pit at the right edge.
- Hold from jump height: `rise_px ≈ 990 · hold_s + 132` (30 ms = small hop, ~160 ms = full jump).
- **Ceiling jumps** (character reaches the top of the screen, height is capped): the hold sets how long it
  stays up instead. Calibration on this setup: 52 ms sent → 533 ms up, +1 ms up per ms held. Section 2/3
  values 237 etc. come from that. Section 4's ceiling jumps need the *short* hold (145 ms was 170 ms too long).
- Section 4's hops at 2433, 6700, 10966, 15166, 19500 were first discarded as noise (a hanging block passes
  the measuring column at the same time) but are real.

Course notes: the course is the same as the reference video except the end of section 2 (an extra box and pit
after "Section Completed Flawlessly"; falling there is harmless). The course moves ~486 px/s.

**After the last section**: press nothing until the stage is over (the coin and Soul Goblin run still goes
on; auto jump would hop over the goblins). This bot already waits for the shop button after every stage;
check that the jumper stays paused until then. (Shooting the goblins like in Bonus Stage 2 would be better.)

## 2. Souls multiplier check before ascending

Where: before opening the ascension panel in the auto-ascend flow (`runner.py` / `shop.py`). This bot has
`soul_bonus_active` (`actions.py`), but it is only used for rage.

Source: AutoIt `Libraries/ReadDigits.ps1` `-SoulsBuff`, `SoulsBuffActive()` in `Idle Runner.au3` (`dd9993d`).

Active multipliers show as orange text (`0xFFA700`, dark outline) at the top centre, e.g. `13x Souls 00:27`
and `9x CpS 00:15`, in any order.
- Quick check: no pixel `0xFFA700` tol 25 in (487-807, 110-260) → no multiplier.
- Otherwise: orange mask (R ≥ 225, |G − 0xA7| ≤ 30, B ≤ 50) in (487-807, 110-260); text lines are row
  runs 8-14 px tall, centred near x 648 (±80); glyphs are column runs; a gap > 5 px starts a new word
  (glyphs are 2-3 px apart, words 8-9 px).
- **"Souls"** = a word of 5 glyphs whose 4th glyph (the "l") is ≤ 3 px wide and the others > 3 px
  (measured widths 6, 7, 7, 2, 6). Timers like `00:27` also have 5 glyphs, but the narrow one (":") is the 3rd.
- If active: don't open the panel, try again at the next check.

## 3. +15 ms per key hold, fail dialog with tolerance

- `Game.hold()` holds exactly `press_ms`. On this setup jumps came out ~10 px low; adding 15 ms to every hold
  in the bonus stages (and Ascending Heights) fixed it in the AutoIt bot. Keep the following timing unchanged
  (shorten the post-delay by the same 15 ms). Make it a setting.
- Fail dialog ("Second Wind" / "Close"): this bot checks the exact pixel (716, 600) `0xAF0000`. In a recorded
  run the button measured `0xB30000` and the AutoIt bot missed the dialog. Search (700-740, 575-598)
  `0xAF0000` tol 20 instead.

## 4. Pause hotkey

This bot pauses when the game loses focus and aborts routines on the next input (`GameUnavailable`), but has
no hotkey. The AutoIt bot used **Home** to pause/resume (and Shift+Esc to quit). Pausing must stop every
running action (upgrade, ascension, quests, bonus stage) before its next input, and must never let a check
that was running (e.g. reading the ascension %) end in an ascension.

## 5. UI in PySide6

Rewrite `idle_runner/ui/` in PySide6, talking to the bot only through a narrow interface (status, settings,
start/stop, events). That interface is `idle_runner/control.py` (`BotControl`); the window uses only it, and `tests/test_control.py` checks that the UI package imports nothing else of the bot. Add the
**ascension estimate**:
- Keep the last 6 readings (time, %); rate = (newest − oldest) / minutes between them; ETA = (target − now) /
  rate; show e.g. `Ascension: 6.4% now -> 10% in ~21 min (~15:25), +0.18%/min`.
- Start over after an ascension or when the % drops by more than 0.5 (manual ascension).
- Replayed on real readings: within a few minutes near the target; very pessimistic in the first ~10 min
  after an ascension (growth starts slowly).

## 6. Later: jumping during menus

The AutoIt bot kept jumping/boosting/shooting while auto upgrade used the shop and during the ascension %
check, and paused only right before ascending. This bot pauses the jumper for every routine and also waits
for Random Boxes before opening panels. Only try this as an option.

Now the setting `keep_jumping_in_menus` (off by default, #13). It covers the jumper only: the waits for Random Boxes stay. Whether it helps still needs a human watching the game.
