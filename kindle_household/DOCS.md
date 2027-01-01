# Kindle household

Keep track of the series and books in your Kindle library: what comes next in each series, what you put away, and which collections are on the Kindles. It works for one reader, and for two who share a library, where each has their own shelf. Two readers can have separate Amazon accounts that share books through Amazon Household, or one account that all Kindles are signed in to.

**Unofficial.** Not made, supported or approved by Amazon. It uses the same private interfaces as the Kindle apps, which can change or stop working at any time.

## Setting up

This is how it goes in Home Assistant. As a container of its own, [the login and the configuration are set up differently](https://github.com/mnestor/ha-kindle-household/blob/main/docs/standalone.md); the rest is the same.

1. Start the app and open **Kindle** in the sidebar, as an administrator. It begins on its Settings page.
2. Enter your name and press **Connect Amazon**. Use the account that has the library; with Amazon Household that includes what others share with it. The page shows a code: open amazon.com/code, sign in there and enter it. The page then says whose account it is, and nothing is used before you confirm. Your password never goes through this app.
3. Open your shelf. The library is read for the first time, and the shelf fills in by itself: all books within a few minutes, then what comes next in each series, genres and covers. That can take an hour. You can sort books meanwhile.
4. **Who else reads?** Skip this and the next step when it is only you. Otherwise choose their Home Assistant login. From then on Kindle opens their own shelf for them. Somebody can also be added by name and get a login later; until then nobody can change their shelf.
5. Under **Amazon accounts**, say whether everybody has their own or you all use the same one (see below).

With the integration installed, every Home Assistant login can be chosen. Without it, only those who have opened Kindle once.

At Amazon, each connected account shows up as a device named after this app. Removing that device there ends the connection.

## Using it

### Say what is yours

Everybody sorts for themselves, and never for somebody else. For each series or book you say **Mine** or **Ignore**. Two lists under *To sort* hold what you have not answered:

- **Nobody's yet**: nobody has taken it. New books start here.
- **Undecided**: somebody else reads it, and you have not said whether you do too.

**What is on your Kindle is put on your shelf for you**, as most books only get there when somebody sends them. That goes for every Kindle, phone and tablet that is yours under *Settings*, also for a book somebody else has taken already. For a book of a series, the whole series is taken. It happens each time the library is read, once for each book, so what you say about it afterwards stands: *Ignore* it, and it stays away. What you had ignored or hidden before is left alone.

**Sort one by one** shows them one at a time, which is quickest on a phone: swipe right for *Mine*, left for *Ignore*, up to skip it for now. **Select several** does many at once. When you start, that is the quickest way through *Undecided*: take the few you read, then select all the rest and ignore them.

**Ignored** things are under *Put away*. They are in none of your collections and nobody else notices. *Sort it later* brings one back to the list, and *Mine* takes it. You can ignore something of yours too: open it and press *Ignore*, press its status, or swipe left on a phone. That takes it off your shelf and clears its status. *Undo* brings both back.

The list at the top of the menu opens the other reader's shelf. You can look at it, but not change it. **Mine too** there puts a series or book on your own as well.

### Follow your series

**Reading** is everything of yours that is not put away. The menu narrows it down: *Next book is out*, *Caught up*, *Next one announced*, *Missing books* and so on. Open a series to see all its books, tick what you read elsewhere, note where you stopped, or change its genre.

**An omnibus or box set** counts as the books in it, also when Amazon lists it as a single book. A set that Amazon lists in a series of box sets counts in the series of its stories, when its title names the books. The app goes by the title and the description. When it is wrong, open the series and use *Part of a series*: the book number can be *1-5*. That goes for every reader.

### Put a series away

Open the series and choose its status. Each reader has their own, so what you drop stays on the other's shelf. *Paused*, *Dropped* or *Finished* on something that is not yours takes it for your shelf, and taking it off your shelf clears the status.

| | Leaves *Reading* | Release-day email | When a new book comes |
|---|---|---|---|
| **Paused** | Yes | No | It stays under *Paused*, where its row says how many more are out and what is coming |
| **Dropped** | Yes | No | It stays under *Dropped* |
| **Finished** | Yes | Yes | It returns to *Reading*, marked as new, when a book is announced and again when it is out |
| **Hidden** | Yes | No | It stays under *Hidden* |

*Paused* is for series only; a single book can have the others. *Finished* means you liked it and counts for *You might like*; *Dropped* counts against similar books; *Hidden* says nothing about your taste. Hide what is yours but you do not want to see; what is not yours, ignore. Choose *Automatic* (*None* for a single book) to put it back.

The weekly summary leaves out a series once every reader of it has paused, dropped or hidden it.

### Give borrowed books back

**Borrowed now** lists what is in use from Kindle Unlimited. **Return** gives a book back at Amazon.

### Books on paper

**Printed books** finds a book on Hardcover by its title and author, and adds it. It is a book like the others then: in its series with your Kindle books, or in a series of its own, and it goes on the shelf of whoever added it. Its series shows what is out and what is coming, from Hardcover. **Got by → Print** shows only what you have on paper, and **Got by → Audiobook** what you have from Audible. *Owned* is ebooks. Printed books are the household's, not one reader's. This needs a Hardcover token, see below.

### Find something new to read

**You might like** suggests up to 30 books to each reader. It needs a free Hardcover account, see [Suggestions and Hardcover](#suggestions-and-hardcover).

Press **?** or choose **Help** in the menu for what the numbers mean and the keyboard shortcuts.

### Ask an assistant

An assistant such as Claude can read the household's books, and add or take off printed books, through the Model Context Protocol (MCP). It signs in to Home Assistant as you, and sees what you marked. It cannot change anything else.

In Claude (the app or claude.ai): *Settings → Connectors → Add custom connector*. Give it a name and this address, with your own Home Assistant address in front:

```
https://your-home-assistant/api/kindle_household/mcp
```

Under *Advanced settings*, leave the OAuth client ID and secret empty, or choose Claude's published identity where the form offers it. Claude then opens Home Assistant's sign-in. Sign in as yourself: the shelf that belongs to your Home Assistant user is the one it sees.

Claude reaches Home Assistant from the internet, so this needs an address that works from outside, such as Home Assistant Cloud or your own. It needs the integration (see [Setting up](#setting-up)) too. Assistants that take a token instead can use a long-lived access token from your Home Assistant profile, as `Authorization: Bearer …`.

What it can do: search the library, list what has a next book out or announced, what you finished, paused or dropped, what is in print or from Kindle Unlimited, show a series in full, and find, add and take off printed books.

## Suggestions and Hardcover

[Hardcover](https://hardcover.app) is a website where people keep track of what they read. This app can ask it about your books. That is optional, and everything else works without it.

**What you get**

- **You might like**: suggestions for each reader.
- **Synopses**, also for books Amazon has none for or no longer sells.
- **New books after an omnibus.** Amazon does not say which series an omnibus belongs to. Hardcover often does, and leads the app to Amazon's page of that series.
- **Printed books**: found, and their series followed, as Amazon does not know them.
- **Genres** for single books, and for series Amazon gives none. Amazon's genre stays where there is one, and so does what you typed.

**Setting it up**

1. Make a free account at [hardcover.app](https://hardcover.app).
2. Copy the token from [hardcover.app/account/api](https://hardcover.app/account/api).
3. In Home Assistant, open *Settings → Apps → Kindle household → Configuration* and paste it at **Hardcover token**.
4. Restart the app. The first suggestions come with the next weekly sync.

One token is enough for the household. *Settings* in the app shows whether one is set and when Hardcover last answered.

**How the suggestions are chosen**

Hardcover lists similar books for most books. The app looks at those lists for everything on your shelf and adds them up:

| On your shelf | What it does |
|---|---|
| Yours, paused or finished | Similar books count for more |
| Dropped | Similar books count for less |
| Hidden, ignored, or not sorted yet | Nothing |

What is already in the library is left out, whoever reads it. Of a series you get the first book. Each suggestion says which of your books it comes from.

So the suggestions get better the more you have sorted, and *Dropped* is the way to say "less of this". **Not for me** removes one suggestion and says nothing about similar books. It goes to *Dismissed*, where you can bring it back. New suggestions come once a week.

**What Hardcover gets to see**

The Amazon numbers of books in your library, the title and author of those it does not find that way, and the words you search printed books for, all under your Hardcover account. It is not told who reads what, or what you paused, dropped or finished. Nothing is written to your Hardcover account, and what you keep there is not read.

**When it stops**

*Settings* says so when Hardcover does not answer. Usually the token has expired: copy a new one and restart the app. What you already have stays.

## Pages at Amazon

For what this app does not do. They show the account that is signed in at Amazon in your browser, and are also under *Settings*.

| Page | What for |
|---|---|
| [Books](https://www.amazon.com/hz/mycd/digital-console/contentlist/allcontent/dateDsc) | Everything in the account: send a book to a Kindle, return or delete it |
| [Collections](https://www.amazon.com/hz/mycd/digital-console/contentlist/collection/modDateDsc/) | Rename or delete a collection, such as one with the same name as a reader |
| [Devices](https://www.amazon.com/hz/mycd/digital-console/alldevices) | Names of Kindles and phones, and the device named after this app, which ends the connection when you remove it |
| [Kindle Unlimited](https://www.amazon.com/kindle-dbs/ku/ku-central) | What is borrowed, and the membership |
| [Amazon Family](https://www.amazon.com/myh/manage) | Who shares books with whom. It was called Amazon Household |
| [Members](https://www.amazon.com/hz/profilepicker/amazonfamily/members) | Everybody in the family, with and without an account of their own |
| [Enter a code](https://www.amazon.com/code) | Connecting an account to this app |

## One Amazon account or several

| | Everybody has their own | We all use the same one |
|---|---|---|
| Shelves, series, statuses, notes | Yes | Yes |
| Collections on the Kindles | On every connected account | On the one account |
| Where you are in a book | Read from your Kindle, once you connect your account | **Not read and not shown** |
| Amazon's read marks | Used | **Not used**; you tick what you have read |
| Whose a Kindle, phone or tablet is | Known from the account | **You choose it** in *Settings* |
| *Read lately* sensor (books whose place moved in the last 30 days) | A number | Unknown |

Amazon keeps one reading place and one read mark per book for a whole account, and does not say whose it is. With several people on one account they would be wrong for somebody, so the app leaves them alone.

Changing to *the same one* removes the second reader's connection here. Remove its device at Amazon too. Changing back needs that reader to connect again; what you ticked yourselves stays either way.

Reading places work across all devices signed in to the same account: a Kindle, and the Kindle app on a phone or tablet. Amazon keeps them in step, and the app reads the latest place.

## What runs when

| Usually | What | Setting |
|---|---|---|
| Wednesday 8:00 | The whole library is read again, and a summary is emailed | *Day* and *time of the weekly sync* |
| Every day 6:00 | The sign-in is kept fresh, and reading places are looked up | *Time of the daily check* |
| Every day 7:30 | Emails about pre-ordered books that come out today | *Time of the release emails* |

The settings are under *Configuration* on the app's own page in Home Assistant, in Home Assistant's time zone. **Restart the app after changing them.** What was missed while the app was off is done once after it starts.

To look for new books at other moments, let an automation press the integration's *Get new books* button.

## Settings

- **Your emails**: whether you want the release-day emails, and where to.
- **Mail server**: shows what is set under *Configuration*. *Send a test email* shows whether it works.
- **Kindles, phones and tablets**: whose each device is. When readers have their own Amazon accounts, a device belongs to the reader whose account it is in, until you choose somebody else here. *Nobody here* is a choice too: use it for a child's tablet, or the books on it end up on your shelf. When you all use the same account, choose for each device yourself. A reader can have as many as they like. Each is shown with its name at Amazon, when Amazon gives one, and a few of the books on it. You can give it another name here. The books on a device [go on its reader's shelf](#say-what-is-yours) when the library is next read. If you change whose it is after that, what was already taken stays, and can be ignored with *Select several*.
- **Kindle collections**: keeps a collection per reader on the Kindles, and one each for what they paused, dropped and hid. Every connected account gets all of them, of both readers, with the books that account has. What nobody took is in none of them. They follow within a few minutes of a change on the shelf, so change the mark there and not the collection on the Kindle. Collections you made yourself are left alone; one with the same name as a reader has to be renamed first. Off until you turn it on.
- **Bring data from another installation**: upload its `shelves.db`. Stop the other installation first. It replaces every mark, reader and setting here, so the app asks before it does. A file that is damaged or not from this app is refused.
- **Put an earlier one back**: what a file replaced is kept, and listed here with its date. *Put back* takes it into use again; what was there until then is kept too.

Everybody can change their own emails and connect their own account. The rest needs an administrator.

## Configuration

On the app's own page in Home Assistant, under *Configuration*. Restart the app after a change:

- **Day and time of the weekly sync**, **time of the daily check**, **time of the release emails**: see *What runs when*.
- **Mail server**, its port, encryption, user name and password, **emails come from**, and **weekly summary and problems go to**: needed for any email. The encryption is STARTTLS unless you choose something else. With *none*, leave the user name and password empty: a password is never sent without encryption. Each reader's own address for the release emails is under *Settings* in the app.
- **Hardcover token** (optional): see [Suggestions and Hardcover](#suggestions-and-hardcover).

## Backups

The app is part of Home Assistant's backups and stops for a moment while it is copied. **A backup holds the Amazon sign-in**, so encrypt backups that leave the house.

## When something is wrong

More answers are on the [questions page](https://github.com/mnestor/ha-kindle-household/blob/main/docs/questions.md), and [examples of automations](https://github.com/mnestor/ha-kindle-household/blob/main/docs/automations.md) next to it.

- **The sign-in no longer works**: press *Connect Amazon again*. The *Amazon sign-in* entity turns on when this happens, so an automation can tell you.
- **The Kindle collections could not be updated**: the line at the top of the shelf and *Settings* say why, and the *Kindle collections* entity turns on. Most often an account already has a collection with the name the app wants to use, perhaps an empty one, which the app cannot see. Rename or delete it at Amazon under [Collections](https://www.amazon.com/hz/mycd/digital-console/contentlist/collection/modDateDsc/), signed in to that reader's account. The other collections are kept up to date meanwhile, and the missing one follows after the next change on a shelf.
- **There are no Kindle sensors**: they come from the integration, which is installed through HACS. Add *Kindle household* under Devices & services; it finds this app and links to it. If that fails, it says why, and offers to type what Settings shows under *Home Assistant integration by hand*.
- Anything else: the app's log says what each job did.
