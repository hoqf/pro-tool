# Changelog

Every version of Pro Tool. The app offers new versions automatically (**Update now / Later**).

## build 4 - 2026-12-12
- Setup can now repair or uninstall Pro Tool: open ProToolSetup.exe when Pro Tool is already installed.

## build 3 - 2026-12-12
- Side menu icons, and Pro Tool no longer shows a version number. Updates still arrive by themselves.

## v1 - 2026-12-06
- Version numbers are now simple: this is Version 1, and every update goes up by one. If you're on 2.3.2, download ProToolSetup.exe below once; after that updates install by themselves.

## v2.3.2 - 2026-12-06
- The delay between checks is now shown in seconds on the Speed card, in the Speed pop-up and in the log. You still type it in milliseconds.

## v2.3.1 - 2026-12-05
- Webhook tab: rename your webhooks with the new Rename button. The name is only shown in Pro Tool on your PC; Discord is not changed.

## v2.3.0 - 2026-12-05
- Webhook tab: your saved webhooks now show as cards with their Discord name and picture, in list or grid view. Every webhook has its own Send button that asks what to send, plus Send to all.

## v2.2.9 - 2026-12-05
- New Send a message panel on the Webhook tab: type anything and post it through all your webhooks

## v2.2.8 - 2026-12-05
- Multiple webhooks: put one webhook URL per line (up to 10) and every ping, summary and live scoreboard goes to all of them

## v2.2.7 - 2026-12-04
- Saved accounts that stop working now have a Replace token button - paste a new token and the account keeps its label and place in the list

## v2.2.6 - 2026-12-04
- Fixed: Setup could pick a wrong install folder (C:\Users\you\...) and then fail to install

## v2.2.5 - 2026-12-04
- Saved accounts now load each account's real Discord profile picture by themselves when Pro Tool opens - no need to press Test

## v2.2.4 - 2026-12-04
- Saved accounts now show each account's profile picture (press Test all once to load them)
- New grid layout for saved accounts - switch between list and grid with the button in the top left of the Saved accounts box
- Click any saved account to see all its details: username, display name, user ID, status and when it was last tested
- Setup now puts the desktop shortcut on your real desktop, even when OneDrive has moved it

## v2.2.3 - 2026-12-04
- Saved accounts and settings are no longer lost if Windows can't encrypt them or the settings file gets damaged (a damaged file is kept as dsv_settings.json.bad)
- You now see an error if a free name can't be saved to your results file
- You now see an error when Discord rejects your webhook (for example if it was deleted)
- A token that stops working now shows as an error instead of a normal finish
- Double-clicking Start no longer runs two scans at once
- Smaller and faster to start: the old desktop app code is gone

## v2.2.2 - 2026-12-02
- The download is now a themed installer: accept the terms, pick a folder, and it installs Pro Tool with shortcuts. Pro Tool still updates itself after that.

## v2.2.1 - 2026-11-22
- Presets moved to a wide tile at the top of Search, with a dropdown to load and save.
- Pop-up option windows now fade in quickly over a blurred background.

## v2.2.0 - 2026-11-22
- Redesigned Search tab: every category is now an equal-sized tile showing its current setting, and tapping one opens a pop-out window with its options.

## v2.1.9 - 2026-11-22
- Accounts page: show only the tokens that failed, and remove all failed tokens with one button.

## v2.1.8 - 2026-11-22
- Results tab: new Sort menu (newest, oldest, best rated, A to Z, shortest and more).
- Settings: Check for updates now turns into Update now / Later right there.

## v2.1.7 - 2026-11-22
- Fixed: saved tokens and accounts now stay saved after closing or updating Pro Tool (add them once more after this update).

## v2.1.6 - 2026-11-22
- Tighter layout: every page fits the window without scrolling, and lists fill the space available.

## v2.1.5 - 2026-11-21
- Live scoreboard: turn on 'Keep a live scoreboard message' on the Webhook page and one message in your channel updates itself during a scan.

## v2.1.4 - 2026-11-21
- The project now lives at github.com/hoqf/pro-tool (older copies are redirected automatically).
- Fixed the counters briefly showing "-0" when a scan starts.
- Removed an unused window type (tidier code).

## v2.1.3 - 2026-11-21
- The update prompt shows right after start-up, and tries again if the internet isn't ready yet.
- Update checks always get the newest version info.

## v2.1.2 - 2026-11-21
- The default search is now random 4-letter names (letters a-z).

## v2.1.1 - 2026-11-21
- Cleaner build.

## v2.1.0 - 2026-11-21
- First version with automatic, signed updates.
- Word builder (prefixes, suffixes, either-side parts), picked at random.
- Name ratings out of 10, and a rating range for what to make.
- Test names window on the Scan tab, with ratings.
- Token alerts: yellow alert and highlight when a token stops working.
- Delays in milliseconds, smooth window resizing, full refresh-rate window.
