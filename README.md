# Jartin's Leveling Guide: the uploader

A small Windows program for players of the WoW Forever addon **Jartin's Leveling Guide**. The guide records
what it sees while you quest (quest givers, turn-in spots, objectives, flight masters, dungeon drops), and
an addon cannot reach the internet. This program sends that record to the guide's author, so the routes get
corrected. Running it is up to you: the addon works without it.

## Get it
1. Download `JartinsLevelingGuide-Uploader-1.2.1.zip` from the
   [latest release](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/releases/latest) and unzip it
   (right-click it, **Extract All**).
2. Put the folder anywhere you like: your Desktop, your Documents, the game folder, another drive. The program
   finds the game by itself, and asks you for the folder if it cannot. Only do not put it into the addon's own
   folder: updating the addon replaces it.

## Use it
1. Play with the guide on, then log out of the game (or type `/reload`).
2. Double-click **Send my data**.
3. The first time it says what it is about to send and asks. If it finds a combat log, it asks whether to send
   numbers from it too (damage, hits, misses, by spell and creature; no names). It then asks whether to send by
   itself after you play; **Automatic sending on or off** changes both answers later.

With automatic sending the program stays running in the background: it watches the guide's saved file and sends when
the game has written it, at each logout and `/reload`. The window of **Send my data** says whether it is running, what
was found, what was sent and what to do next. If you move the folder later, run **Send my data** once from the new
place.

## What it is
- `upload.ps1`, a Windows PowerShell script, and two launchers. All are plain text: open them in Notepad to
  read exactly what they do.
- `README.txt` says what is sent (no character, account or realm names, no chat, gear or gold), where it
  goes and how to stop it. Read it first.
- After each send of combat numbers, `combat-numbers-last-sent.txt` holds all that was sent.

## What is new in 1.2.1
- Fixed, for players who send combat numbers and play past midnight: 1.2.0 counted the last fight before midnight for
  the next day, and lost its numbers when no other fight from that day and place was in the same send. Nothing with a
  name was sent because of it.

## What is new in 1.2.0
- Automatic sending now sends after you play. Until 1.1.0 it ran only once at each sign-in to Windows, at most once in
  20 hours, so an evening's data waited for a later sign-in.
- With a yes of its own it sends numbers from the combat log. The log itself never leaves your PC.
- On a network folder it offers to keep a copy of itself on this PC for the automatic sending.

## What is new in 1.1.0
- It finds the game wherever it is installed (1.0 knew the folders above its own and `C:\Program Files` only).
- It mends its Startup shortcut when that leads to a folder that is gone.
- It says every time what it found, sent and did not send, and tells you when an automatic run did not work.
- An automatic run waits for the internet after sign-in.

## Licence
GPL-3.0 (see `LICENSE`). Copyright (C) 2026 Jartin.
