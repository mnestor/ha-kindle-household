# Changelog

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
