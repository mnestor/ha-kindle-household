# Changelog

## 0.11.1

- **Reading places every morning again.** A book Amazon no longer sells has no page in the store, and looking up its length ended the whole run. Once a week everything is asked about, and since that run never finished, every morning was that run, and every morning failed.
- **An assistant lists announced books soonest first.** They came by the name of the month: April before January.

## 0.11.0

- **Audiobooks apart.** *Got by → Audiobook* shows what you have from Audible. *Owned* now means ebooks only, so a series of which you only have the audiobook is not in it.
- **Ask an assistant about your books.** Claude, or another assistant that speaks MCP, can search the library, list what is out or announced, show a series, and add or take off printed books. In Home Assistant at `/api/kindle_household/mcp`, with Home Assistant's sign-in; in the standalone container at `/mcp`, with its own. See *Ask an assistant* in the documentation.

## 0.10.0

- **Printed books.** *Printed books*, next to *Get new books*, finds a book on Hardcover and adds it. It joins its series on the shelf, or makes one, and that series shows what is out and what is coming, like the Kindle ones. *Got by → Print* shows only these. Needs the Hardcover token.
- **Show only what you own, or only what came from Kindle Unlimited.** *Got by* sits next to Genre. Owned means bought, or shared in the family. Kindle Unlimited means lent now or before. A series with some of each shows under both.

## 0.9.0

- **Rate a series or a single book with one to five stars.** The stars are with the other fields of an open row. On a phone, *Rate* beside the card brings them out. Press the star that is set to take the rating away. It shows on the row, and each reader has their own.
- **Sort by *Highest rated*.**

## 0.8.3

- **The search box has a button that empties it.** No more holding the delete key on a phone.
- On an iPhone, after a search, the card of a book could open with a *Close* button that did not answer. The keyboard now goes away before the card opens.

## 0.8.2

- **The weekly email no longer says that an announced book is out** when Amazon's page of the series could not be read. Such a book is now under *Next book listed*.
- When that page cannot be read, the app tries it again, then keeps what it said the last time. The log says which pages failed and why.

## 0.8.1

- **A box set from a series of box sets counts in the series of its stories.** Amazon lists some sets as their own series, like *Road Collections*. A set there whose title names its books, like *Books 1-3*, now fills those places in *Road*, if it is by the same author. A series of box sets with nothing left in it is no longer shown.

## 0.8.0

- **The app also runs without Home Assistant**, as a container behind your own proxy: Traefik, nginx or Apache, with a login such as Pocket ID, Authelia or Authentik. [How to set it up](https://github.com/mnestor/ha-kindle-household/blob/main/docs/standalone.md). In Home Assistant nothing changes.
- Data brought from another installation no longer brings that installation's logins along. They were offered as readers here.

## 0.7.0

- **An omnibus or box set counts as the books in it.** *Books 1-3* is three books, and *The Complete Series* is all of them. Series of box sets keep their own numbers.
- **An omnibus that Amazon lists as a single book is a series now.** Whose it is, its status and your notes stay with it. How many books it has comes from its title or description.
- With a Hardcover token, the app looks for the series behind such an omnibus, and says when a new book is out or announced. This happens with the weekly sync.
- *Book number* takes several, like *1-5*. If the app put an omnibus in the wrong series, open it and use *Part of a series*.
- Ticking an omnibus as read ticks the books in it.

## 0.6.2

- The line with *Undo* goes away after ten seconds, or with *Close*. It used to stay, and on an iPhone the buttons at the top of the page could stop working while it was there.

## 0.6.1

- The app runs on Python 3.15. Nothing changes in how it works.

## 0.6.0

Safer:

- Bringing data from another installation asks first, and says what it replaces. The old data is kept, and *Settings* has a button to put it back.
- A file that is damaged, or not from this app, is refused before it replaces anything.
- **A mail server password is no longer sent without encryption.** With encryption *none* and a password, emails stop and the log says why: choose *starttls* or *tls*. A new installation starts with *starttls*.
- The code to connect an Amazon account is only shown to the reader it is for and to administrators.
- The browser only runs the scripts that belong to the pages of the app.
- The image the app is built on is pinned to an exact copy.
- A request that never ends, or stops halfway, is cut off.
- A line break in the title of a series no longer stops the release-day email.

Clearer:

- *Not saved yet* says why, shows that it is trying again, and says when it is saved.
- An email about a problem says what to do about it. The subjects start with *Kindle household*.
- *Remove* on a reader asks first.
- The app's configuration says which changes need a restart.
- The smallest texts and the book numbers are larger.
- *Stopped at chapter* has the same name for a series and a single book.
- An open row says *Whose it is*, instead of *Read by nobody yet*.
- A screen reader hears which books of a series are read, and which one is ticked under *Select several*. With a keyboard, the card you sort shows that it has the focus.
- In Home Assistant, *Unfiled* is called **Nobody's yet** and *Loans in use* is called **Borrowed now**, as in the app. It needs the update of the integration in HACS too. Entities you already have keep their IDs, so automations go on working.

## 0.5.7

- After the phone was asleep, the page said *Not saved yet* and *Try again* did not help until everything was loaded again. Home Assistant had ended its session. The page now gets a new one by itself and saves.
- It also tries again by itself every ten seconds, and only says *Not saved yet* when something really is not saved.

## 0.5.6

- The log says what it counts. *covers: 3082 wanted* was every book on the shelves, with the ones of a series that nobody has.

## 0.5.5

- When an Amazon account already has an empty collection with the name of a reader, the other collections are made and filled all the same.
- The shelf, *Settings* and the log say what is wrong with the collections, in whose account, and what to do about it.
- New entity in Home Assistant: **Kindle collections**, a problem when they could not be updated. It needs the update of the integration in HACS too.

## 0.5.4

- Swiping left on a phone ignores your own series and books too, such as a paused one. *Undo* brings it back with its status.
- Taking something off your shelf is called *Ignore* everywhere. On a larger screen it was called *Not mine*.

## 0.5.3

- A Kindle, phone or tablet belongs to the reader whose Amazon account it is in, without being told. What you chose in *Settings* stays.
- What is on your devices is put on your shelf when the library is read. Each book once, so when you ignore one it stays ignored.

## 0.5.2

- Help lists what paused, dropped, finished, hidden and ignored each mean and do, one below the other.
- The status that lets the library decide is called *Automatic* everywhere.

## 0.5.1

- *… reads too* lists everything you both read, also what you paused, dropped or finished. A series you just took shows up there at once.
- The questions page is easier to search, and says more about the difference between paused, dropped, finished, hidden and ignored.

## 0.5.0

- Everybody sorts for themselves only. You take a series or book as **Mine**, or you **Ignore** it. The buttons *(other reader)'s* and *Both of us* are gone.
- New: **Ignored**, for what you do not read. It is in none of your Kindle collections, and the other reader sees no difference.
- *To sort* in the menu has two lists: **Nobody's yet** (it was called *Unfiled*) and **Undecided**, which is what somebody else reads and you have not answered yet.
- On the cards, a swipe to the right is *Mine* and to the left is *Ignore*, for every reader. **Before, a direction stood for a person**, so tell the other reader. Looking through your own books, a swipe to the left does nothing; the button does.
- The other reader's shelf can be looked at but not changed. **Mine too** puts something from it on your own.
- *Not mine* on something of yours puts it under *Ignored*. What was hidden without being on anybody's shelf is there too.
- The shelves are chosen from a list at the top of the menu.
- *Settings* says how to get suggestions from Hardcover, whether a token is set and when it last answered. *You might like* no longer promises suggestions when there is no token. The documentation explains how they are chosen and what Hardcover gets to see.
- *Settings* and the documentation link to the pages at Amazon for books, collections, devices, Kindle Unlimited and the family.
- With one reader the page works. Until now it stopped with an error, so changes were not shown.
- Keys: `m` is mine and `i` is ignore. The letters of the readers, `b` and `u` are gone.
- A reader who was added by name needs a Home Assistant login, chosen in *Settings*, before their shelf can be changed.

## 0.4.0

- With a Hardcover token, single books get a genre, and so do series Amazon has none for. They come with the next weekly sync. A genre you typed yourself, and Amazon's, stay.
- Taking a series or book off your shelf also takes away the status you gave it. Undo brings both back.
- On something unfiled the menu asks whose it is first.
- The menu no longer has *Marked …'s*, which was nearly always empty: what you mark as the other reader's moves to their shelf by itself.
- Help explains the difference between paused, dropped, finished and hidden, and the documentation has a part on using the app.

## 0.3.2

- *Settings* has the same menu and the same fonts as the shelves, on a phone too.
- Keyboard shortcuts work as soon as the page is open. Before, `?` could open the help of Home Assistant until you clicked in the page.
- An audiobook with its publisher in the title, like "Emma [Tantor]", is one row with the ebook.
- Titles are sorted without a leading "The", "A" or "An".

## 0.3.1

- The menu on a phone works: nothing in it could be tapped, and it did not scroll.
- A lost Amazon sign-in says whose it is and what stops, and marks the *Views* button on a phone.
- The tables in *Stats* can show every genre and author.
- The key `/` in *Stats* opens the search.
- On narrow phones the bar at the top no longer covers the row you go to.

## 0.3.0

- One menu beside the list holds every view with its count, the switch between the shelves, and Settings. It replaces the tiles and filter buttons above the list. On a phone it slides in from *Views*.
- New view *Missing books*: series in which you skipped a number.
- New view *Stats*: books read, by genre and by author.
- A suggestion you marked *Not for me* stays under *You might like* > *Dismissed*, where you can bring it back.
- The colour key, the keyboard shortcuts and the explanation are together under *Help*.
- The view *3+ books in* is gone. Sorting by *Furthest in* puts the same series on top.
- A shelf opens right after bringing data from another installation, instead of after the next time it is made.

## 0.2.3

- Bringing data from another installation works again: every upload was refused with "body size".

## 0.2.2

- Shelves open right after Amazon is connected and fill in while the library is read, instead of only opening an hour later. The weekly reading fills them in the same way.
- A series that Amazon was not asked about yet says "Not checked yet", so a half-read library does not claim that you are caught up.
- A first reading that failed can be tried again from the shelf.
- With nothing filed yet, a shelf opens on Unfiled.
- A first read that was cut off by a restart starts again by itself.
- Kindles, phones and tablets show the name they have at Amazon. Without one it says "Device ending in" and the last four characters.

## 0.2.1

- The mail server and Hardcover fields are always shown in the app's configuration, also while they are empty.

## 0.2.0

- Adding the integration installs, starts and links this app.
- The first reader is the administrator who connects Amazon. Others are chosen from the logins of Home Assistant.
- For several people on one Amazon account: a setting that leaves out reading places and Amazon's read marks, because Amazon does not say whose they are.
- A reader can have several devices: Kindles, phones and tablets.
- The sensor *Reading now* is called *Read lately*: it counts books whose place moved in the last 30 days.
- The times of the weekly sync, the daily check and the release emails are in the app's configuration.
- The mail server moved from Settings to the app's configuration. One entered in 0.1.0 has to be entered again there.
- The Hardcover token moved from Settings to the app's configuration. A token entered in 0.1.0 has to be entered again there.

## 0.1.0

First version.
