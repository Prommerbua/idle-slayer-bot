# Idle Slayer bot

A bot that plays the idle game Idle Slayer: it keeps the run going and plays the minigames and menus the game
offers, the way a player would.

## The run

**Run**:
The normal endless-runner part of the game, where the character runs, jumps, boosts and shoots on its own.
_Avoid_: main game, normal mode

**Jumper**:
The bot's background loop that keeps jumping, boosting and shooting during the run.
_Avoid_: auto jump, shoot-and-boost

**Hold**:
How long a key (usually Up) stays pressed; for jumps it decides the jump's height or, at the ceiling, how
long the character stays up.
_Avoid_: press time, key duration

**Pause**:
The user stopping the bot with the Home key (Windows) until Home is pressed again: no input at all, and any
routine in progress is aborted before its next input. Losing the game's focus also pauses the bot.
_Avoid_: stop (that ends the bot), halt

**Ceiling jump**:
A jump that reaches the top of the screen, where its height is capped and only the hold time still matters.

## Bonus stages

**Bonus Stage**:
A timed minigame of four sections in which the character has to collect Bonus Spheres without falling; there
are Bonus Stage 1, 2 and 3, each with its own course.
_Avoid_: BS (in prose), bonus level

**Section**:
One of the four timed parts of a Bonus Stage, each started by a "3, 2, 1, Go!" countdown and completed by
collecting all its Bonus Spheres.
_Avoid_: phase, part

**Sync**:
The on-screen moment a section's timed presses are counted from, e.g. the section's first pit reaching the
right screen edge.
_Avoid_: trigger, start signal

**Reward run**:
The coins and Soul Goblins that follow a completed section, shown with "Section Completed Flawlessly!".

**Second Wind**:
The game's offer to replay a failed section, shown on the fail dialog next to "Close".

## Ascension

**Ascension**:
Resetting the run's progress in exchange for Slayer Points.
_Avoid_: prestige, reset

**Ascension bonus**:
The "+X% CpS bonus" shown on the Ascend button: how much the ascension CpS bonus would grow by ascending now.
_Avoid_: ascension percent, ascend %

**Ascension estimate**:
The bot's forecast of when the ascension bonus will reach the set target.

**Souls multiplier**:
A temporary boost to Souls gained, shown as orange text like "13x Souls 00:27"; ascending while it is active
would waste it.
_Avoid_: soul buff, souls bonus

**Ascension Tree node**:
An upgrade bought with Slayer Points in the Ascension Tree, e.g. "Protect" or "Leadership Master".
_Avoid_: ascension upgrade, perk

## Other minigames and menus

**Chest Hunt**:
A minigame of opening chests in a grid, where mimics end it and the life saver gives an extra life.

**Life saver**:
The chest in a Chest Hunt grid that grants an extra life.
_Avoid_: saver, treasure hunt saver

**Minion**:
A helper sent on timed missions from the minion tab, whose rewards are claimed when it returns.
