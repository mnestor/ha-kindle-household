# Kindle household

Kindle household management for Home Assistant: which series are whose, what comes next, and what is borrowed.

**Unofficial.** This is not made, supported or approved by Amazon. It uses the same private interfaces as the Kindle apps, which can change or stop working at any time. "Kindle" is a trademark of Amazon.com, Inc. or its affiliates.

![A shelf of books](brand/icon.png)

## What it does

- A shelf for each reader, opened by their own Home Assistant login: the next book in every series, what is caught up, paused or finished, and which borrowed books are in use.
- New books land in *Unfiled* until somebody says whose they are.
- An email on the morning a pre-ordered next book comes out.
- Keeps Kindle collections in step with the shelves, if you want that.
- Returns borrowed books, and shows where each reader is in a book.
- Sensors per reader in Home Assistant, for dashboards and automations.

It has two parts, both in this repository:

| Part | What it is |
|---|---|
| **App** `kindle_household` | The shelves, the database and everything that talks to Amazon. Appears as *Kindle* in the sidebar. |
| **Integration** `custom_components/kindle_household` | The sensors, the sign-in alert and the *Get new books* button. |

## What you need

- Home Assistant OS or Supervised, 2025.12 or newer, on `amd64` or `aarch64`.
- An Amazon account at **amazon.com**. Other Amazon sites are not supported.
- One or two readers. More than two is not possible yet.

## Installing

1. **The app.** Settings → Apps → Install app → ⋮ → Repositories, add `https://github.com/mnestor/ha-kindle-household`, install *Kindle household* and start it.
2. **The integration.** In HACS, ⋮ → Custom repositories, add the same address as type *Integration*, install *Kindle household* and restart Home Assistant.
3. Home Assistant finds the app: Settings → Devices & services → *Kindle household* → Add.
4. Open *Kindle* in the sidebar, add the readers and connect Amazon. [The app's documentation](kindle_household/DOCS.md) has the details.

## Entities

| For each reader | For the household |
|---|---|
| Reading now (titles as an attribute) | Loans in use |
| Borrowed | Library |
| Next book out | Last sync |
| Caught up | Amazon sign-in (a problem when it has to be connected again) |
| Finished | Get new books |
| Paused | |
| Unfiled | |
| Next release (title as an attribute) | |

## Your data

Everything stays on your Home Assistant. The app talks to Amazon, with the sign-in you give it; to your own mail server, if you set one; and to Hardcover, if you enter a token. The pages load book covers from Amazon and fonts from Google.

## Developing

```
python3 -m unittest discover -s tests   # the app; Python's own library is enough
node --test tests/                      # its pages
pytest                                  # the integration; needs pytest-homeassistant-custom-component
```

[MIT License](LICENSE)
