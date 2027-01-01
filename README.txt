Jartin's Leveling Guide: the uploader, version 1.2.1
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
2. Double-click "Send my data" in this folder.
3. The first time it tells you what it is about to send and asks. Answer y to send.
4. If it finds a combat log, it asks once whether to send numbers from it too. Enter alone is a no.
5. It then asks whether to send by itself after you play. That is up to you.
The window says each time what was found, what was sent, whether automatic sending is running, and what to do next.
It stays open until you press a key.

Windows may warn you before it runs a script that came from the internet: choose "More info", then "Run
anyway". The two programs here are plain text: open "Send my data.cmd" and "upload.ps1" in Notepad to read
exactly what they do.

Automatic sending
-----------------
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
- No folder names, and nothing else about your PC.
The program reads the codes out of the saved file and nothing else from it. To find the game it looks at the
folders around its own, the game's entry in Windows' list of programs, Battle.net's list of its games, a game
that is running, and the usual places on each drive.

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
- To stop the combat numbers: the same program asks about them next. Answer n.
- To stop the guide writing the code at all: /jlg options, Sharing, untick "Keep my data ready for the
  uploader".
- The program keeps a few small files of its own in %LOCALAPPDATA%\JartinsLevelingGuide, and none is sent:
  uploader.txt (your answers, what it last sent, how far it read each combat log, combat numbers that still
  wait to be sent, the game folder if you typed it) and uploader-runs.txt (when it last ran and how that went,
  ten lines at most); while automatic sending runs, uploader.txt.watch; and the folder Uploader, if you let it
  keep a copy of itself there. Switch automatic sending off, then delete them, and the program asks you
  everything again.
