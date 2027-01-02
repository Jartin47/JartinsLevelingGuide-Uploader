# Jartin's Leveling Guide: the uploader

A small program for players of the WoW Forever addon **Jartin's Leveling Guide**. The guide records
what it sees while you quest (quest givers, turn-in spots, objectives, flight masters, dungeon drops, and from
version 2.28.5 of the guide on the innkeepers you talk to), and
an addon cannot reach the internet. This program sends that record to the guide's author, so the routes get
corrected. Running it is up to you: the addon works without it.

It runs on Windows, and since 1.4.0 on a Mac and on Linux. **On a Mac and on Linux it has not been tried with the
real game yet.** The author has neither, so it was tested there with made-up game folders only, and automatic
sending on GitHub's test machines, where no game is and nobody signs in. If you run it, please say how it went,
good or bad, in the [issues](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/issues).

## Get it
1. Download `JartinsLevelingGuide-Uploader-1.4.2.zip` from the
   [latest release](https://github.com/Jartin47/JartinsLevelingGuide-Uploader/releases/latest) and unzip it
   (on Windows: right-click it, **Extract All**).
2. Put the folder anywhere you like: your Desktop, your Documents, the game folder, another drive. The program
   finds the game by itself, and asks you for the folder if it cannot. Only do not put it into the addon's own
   folder: updating the addon replaces it.

## Use it
1. Play with the guide on, then log out of the game (or type `/reload`).
2. Start it. Each file's name begins with the system it is for:
   - **Windows:** double-click **Windows - Send my data.cmd** (Windows may leave out the `.cmd` when it shows it).
   - **Mac:** double-click **Mac - Send my data.command**. The first time the Mac refuses to open it. Open System
     Settings, **Privacy & Security**, scroll down and click **Open Anyway**. Or open Terminal, type `sh` and a
     space, drag the file into the window and press Return.
   - **Linux:** open a terminal in the folder and type `sh "Linux - Send my data.sh"`.
3. The first time it says what it is about to send and asks. If it finds a combat log, it asks whether to send
   numbers from it too (damage, hits, misses, by spell and creature; no names). Then it asks whether to send by
   itself after you play.
4. **Automatic sending on or off** asks three questions again, whenever you like, with nothing to type but y or n:
   sending by itself, the combat numbers, and the places where you saw a creature that walks around (see "What is
   new in 1.4.1"). On Windows double-click `Windows - Automatic sending on or off.cmd`, on a Mac
   `Mac - Automatic sending on or off.command`, and on Linux type `sh "Linux - Automatic sending on or off.sh"`.

## Automatic sending
Nothing of it is set up before your yes. With a yes the program stays running in the background, from that moment
and again from each sign-in: it watches the guide's saved file and sends when the game has written it, at each
logout and `/reload`. It sends nothing that **Send my data** would not send. It is set up for you alone, inside
your own folder, and never asks for an administrator or a password. What a yes sets up:

| System | What starts it at sign-in | Where |
|---|---|---|
| Windows | one shortcut | your Startup folder |
| Mac | one launch agent file, `com.github.jartin47.jartinslevelingguide-uploader.plist` | `Library/LaunchAgents` in your own folder |
| Linux | one systemd user service, `jartinslevelingguide-uploader.service`, and the link that switches it on | `.config/systemd/user` in your home folder |

- **Automatic sending on or off**, answered with n, ends it at once and takes that away again.
- On a Mac it cannot start from Desktop, Documents, Downloads, iCloud Drive or another disk: the Mac keeps
  programs in the background out of those. There the program asks whether it may keep a copy of itself in
  `Library/Application Support/JartinsLevelingGuide/Uploader`, and switching off deletes that copy too.
- On Linux it needs systemd with its part for your own programs (`systemctl --user`). Where that is missing, the
  program says so and does not ask.
- If the uploader's folder lies on a disk that is not there yet when you sign in (a Mac, Linux), nothing is
  started at that sign-in and nothing is taken away: it starts again at the next sign-in with the disk there, or
  when you start **Send my data**.
- The part that stays takes memory for as long as you are signed in: about 75 MB on Windows (all but some 10 MB of
  it put aside while it waits), and about 100 to 170 MB on a Mac and on Linux, where it is PowerShell 7.
- If you move the folder later, run **Send my data** once from the new place. If you want to delete the folder,
  switch automatic sending off first.

`README.txt` says all of it exactly, for each system: every file and folder, what switching off takes away, and
what to delete by hand if the folder went first.

## On a Mac and on Linux
- The program is a PowerShell script. Windows has PowerShell built in; a Mac and Linux need **PowerShell 7**,
  Microsoft's own free program. If it is installed, the start file uses it. If it is not, the start file offers to
  fetch PowerShell 7.7.1 from [Microsoft's releases](https://github.com/PowerShell/PowerShell/releases/tag/v7.7.1)
  (about 70 MB, about 200 MB once unpacked) into the uploader's own folder and nowhere else. It asks first, and it
  checks what arrived against a SHA-256 fingerprint written in the start file before it unpacks or starts anything.
  It asks for no password and installs nothing: delete the folder and PowerShell is gone with it. Answer no, and
  nothing is fetched or changed. Automatic sending needs that PowerShell to stay where it is.
- It looks for the game in the usual places: on a Mac in `/Applications`, Battle.net's list and a few folders on
  every disk; on Linux inside the folders of Wine, Lutris, Steam's Proton and Bottles. Nobody has seen yet where
  the game really is there, so these places are a best guess. If it does not find the game, it asks for the folder
  once and remembers it. Automatic sending there reads that one game folder and does not search the other disks:
  a second copy of the game elsewhere is sent when you start **Send my data**.
- `README.txt` has the details.

## What it is
- `upload.ps1`, a PowerShell script, and its start files, two for each system: `Windows - Send my data.cmd` and
  `Windows - Automatic sending on or off.cmd`, the same two as `Mac - ... .command` for a Mac and as
  `Linux - ... .sh` for Linux (the `.command` and the `.sh` of each are the same file). All are plain text: open them in Notepad or any text editor to read exactly
  what they do.
- `README.txt` says what is sent (no character, account or realm names, no chat, gear or gold), where it
  goes, what automatic sending sets up and how to stop it. Read it first.
- After each send of combat numbers, `combat-numbers-last-sent.txt` holds all that was sent.
- `tests` holds the program's tests. They run at every push on Windows, on a Mac and on Linux
  (`.github/workflows/tests.yml`), with made-up game folders and a stand-in for the form. `python tests/run.py`
  runs them on your own computer. They are not in a release's zip.

## What is new in 1.4.2
- The six files you start have new names, with the system first, so that you see at once which ones are for you:
  - `Windows - Send my data.cmd` and `Windows - Automatic sending on or off.cmd`
  - `Mac - Send my data.command` and `Mac - Automatic sending on or off.command`
  - `Linux - Send my data.sh` and `Linux - Automatic sending on or off.sh`
- What the program sends is the same as in 1.4.1.
- If you had an older version and automatic sending is on: start the new **Send my data** once yourself. It looks
  whether automatic sending starts the right files, and puts it right if not.
- If you unzipped this version over the old folder, the files with the old names are still there, and they still
  work. The new **Send my data** names them and asks once whether to delete them. Only if you type `y` are they
  deleted, and only those that are just as an older version brought them.
- If you said no, they stay, and you may delete them yourself whenever you like. But do not delete them before you
  have started the new **Send my data** once: until then a Windows shortcut for automatic sending still leads to
  the old name.

## What is new in 1.4.1
- From its version 2.28.8 on the guide notes where you stood when you saw a creature one of your quests wants and
  whose way the guide does not know: the creature's name and number and up to 24 spots for each, without the time
  or the order. The author works out the creature's way from them, so that the arrow can lead along it.
- These spots say where you have been, so the program sends them only after a yes that named them:
  - If you use the program for the first time, its one question "Send it?" is for the quest data and for these
    places, and what it says before the question names both.
  - If you said yes with 1.4.0 or older, that yes does not count for them. **Send my data** asks once more, about
    the places alone, the first time it finds some. Enter alone is a no, and with a no everything else is sent as
    before. Automatic sending never asks, and sends none before that yes.
  - **Automatic sending on or off** asks about them as its last question, so you can change your mind either way.
- 1.4.0 and older never send these places: the guide keeps them apart from the code those versions read.
- Nothing else is new in what is sent. `README.txt` says all of it under "The places where you saw a creature that
  walks around", and its part "Stopping" is now called "Changing your mind".
- `README.txt` now also says that on Linux PowerShell may write this program's text (never your data) into the
  system's journal when it starts.
- The tests have a part "places". It also runs version 1.4.0 as it was released, which git has to give from this
  repository's history, so the workflow now fetches that history with the commit.

## What is new in 1.4.0
- It runs on a Mac and on Linux, with everything it does on Windows: sending by hand, the combat numbers, and
  sending by itself after you play. Not yet tried with the real game there.
- On a Mac and on Linux the start file uses PowerShell 7 if it is installed, and else offers to fetch it into the
  uploader's own folder, after a yes.
- Automatic sending on a Mac and on Linux starts only after your yes, is set up for you alone and without an
  administrator, and **Automatic sending on or off** takes all of it away again. `README.txt` names every file.
- **Automatic sending on or off** is there for a Mac and for Linux too, so nothing has to be typed but y or n.
- A fault that 1.2.1 has is mended, on Windows too: if you switched automatic sending on with **Automatic sending
  on or off** before **Send my data** had ever asked "Send it?", nothing was ever sent, and nothing said so. Now
  **Automatic sending on or off** asks that question first, and with a no automatic sending stays off. If your PC
  is in that state from 1.2.1, start **Send my data** once and answer y.
- Windows: switching automatic sending off now deletes the copy of itself that the program keeps on the PC when
  its folder lies on the network, and the window says so. Until 1.2.1 that copy stayed. A copy this version made
  is deleted without a question. About a copy that 1.2.1 or an older version left, the window asks first
  ("Delete it too?"), and deletes it only if you type y. The program's notes beside the copy stay.
- Windows: nothing else changes in what you see or are asked. One more fault is mended: now and then **Send my
  data** took the part that runs in the background for gone, and started it anew.
- The program sends nothing new of its own: not which system you use, and not which PowerShell. What the guide
  records is the guide's matter, and from its version 2.28.5 on its code holds three more things: the innkeepers
  you talked to, the spot where a quest was picked up when the game names no giver, and up to five spots of an
  objective that is done over a whole area. `README.txt` names them under "What is sent", and what the program
  says before its question "Send it?" now names the innkeepers and the pickup spot too. Whoever said yes to
  sending before is not asked again.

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
