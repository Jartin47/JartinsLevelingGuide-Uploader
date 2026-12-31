Jartin's Leveling Guide: the uploader, version 1.1.0
====================================================

What this is
------------
The guide records what it sees while you quest: who gives each quest, who takes it, where the objectives
are, where the flight masters stand, what drops in dungeons. That is how its routes get corrected.

An addon cannot reach the internet. So when the game saves (logout, /reload or exit) the guide leaves a
"data code" in its saved file, and the small program in this folder sends that code to the guide's author.
It is the same code that /jlg export shows in game.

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
If you say yes to automatic sending, leave the folder where it is. If you do move it, run "Send my data" once
from the new place: that puts the automatic sending right again.

How to use it
-------------
1. Play with the guide on, then log out of the game (or type /reload).
2. Double-click "Send my data" in this folder.
3. The first time it tells you what it is about to send and asks. Answer y to send.
4. It then asks whether to do this by itself each time you sign in to Windows. That is up to you.
The window says each time what was found, what was sent and what to do next. It stays open until you press a key.

Windows may warn you before it runs a script that came from the internet: choose "More info", then "Run
anyway". The two programs here are plain text: open "Send my data.cmd" and "upload.ps1" in Notepad to read
exactly what they do.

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

What is not sent
----------------
- No character names, account names, realm, guild or friends.
- No chat, gear, gold, bags, talents or settings.
- No record of where you have been or when you played.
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
- To stop the automatic sending: double-click "Automatic sending on or off" and answer n. (It is a shortcut
  in your Startup folder; Task Manager lists it under Startup apps. Deleting the shortcut is not enough:
  "Send my data" makes it again for as long as automatic sending is on.)
- To stop the guide writing the code at all: /jlg options, Sharing, untick "Keep my data ready for the
  uploader".
- The program keeps two small files of its own in %LOCALAPPDATA%\JartinsLevelingGuide, and neither is sent:
  uploader.txt (your answers, what it last sent, the game folder if you typed it) and uploader-runs.txt
  (when it last ran and how that went, ten lines at most). Delete them and the program asks you everything
  again.
