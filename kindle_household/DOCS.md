# Kindle household

**Unofficial.** Not made, supported or approved by Amazon. It uses the same private interfaces as the Kindle apps, which can change or stop working at any time.

## Setting up

1. Start the app and open **Kindle** in the sidebar. It begins on its Settings page.
2. **Add the readers.** The first one is whose Amazon account has the library; with Amazon Household that includes what is shared.
3. Press **This is me** at your own name. From then on the sidebar opens your shelf. The other person does the same with their login, or an administrator chooses it under *More about…*.
4. Press **Connect Amazon** at the first reader. The page shows a code: open amazon.com/code, sign in there and enter it. The page then says whose account it is, and nothing is used before you confirm. Your password never goes through this app.
5. The library is read for the first time. That can take an hour; your shelf opens when it is done.

The other reader can connect their own account the same way. That shows where *they* are in each book, and puts the collections on Kindles that belong to their account.

At Amazon, each connected account shows up as a device named after this app. Removing that device there ends the connection.

## What runs when

| When | What |
|---|---|
| Wednesday 8:00 | The whole library is read again, and a summary is emailed |
| Every day 6:00 | The sign-in is kept fresh, and reading places are looked up |
| Every day 7:30 | Emails about pre-ordered books that come out today |

What was missed while the app was off is done once after it starts.

## Settings

- **Your emails**: whether you want the release-day emails, and where to.
- **Mail server**: needed for any email. *Send a test email* shows whether it works.
- **Kindle collections**: keeps a collection per reader on the Kindles, and one each for what they paused, dropped and hid. Every connected account gets all of them, of both readers, with the books that account has. Collections you made yourself are left alone; one with the same name as a reader has to be renamed first. Off until you turn it on.
- **Suggestions from Hardcover**: a token from a free hardcover.app account adds synopses and *You might like*.
- **Bring data from another installation**: upload its `shelves.db`. Stop the other installation first.

Everybody can change their own emails and connect their own account. The rest needs an administrator.

## Backups

The app is part of Home Assistant's backups and stops for a moment while it is copied. **A backup holds the Amazon sign-in**, so encrypt backups that leave the house.

## When something is wrong

- **The sign-in no longer works**: press *Connect Amazon again*. The *Amazon sign-in* entity turns on when this happens, so an automation can tell you.
- **Home Assistant does not find the integration**: restart the app. If that does not help, add *Kindle household* under Devices & services by hand, with what Settings shows under *Home Assistant integration by hand*.
- Anything else: the app's log says what each job did.
