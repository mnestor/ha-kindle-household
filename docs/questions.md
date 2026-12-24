# Questions

**Is it for us?**
- [We all use one Amazon account. Does it work?](#we-all-use-one-amazon-account-does-it-work)
- [We each have our own Amazon account. Does it work?](#we-each-have-our-own-amazon-account-does-it-work)
- [Can three or more of us use it?](#can-three-or-more-of-us-use-it)
- [Does it work for one reader?](#does-it-work-for-one-reader)
- [Does it work with an Amazon other than amazon.com?](#does-it-work-with-an-amazon-other-than-amazoncom)
- [Does it show audiobooks and paper books?](#does-it-show-audiobooks-and-paper-books)
- [Can I use it without Home Assistant?](#can-i-use-it-without-home-assistant)

**Is it safe?**
- [Does it get my Amazon password?](#does-it-get-my-amazon-password)
- [Does it change anything at Amazon?](#does-it-change-anything-at-amazon)
- [Can Amazon object?](#can-amazon-object)

**Using it**
- [Why is a new book not there?](#why-is-a-new-book-not-there)
- [What is the difference between paused, dropped, finished, hidden and ignored?](#what-is-the-difference-between-paused-dropped-finished-hidden-and-ignored)
- [I paused a series. How do I see that a new book came out?](#i-paused-a-series-how-do-i-see-that-a-new-book-came-out)
- [Why is a series I finished back?](#why-is-a-series-i-finished-back)
- [Why is a book on my shelf that I never took?](#why-is-a-book-on-my-shelf-that-i-never-took)
- [Can I sort the other reader's books for them?](#can-i-sort-the-other-readers-books-for-them)
- [What happens when I drop a series the other reader still reads?](#what-happens-when-i-drop-a-series-the-other-reader-still-reads)
- [Why is the number of books in a series wrong?](#why-is-the-number-of-books-in-a-series-wrong)
- [Can I use the collections I already have?](#can-i-use-the-collections-i-already-have)
- [Where do the suggestions come from?](#where-do-the-suggestions-come-from)
- [How do I get better suggestions?](#how-do-i-get-better-suggestions)
- [Where do I find my books, collections and devices at Amazon?](#where-do-i-find-my-books-collections-and-devices-at-amazon)
- [Why did I get no email?](#why-did-i-get-no-email)

**Stopping**
- [How do I remove it?](#how-do-i-remove-it)

---

## Is it for us?

### We all use one Amazon account. Does it work?

Yes. Each of you still gets a shelf, with your own marks and notes. What you miss is how far each of you is in a book: Amazon keeps one place per book for the whole account and does not say whose it is, so the app leaves it out.

### We each have our own Amazon account. Does it work?

Yes. The library is read from one account, so choose the one that sees the books the other shares through Amazon Household. The other reader can connect their own account too: then the app can show where they are in a book, and put the collections on their Kindles.

### Can three or more of us use it?

Not yet. The app handles one or two readers for now.

### Does it work for one reader?

Yes, and it is as useful for one as for two. Amazon shows what you bought; the app keeps track of what you read:

- which series have a next book out, and which one is announced and when,
- which books of a series you skipped,
- an email on the morning a pre-ordered next book comes out,
- what you paused, dropped or finished, with your own notes,
- collections on your Kindle that follow all that, if you want them.

Everything about another reader stays out of sight until you add one.

### Does it work with an Amazon other than amazon.com?

No, only amazon.com is supported.

### Does it show audiobooks and paper books?

It is made for Kindle books. When Amazon lists an audiobook or a print edition of the same book, it is shown together with the Kindle one, as one book.

### Can I use it without Home Assistant?

Yes, as a container behind a proxy that signs people in. [How to set it up](standalone.md). The shelves are the same; the sensors and automations need Home Assistant.

## Is it safe?

### Does it get my Amazon password?

No. You enter a code at amazon.com/code, on Amazon's own page. The app keeps a sign-in of its own, which you can end by removing its device at Amazon. Your backups contain that sign-in, so encrypt the ones that leave the house.

### Does it change anything at Amazon?

Only two things, and only if you want them: it keeps the Kindle collections up to date if you turn that on, and it returns a borrowed book when you press *Return*. It never buys or borrows. Connecting adds one device to your account.

### Can Amazon object?

It uses the same private interfaces as the Kindle apps and is not approved by Amazon. It can stop working at any time. Decide for yourself whether that is all right for your account.

## Using it

### Why is a new book not there?

The library is read once a week. Press *Get new books* to look now. New books are under *Nobody's yet* first, not under *Reading*.

### What is the difference between paused, dropped, finished, hidden and ignored?

All five take something off *Reading*. They differ in why you do it, and in what happens afterwards.

| | It means | Use it when | To take it back |
|---|---|---|---|
| **Paused** | Mine, but not now | You want to read on some day, without being reminded. For series only | Set the status to *Automatic* |
| **Dropped** | Mine, but I did not like it | You gave up on it and want fewer books like it | Set the status to *Automatic* (*None* for a single book) |
| **Finished** | Mine, and I read it all | You liked it and want to know when there is more | Set the status to *Automatic* (*None* for a single book) |
| **Hidden** | Mine, but I do not want to see it | It belongs to you but is in the way, such as a manual or a cookbook | *Unhide* |
| **Ignored** | Not mine | Somebody else reads it, or nobody does | *Mine*, or *Sort it later* to decide another time |

What happens then:

| | When a new book comes | Release-day email | Suggestions | Kindle collection, for a reader named Ann |
|---|---|---|---|---|
| **Paused** | It stays under *Paused*, which says how many more are out and what is coming | No | More like it | "Ann paused" |
| **Dropped** | It stays under *Dropped* | No | Fewer like it | "Ann dropped" |
| **Finished** | It returns to *Reading*, marked as new | Yes | More like it | "Ann", as before |
| **Hidden** | It stays under *Hidden* | No | No effect | "Ann hidden" |
| **Ignored** | It stays under *Ignored* | No | No effect | None of Ann's |

- Emails are only sent if you turned them on, collections only exist if they are turned on, and suggestions need [Hardcover](../kindle_household/DOCS.md#suggestions-and-hardcover).
- Each reader answers for themselves. A series can be *Dropped* on your shelf and *Finished* on the other reader's.
- **Hidden or Ignored?** Ask whether it is yours. If it is, hide it. If it is not, ignore it.
- **Paused or Dropped?** Ask whether you would like more books like it. If so, pause it. If not, drop it.

### I paused a series. How do I see that a new book came out?

Open *Paused* in the menu. Each series there says how many more books are out and what has been announced. Nothing is sent to you about it.

### Why is a series I finished back?

A new book was announced or came out. It goes away again when you mark it finished again.

### Why is a book on my shelf that I never took?

It is on one of your devices, so the app put it there for you. Press *Ignore* if you do not read it, and it does not come back. If many books are wrong, the device may be somebody else's: look under *Settings*, *Kindles, phones and tablets*. [How it works](../kindle_household/DOCS.md#say-what-is-yours).

### Can I sort the other reader's books for them?

No. Everybody answers for their own shelf only, administrators too. You can open their shelf and take something from it for your own with *Mine too*.

### What happens when I drop a series the other reader still reads?

Nothing changes for them: a status is for your own shelf only.

### Why is the number of books in a series wrong?

It is Amazon's count. A book you read elsewhere can be ticked in the series, and a single book can be put into a series by hand: open it and use *Part of a series*. For an omnibus the book number can be several, like *1-5*.

### Can I use the collections I already have?

They stay as they are. The app only changes the ones it made. If one of yours has the same name as a reader, rename it first.

### Where do the suggestions come from?

From [Hardcover](https://hardcover.app), based on the series you keep and drop. They need a free account and its token in the app's configuration, and arrive with the next weekly sync. [How to set it up, and how they are chosen](../kindle_household/DOCS.md#suggestions-and-hardcover).

### How do I get better suggestions?

Sort more of the library, and mark what you did not like as *Dropped*: similar books then count for less. *Not for me* only removes that one suggestion.

### Where do I find my books, collections and devices at Amazon?

The links are under *Settings* in the app and in [the documentation](../kindle_household/DOCS.md#pages-at-amazon).

### Why did I get no email?

Emails need a mail server in the app's configuration. For release days, each reader also turns them on under *Settings*, with their own address. They are only sent for a pre-ordered or announced book with a date, in a series you are caught up with.

## Stopping

### How do I remove it?

Uninstall the app and remove the integration. Then remove the device named after the app in your Amazon account. Collections that were made on your Kindles stay; delete them there if you do not want them.

---

Something else? [Open an issue](https://github.com/mnestor/ha-kindle-household/issues). Leave out names, addresses and anything else private from the log.
