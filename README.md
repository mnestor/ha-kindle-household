# Kindle household

Keep track of the series and books in your Kindle library, for yourself or for two people who share one. It runs in Home Assistant or as a container of its own.

**Reading on your own?** Amazon shows you what you bought. This app shows where you stand: which series have a next book out, which one is announced and when, which ones you skipped, and what you paused or gave up on. It can email you on the morning the next book comes out in a series you are caught up on.

**Sharing a library?** Then each of you also has your own shelf, so it is clear which series are whose and what each of you already gave up on. It works whether your Kindles are on separate Amazon accounts that share books through Amazon Household, or are all signed in to the same account.

**Unofficial.** This is not made, supported or approved by Amazon. It uses the same private interfaces as the Kindle apps, which can change or stop working at any time. "Kindle" is a trademark of Amazon.com, Inc. or its affiliates.

![Ann’s shelf: a menu with counts, and each series with the next book](docs/images/shelf.png)

*An invented library, as in all pictures here.*

**Read on:** [Installing](#installing) · [Without Home Assistant](docs/standalone.md) · [How to use it](kindle_household/DOCS.md#using-it) · [Questions](docs/questions.md) · [Automations and dashboards](docs/automations.md)

## What it does

**Keeps track of your series.** For each series you see which books you have, which one is next, whether it is out yet, and which ones you skipped. You can get an email on the morning a pre-ordered next book comes out.

**Sorts out what is yours.** New books wait until you say **Mine** or **Ignore**. When two of you read, each has their own shelf, and who is logged in decides which one opens. You answer for yourself only; what the other reader took, you can take too.

**Lets you stop following a series, in the way you mean it:**

| Mark it | When | What happens |
|---|---|---|
| **Paused** | Not now, maybe later | It leaves your reading list and sends no release emails. Look under *Paused* whenever you like: each series there still says how many more books are out and what is coming. |
| **Dropped** | You did not like it | It leaves your reading list and sends no release emails. Books like it are suggested less. |
| **Finished** | You read it all | It leaves your reading list, and comes back when there is a new book. |
| **Hidden** | It is yours, but you do not want to see it | You only see it under *Hidden*. |
| **Ignored** | It is not yours | It is in none of your Kindle collections. Another reader sees no difference. |

![The Paused list, with how many more books are out in each series](docs/images/paused.png)

With two readers, each marks their own shelf. You can drop a series the other one is still reading.

**Manages your Kindle collections.** If you turn it on, the Kindles get a collection for each reader, and one each for what they paused, dropped and hid. Change a mark on the shelf and the collections follow within a few minutes. Collections you made yourself are left alone.

**And also:**

- Puts what is on your Kindle on your shelf, so there is less to sort.
- Shows what is borrowed from Kindle Unlimited, and returns it.
- Shows how far each reader is in a book, when they have their own Amazon account.
- Suggests what to read next, from what each reader kept and dropped, with a free [Hardcover](https://hardcover.app) account. [How that works](kindle_household/DOCS.md#suggestions-and-hardcover).
- In Home Assistant, gives sensors per reader, for dashboards and automations.

## What it looks like

| A series, opened | On a phone |
|---|---|
| ![A series with its books, status, genre and note](docs/images/series.png) | ![A new book on a phone, to ignore or to take](docs/images/phone-unfiled.png) |

## Two parts

It has two parts, both in this repository:

| Part | What it is |
|---|---|
| **App** `kindle_household` | The shelves, the database and everything that talks to Amazon. Appears as *Kindle* in the sidebar. |
| **Integration** `custom_components/kindle_household` | The sensors, the alerts and the *Get new books* button. |

## What you need

- Home Assistant OS or Supervised, 2025.12 or newer, on `amd64` or `aarch64`. Or, [without Home Assistant](docs/standalone.md), Docker and a proxy that signs people in.
- An Amazon account at **amazon.com**. Other Amazon sites are not supported.
- One or two readers. More than two is not possible yet. Two can have their own Amazon accounts or share one. [What differs between the two](kindle_household/DOCS.md#one-amazon-account-or-several).

## Installing

This is for Home Assistant. For anything else, see [Without Home Assistant](docs/standalone.md).

1. **Get the integration.** [Open this repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=mnestor&repository=ha-kindle-household&category=integration), download it and restart Home Assistant.
2. **Add it.** [Add Kindle household](https://my.home-assistant.io/redirect/config_flow_start/?domain=kindle_household) and confirm. It installs the app, starts it and links the two. The first time takes a few minutes.
3. Open *Kindle* in the sidebar, connect Amazon and, if somebody else reads too, choose who. [The app's documentation](kindle_household/DOCS.md) has the details, and how to use it day to day.

The app also works without the integration: Settings → Apps → Install app → ⋮ → Repositories, add `https://github.com/mnestor/ha-kindle-household` and install *Kindle household*. If you add the integration later, Home Assistant finds the app by itself.

## Entities

| For each reader | For the household |
|---|---|
| Read lately: books whose place moved in the last 30 days (titles as an attribute; unknown on a shared Amazon account) | Borrowed now |
| Borrowed | Library |
| Next book out | Last sync |
| Caught up | Amazon sign-in (a problem when it has to be connected again) |
| Finished | Kindle collections (a problem when they could not be updated; what is wrong is an attribute) |
| Paused | Get new books |
| Nobody's yet: what nobody has taken and you have not ignored | |
| Next release (title as an attribute) | |

[Examples](docs/automations.md): a message on the day a book comes out, a warning when Amazon has to be connected again, and a card for a dashboard.

## Your data

Everything stays on your Home Assistant, or in your container. The app talks to Amazon, with the sign-in you give it; to your own mail server, if you set one; and to Hardcover, if you enter a token in the app's configuration. The pages load book covers from Amazon and fonts from Google.

## Developing

```
python3 -m unittest discover -s tests   # the app; Python's own library is enough
node --test tests/                      # its pages
pytest                                  # the integration; needs pytest-homeassistant-custom-component
```

[MIT License](LICENSE)
