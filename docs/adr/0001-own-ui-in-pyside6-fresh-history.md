# Own UI in PySide6, copied code without shared history

This bot started as a copy of santiguti/idle-slayer-bot (MIT), taken as a single initial commit without its
git history, and its tkinter UI will be replaced by our own in PySide6. Keeping the history would have let us
merge their future fixes, but a rewritten UI would conflict with every UI change they make anyway, and we want
the project to be our own; their later fixes (e.g. for new game versions) are carried over by hand, using the
read-only `upstream` remote to see them.

## Consequences

- Bot logic changes from upstream are ported manually; keeping our logic changes small and separate from the
  UI keeps that cheap.
- The UI talks to the bot only through a narrow interface (status, settings, start/stop, events), so the bot
  logic does not depend on PySide6.
