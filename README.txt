Jartin's Leveling Guide: the uploader, version 1.3.0
====================================================

What this is
------------
The guide records what it sees while you quest: who gives each quest, who takes it, where the objectives
are, where the flight masters stand, what drops in dungeons. That is how its routes get corrected.

An addon cannot reach the internet. So when the game saves (logout, /reload or exit) the guide leaves a
"data code" in its saved file, and the small program in this folder sends that code to the guide's author.
It is the same code that /jlg export shows in game.

If you say yes to it, the program also sends numbers from your combat log: damage, hits, misses, by spell and
creature. No names. They show how hard each class really hits, for the guide's advice on talents and gear.

You do not have to run it. Data also travels in game, from one copy of the guide to the next (if you said
yes to sharing), and a code carries what your copy heard from others as well as what it saw. So one player
in a guild or a group of friends who runs this program brings in the data of everyone they met.

It runs on Windows, and since version 1.3.0 on a Mac and on Linux. It is the same program on all three.
On a Mac and on Linux it has NOT been tried with the real game yet: see "On a Mac" and "On Linux" below.

Where to put it
---------------
Unzip it (right-click the zip, Extract All) and put the folder anywhere you like: your Desktop, your
Documents, the game folder, another drive. It finds the game by itself. If it cannot, it asks you for the
folder and remembers it.
Two places are not good: the addon's own folder (Interface\AddOns\JartinsLevelingGuide), because updating the
addon replaces that folder, and a folder for temporary files, because Windows empties it.
A network folder works, but automatic sending from there only works while Windows can reach it. The program
offers to keep a copy of itself on this PC for that. (Windows also prints three lines about "UNC paths" when you
start it from a network folder. They do no harm.)
If you say yes to automatic sending, leave the folder where it is. If you do move it, run "Send my data" once
from the new place: that puts the automatic sending right again.

How to use it
-------------
1. Play with the guide on, then log out of the game (or type /reload).
2. Double-click "Send my data" in this folder. (On a Mac and on Linux: see below.)
3. The first time it tells you what it is about to send and asks. Answer y to send.
4. If it finds a combat log, it asks once whether to send numbers from it too. Enter alone is a no.
5. On Windows it then asks whether to send by itself after you play. That is up to you.
The window says each time what was found, what was sent, whether automatic sending is running, and what to do next.
It stays open until you press a key.

Windows may warn you before it runs a script that came from the internet: choose "More info", then "Run
anyway". The two programs here are plain text: open "Send my data.cmd" and "upload.ps1" in Notepad to read
exactly what they do.

On a Mac
--------
Not yet tried with the real game. The author has no Mac. So far this was tested with made-up game folders only.
If you run it, please tell how it went, good or bad: github.com/Jartin47/JartinsLevelingGuide-Uploader/issues

To start it: double-click "Send my data.command". A Terminal window opens and the program runs in it.
- The first time, the Mac refuses to open the file, because it came from the internet and Apple does not know
  it. Then open System Settings, go to Privacy & Security, scroll down to the line about "Send my data.command",
  and click "Open Anyway". After that a double-click works.
- Or use Terminal, which needs none of that: open Terminal, type   sh   and a space, drag "Send my data.command"
  into the window, and press Return.
- The Mac may ask whether Terminal may look into the folder (Desktop, Documents or Downloads). Say yes: the
  program has to read its own folder.

The program needs PowerShell 7, which is Microsoft's own and free. See "PowerShell 7 on a Mac and on Linux".

Where it looks for the game: World of Warcraft in /Applications, in the Applications and Games folders of your
own folder and in /Users/Shared, Battle.net's list of its games, a game that is running, and a few folders on
every other disk. Nobody has seen yet where the game really is on a Mac, so these places are a best guess. If
it does not find the game, it asks you for the folder once and remembers it.

Sending by itself is not there yet on a Mac. It comes with a later version. Start the program after you have
played.

On Linux
--------
Not yet tried with the real game. The author has no Linux PC with the game. So far this was tested with made-up
game folders only. If you run it, please tell how it went, good or bad:
github.com/Jartin47/JartinsLevelingGuide-Uploader/issues

To start it: open a terminal in this folder and type
    sh "Send my data.sh"
(Some file managers also run the file on a double-click, or offer "Run in terminal". Many do not.)

The program needs PowerShell 7, which is Microsoft's own and free. See "PowerShell 7 on a Mac and on Linux".

Where it looks for the game: on Linux the game runs inside a folder that Wine, or a program built on Wine, makes
to play a Windows PC. The program looks into the folders of plain Wine (.wine in your home folder, or the one
WINEPREFIX names), Lutris (Games in your home folder), Steam's Proton and Bottles, the last two also as Flatpak.
In each it tries the usual places for the game and Battle.net's list of its games. Nobody has seen yet where the
game really is on Linux, so these places are a best guess. If it does not find the game, it asks you for the
folder once and remembers it. Capital and small letters in folder names do not matter to it.

Sending by itself is not there yet on Linux. It comes with a later version. Start the program after you have
played.

PowerShell 7 on a Mac and on Linux
----------------------------------
The program is a PowerShell script. Windows has PowerShell built in. A Mac and Linux need PowerShell 7.
- If PowerShell 7 is installed, the start file uses it. Nothing is fetched.
- If it is not, the start file offers to fetch it for you, and asks first. It says what it fetches (PowerShell
  7.7.1 for your system and chip), from where (Microsoft's releases at github.com/PowerShell/PowerShell), how
  big it is (about 70 MB, about 200 MB once unpacked) and where it goes: into this folder, and nowhere else.
- What arrives is checked against a fingerprint (SHA-256) that is written in the start file. If it does not
  match, the file is deleted and nothing of it is unpacked or started.
- It asks for no password and installs nothing. Delete this folder and PowerShell is gone with it.
  (PowerShell may leave a few small files of its own in your home folder, in .cache/powershell,
  .config/powershell or .local/share/powershell. They are its own notes. Delete them too if you like.)
- If you answer no, nothing is fetched and nothing is changed. The window then names Microsoft's own page on
  how to install PowerShell 7. Install it that way and start the file again.
PowerShell 7 tells Microsoft that it was started, unless it is told not to. The start file tells it not to.
On Linux PowerShell needs a few of the system's own libraries (ICU among them). Most systems have them.

Automatic sending (Windows)
---------------------------
With your yes the program stays running in the background, from the moment you say yes and again from each
sign-in to Windows. What it does there:
- It watches one thing: the time and size of the guide's saved file (JartinsLevelingGuide.lua in the game's WTF
  folder), every 45 seconds. The game writes that file at each logout and /reload.
- When the file has changed and stood still for ten seconds, it sends what is new in it. If you said yes to the
  combat numbers, it reads what your combat log got since the last time and sends the numbers from it as well.
- Several /reloads in a row become one or two sends: after each it waits two minutes. If the internet is away, it
  keeps what is to be sent and tries again later.
- In Task Manager it is one "Windows PowerShell", without a window. It uses nearly no processor time.
- It ends when you sign out, or at once when you switch it off: double-click "Automatic sending on or off" and
  answer n.
"Send my data" says whether it is running, when it last looked and what it is waiting for.

If it does not find the game
----------------------------
It asks "Where is World of Warcraft on this PC?". In Battle.net, click the gear beside the Play button, then
"Show in Explorer". Drag the folder that opens into the program's window, or copy its address and paste it
there, and press Enter. The World of Warcraft folder, _forever_ or any folder inside them will do.
On a Mac, let Battle.net show the game in the Finder and drag that folder into the Terminal window. On Linux,
it is the World of Warcraft folder inside drive_c of the folder that Wine, Lutris, Steam or Bottles made.

If you have the game more than once, the program reads the guide's saved file in each and names them all.

What is sent
------------
- Quest givers and turn-in NPCs with their map spots, quest levels and ids, objective spots.
- Flight masters, flight path spots, docks, where zones sit on the continent map.
- Items seen dropping in dungeons (item ids and counts).
- A random six-character install id, so that two reports from one copy are not counted twice.

What is sent from the combat log, only if you say yes to it
-----------------------------------------------------------
Numbers, counted on your PC, for each day and each dungeon or continent:
- For you, and your pet and totems: by spell number and level of the creature, how often it hit, was critical,
  glancing, crushing, missed, dodged, parried, blocked, resisted or absorbed, and the damage: sum, smallest,
  largest. Casts and healing by spell number.
- What hit you: the same numbers by the creature's number and level.
- How many fights there were and how long they took, how long you rested between them, how often you died.
- Your class, your average attack power, spell power and armor, your most health, and your item level.
- The creatures you fought: number, level, health, armor, how many died.
- For the others in your group, one sum for each class: how many players, damage, hits, misses, healing, damage
  taken, deaths. In a small group that can be the sum of one player, but it never says whose.
- The day (no time), the number of the dungeon or continent, the version of this program and the kind of log.
After each send the file "combat-numbers-last-sent.txt" beside the program holds all that was sent, in words and as
it went. (If you let the program keep a copy on this PC, automatic sends write it in that copy's folder.)
The install id of the quest data is not in it.
The log itself is never sent, nor any line of it, nor any name: not yours, not your pet's, not anybody else's.
To have a combat log, type /combatlog in the game; from version 2.27.3 the guide has an option that turns it on by
itself. Logs older than 30 days are left alone.

What is not sent
----------------
- No character names, account names, realm, guild or friends.
- No chat, gear, gold, bags, talents or settings.
- With the quest data: no record of where you have been or when you played. The one time in it is when the game
  last saved the guide's data (your last logout or /reload), so that the newest record counts. (The combat
  numbers name the day and the dungeon or continent.)
- No folder names, and nothing else about your PC: not which system it runs, and not which PowerShell.
The program reads the codes out of the saved file and nothing else from it. To find the game it looks at the
folders around its own, the game's entry in Windows' list of programs, Battle.net's list of its games, a game
that is running, and the usual places on each drive. ("On a Mac" and "On Linux" above say where it looks there.)

Where it goes
-------------
To a Google Form the guide's author owns (you can open it yourself at forms.gle/oQCDgwnpdmfdC45J9 and paste
a /jlg export code by hand instead). The answers are kept in a sheet that anyone who has its address can
read, so count the data as public. The site that hosts the form sees your internet address, as any web
page does; the author does not.

Stopping
--------
- To stop the automatic sending: double-click "Automatic sending on or off" and answer n. That ends it at once
  and takes its shortcut out of your Startup folder. (Deleting the shortcut yourself is not enough: "Send my
  data" makes it again for as long as automatic sending is on.)
- To stop the combat numbers: the same program asks about them next. Answer n. On a Mac and on Linux there is
  no second file for that: start the program with -Setup behind its name, and it asks again. On Linux that is
      sh "Send my data.sh" -Setup
  and on a Mac: open Terminal, type   sh   and a space, drag "Send my data.command" into the window, type a
  space and -Setup, and press Return.
- To stop the guide writing the code at all: /jlg options, Sharing, untick "Keep my data ready for the
  uploader".
- The program keeps a few small files of its own in %LOCALAPPDATA%\JartinsLevelingGuide, and none is sent:
  uploader.txt (your answers, what it last sent, how far it read each combat log, combat numbers that still
  wait to be sent, the game folder if you typed it) and uploader-runs.txt (when it last ran and how that went,
  ten lines at most); while automatic sending runs, uploader.txt.watch; and the folder Uploader, if you let it
  keep a copy of itself there. Switch automatic sending off, then delete them, and the program asks you
  everything again.
  On a Mac the folder is Library/Application Support/JartinsLevelingGuide in your own folder. On Linux it is
  .local/share/JartinsLevelingGuide in your home folder (or in the folder XDG_DATA_HOME names). There only you
  can look into it.
