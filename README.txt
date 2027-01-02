Jartin's Leveling Guide: the uploader, version 1.4.2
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

From version 2.28.8 of the guide on, and only after a yes that named them, it also sends the places where you
stood when you saw a creature that walks around: see "The places where you saw a creature that walks around".

You do not have to run it. Data also travels in game, from one copy of the guide to the next (if you said
yes to sharing), and a code carries what your copy heard from others as well as what it saw. So one player
in a guild or a group of friends who runs this program brings in the data of everyone they met.

It runs on Windows, and since version 1.4.0 on a Mac and on Linux. It is the same program on all three.
On a Mac and on Linux it has NOT been tried with the real game yet: see "On a Mac" and "On Linux" below.

The files you start
-------------------
There are two for each system, and each file's name begins with the system it is for:
- Windows:   "Windows - Send my data.cmd"      and   "Windows - Automatic sending on or off.cmd"
- A Mac:     "Mac - Send my data.command"      and   "Mac - Automatic sending on or off.command"
- Linux:     "Linux - Send my data.sh"         and   "Linux - Automatic sending on or off.sh"
Where this text says "Send my data" or "Automatic sending on or off", it means the one for your system. (Windows
may leave out the ".cmd" when it shows the names.) If you had version 1.4.1 or older: see "What is new in version
1.4.2" at the end.

Where to put it
---------------
Unzip it (right-click the zip, Extract All) and put the folder anywhere you like: your Desktop, your
Documents, the game folder, another drive. It finds the game by itself. If it cannot, it asks you for the
folder and remembers it.
Two places are not good: the addon's own folder (Interface\AddOns\JartinsLevelingGuide), because updating the
addon replaces that folder, and a folder for temporary files, because the system empties it.
A network folder works, but automatic sending from there only works while Windows can reach it. The program
offers to keep a copy of itself on this PC for that. (Windows also prints three lines about "UNC paths" when you
start it from a network folder. They do no harm.)
On a Mac, sending by hand works from any folder. Automatic sending cannot start from Desktop, Documents or
Downloads there: see "Automatic sending: what a yes sets up on a Mac".
If you say yes to automatic sending, leave the folder where it is. If you do move it, run "Send my data" once
from the new place: that puts the automatic sending right again.

How to use it
-------------
1. Play with the guide on, then log out of the game (or type /reload).
2. Double-click "Windows - Send my data.cmd" in this folder. (On a Mac and on Linux: see below.)
3. The first time it tells you what it is about to send and asks. Answer y to send.
4. If you said yes to sending with version 1.4.0 or older, and the guide has noted places where you saw a
   creature that walks around, it asks once whether to send those too. Enter alone is a no.
5. If it finds a combat log, it asks once whether to send numbers from it too. Enter alone is a no.
6. It then asks whether to send by itself after you play. That is up to you. (Where the system cannot do
   that, the program says so and does not ask.)
The window says each time what was found, what was sent, whether automatic sending is running, and what to do next.
It stays open until you press a key.
"Windows - Automatic sending on or off.cmd" in this folder asks three of these again, whenever you like: sending by
itself, the combat numbers, and those places.

Windows may warn you before it runs a script that came from the internet: choose "More info", then "Run
anyway". The programs here are plain text: open "Windows - Send my data.cmd" and "upload.ps1" in Notepad to read
exactly what they do.

On a Mac
--------
Not yet tried with the real game. The author has no Mac. So far this was tested with made-up game folders only,
and automatic sending with GitHub's Macs, where nobody signs in and no game is. If you run it, please tell how
it went, good or bad: github.com/Jartin47/JartinsLevelingGuide-Uploader/issues

To start it: double-click "Mac - Send my data.command". A Terminal window opens and the program runs in it.
- The first time, the Mac refuses to open the file, because it came from the internet and Apple does not know
  it. Then open System Settings, go to Privacy & Security, scroll down to the line about
  "Mac - Send my data.command", and click "Open Anyway". After that a double-click works.
- Or use Terminal, which needs none of that: open Terminal, type   sh   and a space, drag
  "Mac - Send my data.command" into the window, and press Return.
- The Mac may ask whether Terminal may look into the folder (Desktop, Documents or Downloads). Say yes: the
  program has to read its own folder.

"Mac - Automatic sending on or off.command" is started in the same way, and the first time the Mac refuses it in
the same way. It asks whether to send by itself after you play, about the combat numbers, and about the places where
you saw a creature that walks around. There is nothing to type but y or n.

The program needs PowerShell 7, which is Microsoft's own and free. See "PowerShell 7 on a Mac and on Linux".

Where it looks for the game: World of Warcraft in /Applications, in the Applications and Games folders of your
own folder and in /Users/Shared, Battle.net's list of its games, a game that is running, and a few folders on
every other disk. Nobody has seen yet where the game really is on a Mac, so these places are a best guess. If
it does not find the game, it asks you for the folder once and remembers it.

On Linux
--------
Not yet tried with the real game. The author has no Linux PC with the game. So far this was tested with made-up
game folders only, and automatic sending with GitHub's Linux machines, where nobody signs in and no game is. If
you run it, please tell how it went, good or bad: github.com/Jartin47/JartinsLevelingGuide-Uploader/issues

To start it: open a terminal in this folder and type
    sh "Linux - Send my data.sh"
(Some file managers also run the file on a double-click, or offer "Run in terminal". Many do not.)

To switch automatic sending, the combat numbers or the places where you saw a creature that walks around on or
off, type
    sh "Linux - Automatic sending on or off.sh"
It asks the three questions again. There is nothing to type but y or n.

The program needs PowerShell 7, which is Microsoft's own and free. See "PowerShell 7 on a Mac and on Linux".

Where it looks for the game: on Linux the game runs inside a folder that Wine, or a program built on Wine, makes
to play a Windows PC. The program looks into the folders of plain Wine (.wine in your home folder, or the one
WINEPREFIX names), Lutris (Games in your home folder), Steam's Proton and Bottles, the last two also as Flatpak.
In each it tries the usual places for the game and Battle.net's list of its games. Nobody has seen yet where the
game really is on Linux, so these places are a best guess. If it does not find the game, it asks you for the
folder once and remembers it. Capital and small letters in folder names do not matter to it.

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
- If an old PowerShell (version 6 or older) is installed under the name "pwsh", the start file finds that one
  and offers nothing. The program then says that it is too old and stops. Install PowerShell 7 or newer in its
  place, or take the old one away: then the start file offers to fetch PowerShell 7 into this folder.
- Automatic sending starts the same PowerShell that was used when you said yes to it. One that the start file
  fetched lies in this folder (the folder "powershell-7.7.1"): leave it there. When that PowerShell is gone or
  was moved, automatic sending starts nothing. The next "Send my data" says so and sets it right.
PowerShell 7 tells Microsoft that it was started, unless it is told not to. The start files tell it not to, and
so does what automatic sending sets up.
On Linux PowerShell needs a few of the system's own libraries (ICU among them). Most systems have them.
On Linux, PowerShell may write this program's text (never your data) into the system's journal when it starts.

Automatic sending
-----------------
Nothing of this is set up before you say yes to "Send new data by itself after you play?". With your yes the
program stays running in the background, from that moment and again from each sign-in. It is set up for you
alone, inside your own folder. It never asks for an administrator or a password, on none of the three systems.
Nothing is ever sent without your yes to sending itself ("Send it?"). If you start "Automatic sending on or
off" before "Send my data" has asked you that, it asks then, and with a no automatic sending stays off.
What it does there:
- It watches one thing: the time and size of the guide's saved file (JartinsLevelingGuide.lua in the game's WTF
  folder), every 45 seconds. The game writes that file at each logout and /reload.
- When the file has changed and stood still for ten seconds, it sends what is new in it. If you said yes to the
  combat numbers, it reads what your combat log got since the last time and sends the numbers from it as well.
  The places where you saw a creature that walks around go only if you said yes to them; it never asks.
  It sends nothing that "Send my data" would not send.
- Several /reloads in a row become one or two sends: after each it waits two minutes. If the internet is away, it
  keeps what is to be sent and tries again later.
- It has no window and uses nearly no processor time. It does take memory for as long as you are signed in. On
  Windows it is one "Windows PowerShell" in Task Manager: about 75 MB in all, of which Windows puts all but some
  10 MB aside while it waits. On a Mac and on Linux it is one "pwsh" (PowerShell 7, a bigger program) in Activity
  Monitor or in the system's list: about 100 to 170 MB.
- It ends when you sign out, or at once when you switch it off: start "Automatic sending on or off" and
  answer n. That also takes away what the yes set up. What that is on each system stands below. (Only while it
  is in the middle of a send, the window tells you to wait a minute and to start it again.)
"Send my data" says whether it is running, when it last looked and what it is waiting for.

Automatic sending: what a yes sets up on Windows
- One shortcut, "Jartins Leveling Guide - send my data", in your Startup folder. (To see that folder: press the
  Windows key and R, type shell:startup and press Enter.) At sign-in it starts "Windows - Send my data.cmd" in
  this folder, which starts the part that stays and closes again.
- Only when this folder is on the network and you say yes to one more question: a copy of the program in
  %LOCALAPPDATA%\JartinsLevelingGuide\Uploader, which the shortcut then starts. The copy is upload.ps1,
  "Windows - Send my data.cmd", "Windows - Automatic sending on or off.cmd", README.txt, LICENSE, and one small
  file, "This is a copy.txt", by which the program knows the copy as its own. If version 1.4.1 or older had put
  its copy there before, the two start files by their old names, "Send my data.cmd" and "Automatic sending on or
  off.cmd", stay in it beside the new ones.
- To switch it off: double-click "Windows - Automatic sending on or off.cmd" and answer n. That ends the part
  that stays at once, takes the shortcut away, and deletes that copy: the files just named (the two old names
  too), "combat-numbers-last-sent.txt" if an automatic send wrote it there, and then the folder Uploader. Nothing
  else is deleted. The program's notes, which lie beside that folder, stay (see "Changing your mind").
  The window says what became of the copy. It stays, or a part of it does, in these cases:
  - The part that stays is still busy when you answer. It ends as soon as it is done, and the copy is
    deleted then. (While a send is going, the window says to wait a minute, and changes nothing.)
  - You started "Automatic sending on or off" inside the copy's own folder. A window cannot delete the folder
    it runs from. Delete it yourself when the window is closed, or answer n once more in this folder.
  - Windows does not let a file go, because another program has it open. Delete the folder yourself, or
    answer n once more.
  - Something lies in the folder that the program did not put there. That stays, and the folder with it.
  - The copy was made by version 1.2.1 or an older one. Those left no "This is a copy.txt", so this version
    cannot tell such a copy from a folder you put there yourself. The window asks: "An older copy of this
    program lies in ... Delete it too?" Only if you type y is it deleted, by the same rule: the files named
    above, and the folder when nothing else is in it. With n, with Enter alone, or if you close the window,
    it stays, and the next n to automatic sending asks again. If Windows did not let a part of it go after
    your y, the next n deletes the rest without asking again. The window does not ask when it was started
    in that very folder. Only a window ever asks: the start at sign-in and the part that stays never do, and
    never delete such a folder.
- If you deleted this folder and did not switch it off first: the part that stays ends within a few minutes, and
  nothing starts at the next sign-in. The shortcut is still there and leads nowhere, and Windows says nothing
  about it. Delete the shortcut from the Startup folder by hand.

Automatic sending: what a yes sets up on a Mac
- One file in your own folder: Library/LaunchAgents/com.github.jartin47.jartinslevelingguide-uploader.plist
  (and the folder LaunchAgents, if your Library had none). It is a "launch agent" of your user alone, and only
  you can read or change it. It tells the Mac to start the part that stays at each sign-in to its desktop: it
  names /bin/sh, upload.ps1 in this folder, and the PowerShell 7 that was used. The Mac is told of the file at
  once, so the part that stays runs from your yes on.
- The Mac may show a notice that "sh" can now run in the background, and it lists it in System Settings, General,
  Login Items. That is this program. If you switch it off there, automatic sending no longer starts.
- Only when this folder is in Desktop, Documents or Downloads, in iCloud Drive or a folder of that kind, or on
  another disk: the Mac keeps programs that run in the background out of those folders, or asks about them again
  and again. So the program asks one more question: whether it may keep a copy of itself in your Library, in
  Library/Application Support/JartinsLevelingGuide/Uploader. The copy is upload.ps1, "Mac - Send my data.command",
  README.txt and LICENSE, and PowerShell 7 as well (about 200 MB) when the start file fetched it into this folder.
  (If an older version's copy was there before, its "Send my data.command" stays in it until you switch off.)
  Automatic sending then runs from that copy. With a no there is no automatic sending from such a folder. Move
  the folder into your own folder (beside Desktop and Documents, not inside them) and it needs no copy.
- With such a copy, automatic sending goes on when you move or delete this folder. Switch it off first.
- If the game itself lies in Desktop, Documents or Downloads or on another disk, the Mac may ask whether "pwsh"
  or "sh" may look into that folder. Say yes: without it the part that stays cannot see the guide's saved file,
  and "Send my data" then tells you that the guide has not saved anything that it can find. If you said no:
  System Settings, Privacy & Security, Files and Folders, and allow it there. Sending by hand still works.
- To switch it off: start "Mac - Automatic sending on or off.command" and answer n. That ends the part that stays
  at once, takes the file in LaunchAgents away (and the folder, when the program made it and nothing else is in
  it), tells the Mac to forget it, and deletes the copy in your Library if there is one.
- If you deleted this folder and did not switch it off first: without a copy, the part that stays ends within a
  few minutes and takes its file in LaunchAgents away itself. If it is not running then, the file does the same
  the next time the Mac starts it, and starts nothing. With a copy in your Library it goes on sending. To end
  that, get the zip again and start "Mac - Automatic sending on or off.command". Or by hand: delete the one file
  in Library/LaunchAgents named above, sign out and in again, and then delete the folder
  Library/Application Support/JartinsLevelingGuide/Uploader.
  (To open your Library: in the Finder, hold the Option key, open the Go menu and choose Library.)
- It takes this folder for deleted only when the folder it lay in is still there and holds something else. When
  that folder is gone too, or is empty, the program cannot tell a deleted folder from a disk that is away, and
  leaves everything as it is: nothing is started, and the file in LaunchAgents stays. If the folder really is
  deleted then, delete that one file by hand.

Automatic sending: what a yes sets up on Linux
- One file in your home folder: .config/systemd/user/jartinslevelingguide-uploader.service (under the folder
  XDG_CONFIG_HOME names, if that is set), and the folders on the way to it when they were not there. It is a
  "systemd user service", and only you can read or change it: it names /bin/sh, upload.ps1 in this folder, and
  the PowerShell 7 that was used.
- One link beside it, default.target.wants/jartinslevelingguide-uploader.service. Your systemd makes it when it
  is told to switch the service on (systemctl --user enable), and it is what starts the service at sign-in.
- The service is started at once, so the part that stays runs from your yes on.
- Nothing is changed outside your home folder, and nothing for other users: no sudo, no service of the system,
  no "linger". So it runs while you are signed in, and ends when you sign out. Signed in any way counts for
  systemd, at a text console or from another computer too. (If "linger" is on for your user already, which
  this program never does, systemd starts it when the computer starts and keeps it after you sign out.)
- It needs systemd with its part for your own programs (systemctl --user), which most desktop systems have.
  Where that is missing, the program says that sending by itself is not possible here, and does not ask.
- A folder name with one of the letters " \ % $ in it cannot be written into such a file. The program says so
  and sets nothing up: move this folder, or give it a plainer name.
- To switch it off: type   sh "Linux - Automatic sending on or off.sh"   and answer n. That ends the part that
  stays at once, has systemd switch the service off, and takes the file and the link away, and the folders the
  program made for them when nothing else is in them.
- If you deleted this folder and did not switch it off first: the part that stays ends within a few minutes and
  takes its file and its link away itself. If it is not running then, the service does the same at the next
  sign-in, and starts nothing. (Folders that were made for the file stay, empty.) By hand it is the one file
  named above: delete it, and nothing starts at the next sign-in.
- If this folder lies on a disk that is not there yet when you sign in (a second disk, or a locked folder that
  you open later): nothing is started at that sign-in, and nothing is taken away. Automatic sending starts again
  at the next sign-in with the disk there, or at once when you start "Send my data". If the disk goes away while
  the part that stays runs, it waits, and goes on when the disk is back.
- How it tells the two apart: it takes this folder for deleted only when the folder it lay in is still there and
  holds something else. When that folder is gone too, or is empty (as the folder is that a disk is hung into
  while the disk is away), it takes the disk for away and leaves everything as it is. So if you delete this
  folder and the folder it lay in is empty afterwards, delete the one file named above by hand.
- What the system has to say about it:   systemctl --user status jartinslevelingguide-uploader.service

On all three: deleting only what starts it (the shortcut, the file in LaunchAgents, the service) is not enough
while this folder is still there. "Send my data" makes it again for as long as automatic sending is on. Use
"Automatic sending on or off".

If it does not find the game
----------------------------
It asks "Where is World of Warcraft on this PC?". In Battle.net, click the gear beside the Play button, then
"Show in Explorer". Drag the folder that opens into the program's window, or copy its address and paste it
there, and press Enter. The World of Warcraft folder, _forever_ or any folder inside them will do.
On a Mac, let Battle.net show the game in the Finder and drag that folder into the Terminal window. On Linux,
it is the World of Warcraft folder inside drive_c of the folder that Wine, Lutris, Steam or Bottles made.

If you have the game more than once, the program reads the guide's saved file in each and names them all.
On a Mac and on Linux that goes for "Send my data" only. The part that stays for automatic sending reads the one
game folder that "Send my data" found first (it is kept in the program's notes), and looks nowhere else for as
long as the guide's saved file is there: it does not search your other disks from the background. So a second
copy of the game on another disk is sent when you start "Send my data", not by itself.

What is sent
------------
- Quest givers and turn-in NPCs with their map spots, quest levels and ids, objective spots.
- Flight masters, flight path spots, docks, where zones sit on the continent map.
- Items seen dropping in dungeons (item ids and counts).
- From version 2.28.5 of the guide on, three more things. The innkeepers you talked to: the innkeeper's name and
  number, the spot, and whether it was a character of the Alliance or of the Horde that talked to them. The spot
  where you picked a quest up, when the game does not say who gives it. And for an objective that is done over
  a whole area up to five spots: the one that was always sent, and up to four more. These three are in the code
  for the guide's author only; the copies of the guide do not pass them on to each other in game.
- From version 2.28.8 of the guide on, and only after a yes that named them: where you stood when a creature
  one of your quests wants was in sight and the guide does not know the way it walks (its name and number, up
  to 24 spots for each, without the time or the order). The next part says all of it.
- A random six-character install id, so that two reports from one copy are not counted twice.

The places where you saw a creature that walks around
-----------------------------------------------------
Some creatures a quest wants walk a long way, and for some of them the guide does not know the way. From its
version 2.28.8 on it notes where you stood when you saw one: the creature's name and number and up to 24 spots
for each, for 40 creatures at most, without the time or the order. The guide's author works out the creature's
way from that, so that the arrow can lead along it. They are yours alone: the copies of the guide never pass
them on to each other in game.
These spots say where you have been. So the program sends them only after a yes that named them:
- If you use this program for the first time, its one question "Send it?" is for the quest data and for these
  places. What it says before the question names both, and your yes is a yes to both. To send everything but
  the places: answer n. Start "Automatic sending on or off", answer n to its first question (sending by
  itself) and n to the places. Then start "Send my data" again and answer y: it says that the places are not
  sent. After that you can switch automatic sending on.
- If you said yes to sending with version 1.4.0 or older, that yes was given to "no record of where you have
  been", so it does not count for the places. The program asks once more, "Send these places where you stood
  too?", the first time it finds such spots. Enter alone is a no. Before a y none is sent. Automatic sending
  never asks, and sends none before that y.
- With a no everything else is sent as before, and "Send my data" does not ask again.
- To change your mind, either way: start "Automatic sending on or off". Its last question is this one. After
  a no none is sent any more; what was sent before stays sent. After a yes they go with the next send.
They travel as the quest data does: as codes of their own, two at most, to the same form and under the same
install id. Versions 1.4.0 and older of this program never send them.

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
it went. (If you let the program keep a copy of itself, automatic sends write it in that copy's folder.)
The install id of the quest data is not in it.
The log itself is never sent, nor any line of it, nor any name: not yours, not your pet's, not anybody else's.
To have a combat log, type /combatlog in the game; from version 2.27.3 the guide has an option that turns it on by
itself. Logs older than 30 days are left alone.

What is not sent
----------------
- No character names, account names, realm, guild or friends.
- No chat, gear, gold, bags, talents or settings.
- With the quest data: no record of where you have been or when you played, but for the places named above,
  and those only after a yes that named them. The one time in it is when the game last saved the guide's data
  (your last logout or /reload), so that the newest record counts. (The combat numbers name the day and the
  dungeon or continent.)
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

Changing your mind
------------------
- To stop the automatic sending: start "Automatic sending on or off" and answer n. (Windows: double-click
  "Windows - Automatic sending on or off.cmd". A Mac: "Mac - Automatic sending on or off.command". Linux:
  sh "Linux - Automatic sending on or off.sh"   in a terminal.)
  That ends it at once and takes away what was set up for it: see "Automatic sending" above for each system.
- To stop the combat numbers: the same program asks about them next. Answer n.
- To stop the places where you saw a creature that walks around, or to allow them after a no: the same program
  asks about them last. Answer n or y.
- To stop the guide writing the code at all: /jlg options, Sharing, untick "Keep my data ready for the
  uploader".
- The program keeps a few small files of its own in %LOCALAPPDATA%\JartinsLevelingGuide, and none is sent:
  uploader.txt (your answers, what it last sent, how far it read each combat log, combat numbers that still
  wait to be sent, the game folder if you typed it) and uploader-runs.txt (when it last ran and how that went,
  ten lines at most); while automatic sending runs, uploader.txt.watch; and, while automatic sending is on, the
  folder Uploader, if you let it keep a copy of itself there (switching off deletes that folder). Switch
  automatic sending off, then delete them, and the program asks you everything again.
  On a Mac the folder is Library/Application Support/JartinsLevelingGuide in your own folder. On Linux it is
  .local/share/JartinsLevelingGuide in your home folder (or in the folder XDG_DATA_HOME names). There only you
  can look into it. On those two uploader.txt also holds the game folder the program found, so that the part
  that stays finds the same one, and the folders that were made for automatic sending, so that they can be
  taken away again. While automatic sending runs there is one more empty file beside uploader.txt.watch:
  uploader.txt.watch.one. Switching it off takes both away. If you delete uploader.txt there while automatic
  sending is on, the part that stays ends by itself within a few minutes, and takes away what starts it.

What is new in version 1.4.2
----------------------------
- The six files you start have new names, with the system first, so that you see at once which ones are for you:
  see "The files you start". What the program sends is the same as in version 1.4.1.
- If you had an older version and automatic sending is on: start the new "Send my data" once yourself. It looks
  whether automatic sending starts the right files, and puts it right if not. (If it asks whether to keep a copy
  on this PC or in your Library, where an older version is now: answer y, and the copy is the new version too.)
- If you unzipped this version over the old folder, the files with the old names are still there, beside the new
  ones, and they still work. The new "Send my data" names them and asks once whether to delete them. Only if you
  type y are they deleted; Enter alone is a no. The old files are "Send my data" and "Automatic sending on or
  off", each as .cmd, .command and .sh. Only a file that is just as an older version brought it is deleted:
  one that was changed stays.
- If you said no, they stay, and you are not asked about that folder again. You may delete them yourself whenever
  you like. But do not delete them before you have started the new "Send my data" once: until then a Windows
  shortcut for automatic sending still leads to the old name.

What is new in version 1.4.1
----------------------------
- From version 2.28.8 of the guide on, the program can send the places where you stood when you saw a creature
  that walks around, after a yes that named them: see "The places where you saw a creature that walks around".
  If you said yes to sending with an older version, it asks you once about them alone.
- "Automatic sending on or off" asks about those places as its last question.
- The part "Stopping" of this file is now called "Changing your mind". A line under "Automatic sending" pointed
  to it by that name in version 1.4.0 already, and so led nowhere.
- New in this file: the line about the system's journal on Linux, under "PowerShell 7 on a Mac and on Linux".
- Nothing else has changed in what is sent or what is asked.
