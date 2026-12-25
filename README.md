# Jartin's Leveling Guide: the uploader

A small Windows program for players of the WoW Forever addon **Jartin's Leveling Guide**. The guide records
what it sees while you quest (quest givers, turn-in spots, objectives, flight masters, dungeon drops), and
an addon cannot reach the internet. This program sends that record to the guide's author, so the routes get
corrected. Running it is up to you: the addon works without it.

## Get it
1. Click **Code**, then **Download ZIP**, and unzip it.
2. Put the folder anywhere inside the game folder (the one that holds `WTF` and `Interface`), for example
   `World of Warcraft\_forever_\JartinsLevelingGuide-Uploader`. If the game is installed in its usual place,
   the folder can be anywhere. Do not put it into the addon's own folder: updating the addon replaces it.

## Use it
1. Play with the guide on, then log out of the game (or type `/reload`).
2. Double-click **Send my data**.
3. The first time it says what it is about to send and asks. It then asks whether to do this by itself each
   time you sign in to Windows; **Automatic sending on or off** changes that later.

## What it is
- `upload.ps1`, a Windows PowerShell script, and two launchers. All are plain text: open them in Notepad to
  read exactly what they do.
- `README.txt` says what is sent (no character, account or realm names, no chat, gear or gold), where it
  goes and how to stop it. Read it first.

## Licence
GPL-3.0 (see `LICENSE`). Copyright (C) 2026 Jartin.
