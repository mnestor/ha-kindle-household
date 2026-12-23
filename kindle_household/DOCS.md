# Kindle household

Manage the Kindle library you share at home: whose books are whose, what comes next in each series, and which collections are on the Kindles. It works with separate Amazon accounts that share books through Amazon Household, and with one account that all Kindles are signed in to.

**Unofficial.** Not made, supported or approved by Amazon. It uses the same private interfaces as the Kindle apps, which can change or stop working at any time.

## Setting up

1. Start the app and open **Kindle** in the sidebar, as an administrator. It begins on its Settings page.
2. Enter your name and press **Connect Amazon**. Use the account that has the library; with Amazon Household that includes what others share with it. The page shows a code: open amazon.com/code, sign in there and enter it. The page then says whose account it is, and nothing is used before you confirm. Your password never goes through this app.
3. Open your shelf. The library is read for the first time, and the shelf fills in by itself: all books within a few minutes, then what comes next in each series, genres and covers. That can take an hour. You can file books meanwhile.
4. **Who else reads?** Choose their Home Assistant login. From then on Kindle opens their own shelf for them. Somebody without a login can be added by name.
5. Under **Amazon accounts**, say whether everybody has their own or you all use the same one (see below).

With the integration installed, every Home Assistant login can be chosen. Without it, only those who have opened Kindle once.

At Amazon, each connected account shows up as a device named after this app. Removing that device there ends the connection.

## Using it

### Say whose it is

New series and books are under **Unfiled**, on both shelves, until somebody files them. **File one by one** shows them one at a time, which is quickest on a phone; **Select several** files many at once. Until you say whose a series is, the app does not guess.

With one reader there is nobody to choose between, but filing still says that you want it on your shelf.

### Follow your series

**Reading** is everything of yours that is not put away. The menu narrows it down: *Next book is out*, *Caught up*, *Next one announced*, *Missing books* and so on. Open a series to see all its books, tick what you read elsewhere, note where you stopped, or change its genre.

### Put a series away

Open the series and choose its status. Each reader has their own, so what you drop stays on the other's shelf. *Paused*, *Dropped* or *Finished* on something unfiled also files it as yours, and taking it off your shelf clears the status.

| | Leaves *Reading* | Release-day email | When a new book comes |
|---|---|---|---|
| **Paused** | Yes | No | It stays under *Paused*, where its row says how many more are out and what is coming |
| **Dropped** | Yes | No | It stays under *Dropped* |
| **Finished** | Yes | Yes | It returns to *Reading*, marked as new, when a book is announced and again when it is out |
| **Hidden** | Yes | No | It stays under *Hidden* |

*Paused* is for series only; a single book can have the others. *Finished* means you liked it and counts for *You might like*; *Dropped* counts against similar books; *Hidden* says nothing about your taste. Choose *Auto* to put a series back.

The weekly summary leaves out a series once every reader of it has paused, dropped or hidden it.

### Give borrowed books back

**Borrowed now** lists what is in use from Kindle Unlimited. **Return** gives a book back at Amazon.

Press **?** or choose **Help** in the menu for what the numbers mean and the keyboard shortcuts.

## One Amazon account or several

| | Everybody has their own | We all use the same one |
|---|---|---|
| Shelves, series, statuses, notes | Yes | Yes |
| Collections on the Kindles | On every connected account | On the one account |
| Where you are in a book | Read from your Kindle, once you connect your account | **Not read and not shown** |
| Amazon's read marks | Used | **Not used**; you tick what you have read |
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
- **Kindles, phones and tablets**: whose each device is. A reader can have as many as they like. Each is shown with its name at Amazon, when Amazon gives one, and a few of the books on it. You can give it another name here. It is used to show what is on the other reader's devices, and as a hint while filing.
- **Kindle collections**: keeps a collection per reader on the Kindles, and one each for what they paused, dropped and hid. Every connected account gets all of them, of both readers, with the books that account has. They follow within a few minutes of a change on the shelf, so change the mark there and not the collection on the Kindle. Collections you made yourself are left alone; one with the same name as a reader has to be renamed first. Off until you turn it on.
- **Bring data from another installation**: upload its `shelves.db`. Stop the other installation first.

Everybody can change their own emails and connect their own account. The rest needs an administrator.

## Configuration

On the app's own page in Home Assistant, under *Configuration*. Restart the app after a change:

- **Day and time of the weekly sync**, **time of the daily check**, **time of the release emails**: see *What runs when*.
- **Mail server**, its port, encryption, user name and password, **emails come from**, and **weekly summary and problems go to**: needed for any email. Each reader's own address for the release emails is under *Settings* in the app.
- **Hardcover token** (optional): adds synopses, *You might like*, and a genre where Amazon gives none. Get it from a free hardcover.app account: its settings, under API. It is used from the next weekly sync after a restart of the app.

## Backups

The app is part of Home Assistant's backups and stops for a moment while it is copied. **A backup holds the Amazon sign-in**, so encrypt backups that leave the house.

## When something is wrong

More answers are on the [questions page](https://github.com/mnestor/ha-kindle-household/blob/main/docs/questions.md), and [examples of automations](https://github.com/mnestor/ha-kindle-household/blob/main/docs/automations.md) next to it.

- **The sign-in no longer works**: press *Connect Amazon again*. The *Amazon sign-in* entity turns on when this happens, so an automation can tell you.
- **There are no Kindle sensors**: they come from the integration, which is installed through HACS. Add *Kindle household* under Devices & services; it finds this app and links to it. If that fails, it says why, and offers to type what Settings shows under *Home Assistant integration by hand*.
- Anything else: the app's log says what each job did.
