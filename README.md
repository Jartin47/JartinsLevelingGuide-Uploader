# Jartin's Leveling Guide: the uploader

A small Windows program for players of the WoW Forever addon **Jartin's Leveling Guide**. The guide records
what it sees while you quest (quest givers, turn-in spots, objectives, flight masters, dungeon drops), and
an addon cannot reach the internet. This program sends that record to the guide's author, so the routes get
corrected. Running it is up to you: the addon works without it.

## Get it
1. Download `JartinsLevelingGuide-Uploader-1.1.0.zip` from the
   [latest release](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/releases/latest) and unzip it
   (right-click it, **Extract All**).
2. Put the folder anywhere you like: your Desktop, your Documents, the game folder, another drive. The program
   finds the game by itself, and asks you for the folder if it cannot. Only do not put it into the addon's own
   folder: updating the addon replaces it.

## Use it
1. Play with the guide on, then log out of the game (or type `/reload`).
2. Double-click **Send my data**.
3. The first time it says what it is about to send and asks. It then asks whether to do this by itself each
   time you sign in to Windows; **Automatic sending on or off** changes that later.

The window says each time what was found, what was sent and what to do next. If you said yes to automatic sending
and move the folder later, run **Send my data** once from the new place.

## What it is
- `upload.ps1`, a Windows PowerShell script, and two launchers. All are plain text: open them in Notepad to
  read exactly what they do.
- `README.txt` says what is sent (no character, account or realm names, no chat, gear or gold), where it
  goes and how to stop it. Read it first.

## What is new in 1.1.0
- It finds the game wherever it is installed (1.0 knew the folders above its own and `C:\Program Files` only).
- It mends its Startup shortcut when that leads to a folder that is gone.
- It says every time what it found, sent and did not send, and tells you when an automatic run did not work.
- An automatic run waits for the internet after sign-in.

## Licence
GPL-3.0 (see `LICENSE`). Copyright (C) 2026 Jartin.
