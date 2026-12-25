Jartin's Leveling Guide: the uploader
====================================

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
Unzip this folder anywhere inside the game folder (the one that holds WTF and Interface), for example
World of Warcraft\_forever_\JartinsLevelingGuide-Uploader. If the game is installed in its usual place
(C:\Program Files (x86)\World of Warcraft), the folder can be anywhere, your Desktop included.
Do not put it into the addon's own folder: updating the addon replaces that folder.

How to use it
-------------
1. Play with the guide on, then log out of the game (or type /reload).
2. Double-click "Send my data" in this folder.
3. The first time it tells you what it is about to send and asks. Answer y to send.
4. It then asks whether to do this by itself each time you sign in to Windows. That is up to you.

Windows may warn you before it runs a script that came from the internet. The two programs here are plain
text: open "Send my data.cmd" and "upload.ps1" in Notepad to read exactly what they do.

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
The program reads the codes out of the saved file and nothing else from it.

Where it goes
-------------
To a Google Form the guide's author owns (you can open it yourself at forms.gle/oQCDgwnpdmfdC45J9 and paste
a /jlg export code by hand instead). The answers are kept in a sheet that anyone who has its address can
read, so count the data as public. The site that hosts the form sees your internet address, as any web
page does; the author does not.

Stopping
--------
- To stop the automatic sending: double-click "Automatic sending on or off" and answer n. (It is a shortcut
  in your Startup folder; Task Manager lists it under Startup apps.)
- To stop the guide writing the code at all: /jlg options, Sharing, untick "Keep my data ready for the
  uploader".
- The program keeps one small file of its own, with what it last sent:
  %LOCALAPPDATA%\JartinsLevelingGuide\uploader.txt. Delete it and the program asks you everything again.
