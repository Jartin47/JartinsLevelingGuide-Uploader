# Jartin's Leveling Guide: the uploader

A small program for players of the WoW Forever addon **Jartin's Leveling Guide**. The guide records
what it sees while you quest (quest givers, turn-in spots, objectives, flight masters, dungeon drops), and
an addon cannot reach the internet. This program sends that record to the guide's author, so the routes get
corrected. Running it is up to you: the addon works without it.

It runs on Windows, and since 1.3.0 on a Mac and on Linux. **On a Mac and on Linux it has not been tried with the
real game yet.** The author has neither, so it was tested there with made-up game folders only. If you run it,
please say how it went, good or bad, in the
[issues](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/issues).

## Get it
1. Download `JartinsLevelingGuide-Uploader-1.3.0.zip` from the
   [latest release](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/releases/latest) and unzip it
   (on Windows: right-click it, **Extract All**).
2. Put the folder anywhere you like: your Desktop, your Documents, the game folder, another drive. The program
   finds the game by itself, and asks you for the folder if it cannot. Only do not put it into the addon's own
   folder: updating the addon replaces it.

## Use it
1. Play with the guide on, then log out of the game (or type `/reload`).
2. Start it:
   - **Windows:** double-click **Send my data**.
   - **Mac:** double-click **Send my data.command**. The first time the Mac refuses to open it. Open System Settings,
     **Privacy & Security**, scroll down and click **Open Anyway**. Or open Terminal, type `sh` and a space, drag
     the file into the window and press Return.
   - **Linux:** open a terminal in the folder and type `sh "Send my data.sh"`.
3. The first time it says what it is about to send and asks. If it finds a combat log, it asks whether to send
   numbers from it too (damage, hits, misses, by spell and creature; no names). On Windows it then asks whether to
   send by itself after you play; **Automatic sending on or off** changes both answers later.

With automatic sending (Windows) the program stays running in the background: it watches the guide's saved file and
sends when the game has written it, at each logout and `/reload`. The window of **Send my data** says whether it is
running, what was found, what was sent and what to do next. If you move the folder later, run **Send my data** once
from the new place. On a Mac and on Linux sending by itself is not there yet. It comes with a later version.

## On a Mac and on Linux
- The program is a PowerShell script. Windows has PowerShell built in; a Mac and Linux need **PowerShell 7**,
  Microsoft's own free program. If it is installed, the start file uses it. If it is not, the start file offers to
  fetch PowerShell 7.7.1 from [Microsoft's releases](https://github.com/PowerShell/PowerShell/releases/tag/v7.7.1)
  (about 70 MB, about 200 MB once unpacked) into the uploader's own folder and nowhere else. It asks first, and it
  checks what arrived against a SHA-256 fingerprint written in the start file before it unpacks or starts anything.
  It asks for no password and installs nothing: delete the folder and PowerShell is gone with it. Answer no, and
  nothing is fetched or changed.
- It looks for the game in the usual places: on a Mac in `/Applications`, Battle.net's list and a few folders on
  every disk; on Linux inside the folders of Wine, Lutris, Steam's Proton and Bottles. Nobody has seen yet where
  the game really is there, so these places are a best guess. If it does not find the game, it asks for the folder
  once and remembers it.
- `README.txt` has the details.

## What it is
- `upload.ps1`, a PowerShell script, and its start files: two `.cmd` files for Windows, `Send my data.command`
  for a Mac and `Send my data.sh` for Linux (the last two are the same file). All are plain text: open them in
  Notepad or any text editor to read exactly what they do.
- `README.txt` says what is sent (no character, account or realm names, no chat, gear or gold), where it
  goes and how to stop it. Read it first.
- After each send of combat numbers, `combat-numbers-last-sent.txt` holds all that was sent.
- `tests` holds the program's tests. They run at every push on Windows, on a Mac and on Linux
  (`.github/workflows/tests.yml`), with made-up game folders and a stand-in for the form. `python tests/run.py`
  runs them on your own computer. They are not in a release's zip.

## What is new in 1.3.0
- It runs on a Mac and on Linux: sending by hand and the combat numbers. Not yet tried with the real game there.
- On a Mac and on Linux the start file uses PowerShell 7 if it is installed, and else offers to fetch it into the
  uploader's own folder, after a yes.
- Windows: nothing changes in what you see or are asked. One fault is mended: now and then **Send my data** took
  the part that runs in the background for gone, and started it anew.
- Nothing new is sent: not which system you use, and not which PowerShell.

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
