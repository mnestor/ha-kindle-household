# Design System: Kindle household

Taken from what the pages already look like (`kindle_household/shelves/page/tracker.css`, `settings.css`). The tokens are the custom properties at the top of `tracker.css`; every colour comes from there, in light and dark.

## World

Character: a quiet reading ledger. Dense, calm and exact: somebody glances at it to see what to read next, and files a pile of books now and then.

## Color

Light / dark.

- `--ground` #F1F4F2 / #0F1312, `--surface` #FFFFFF / #171C1A, `--surface-2` #E7ECEA / #1F2624: greenish neutrals, so covers are the only loud thing on the page.
- `--ink` #16201D / #E7ECEA, `--ink-2` #3E4B47 / #B9C4BF, `--muted` #5C6965 / #8E9C97: title, supporting text, facts. Muted still reads as body text (5.2:1 on the ground).
- `--line` #D5DDD9 / #28312E inside a group, `--line-strong` #B9C4BF / #3A4642 around a control.
- `--accent` #0E6F66 / #4FC9B8, with `--accent-ink` on it and `--accent-soft` #D6EDE9 / #163A35 under it: links, the one main action, what is read, and work that is going on.
- `--amber` #8F5200 / #E3A64A with `--amber-soft` #FBEBD2 / #3A2A12: something wants the reader's attention, such as a next book or a lost sign-in.
- Danger is `--gap` #C2493A / #E07A6C: a book that is missing. On a button only for the one that confirms replacing everything or removing a reader.

## Typography

Loaded by one Google Fonts link with `display=swap`; each family has a system font behind it, for a house without internet.

- `--font-display` Bricolage Grotesque: titles only. `--font-body` Atkinson Hyperlegible: everything else, chosen for being easy to read. `--font-mono` JetBrains Mono: book numbers, codes and keys, which have to line up.
- Scale: 12 / 13 / 14 / 15 (body) / 17 (row title) / 19 / 21 / 26 to 36 (page title). Fields are 16 on a phone, or iOS zooms in.
- Weights: 400 text, 600 row titles, 700 page titles and what matters in a sentence.

## Spacing

- Base unit: 2px; scale: 4 / 6 / 8 / 10 / 12 / 14 / 18 / 28.
- Rhythm: dense. 6 to 8 within a group, 14 around a row or card, 18 to 28 between sections.

## Radii

- `--radius` 6px: cards, fields, buttons, notices.
- 3px: covers, book numbers and tags. 999px: filter chips and status pills. 50%: a borrowed book's number and dots.
- Things are kept apart by borders, not by shadows. `--shadow` is only for what floats over the page.

## States

- Hover: the border goes to `--ink-2`; a row gets `--surface-2`.
- Focus: 2px outline in `--focus`, 2px away from the element.
- Pressed or chosen: `--ink` with `--ground` text for a view in the menu or a filter.
- Disabled: 50 % opacity and a `not-allowed` cursor; `progress` while it is at work.
- Touch: at least 44px high.

## Status and badges

Text on tint, light / dark.

- Borrowed: `--accent` on `--accent-soft`, 4.9:1 / 6.1:1
- Next book is out, trouble: `--amber` on `--amber-soft`, 5.3:1 / 6.5:1
- Caught up: `--ink-2` on `--surface-2`, 7.6:1 / 8.6:1
- Paused and other quiet ones: `--muted` on `--surface`, 5.7:1 / 6.0:1
- Finished: `--ground` on `--have`, 11.2:1 / 14.6:1
- Notice, work going on: `--ink` on `--accent-soft`, 13.6:1 / 10.4:1
- Notice, trouble: `--ink` on `--amber-soft`, 14.2:1 / 11.6:1

## Motion

- 160 to 200ms, ease-out, for a row that opens or a sheet that comes up. Only when the system does not ask for less motion.

## Components

- Button `.btn`: surface with a `--line-strong` border. `.btn.go`: filled accent, one per view. `.btn.quiet`: no border.
- Menu `.view`: one line, name left and count right. Unknown count: a dash; zero: still there, muted. Beside the list from 861px, below that over it with `--shadow`, 44px lines. The bar above the list always names the view. The same menu is on every page, Settings included (`menu.html`, `page-drawer.js`).
- Row, card, notice: surface or tint, `--radius`, a border or none, no shadow.

## Voice

- Plain sentences to one reader: what happened, then what to do. Sentence case, verbs on buttons, "Settings" and "app" as Home Assistant says them. A guess is never shown as a fact.
