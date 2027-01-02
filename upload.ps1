# Jartin's Leveling Guide: send my data.
#
# The guide is a World of Warcraft addon, and an addon cannot reach the internet. When the game saves (logout,
# /reload or exit) the guide leaves one or more "data codes" in its saved file: the same text that /jlg export
# shows in game. This script posts those codes to the guide's author, who uses them to correct the guide.
#
# What a code holds: quest givers, turn-in NPCs, quest levels, objective spots, flight masters, flight path
# spots, docks, zone map placement and items seen dropping in dungeons. Yours, and what other copies of the
# guide passed to yours in game, each under a random install id.
# What it does not hold: character names, account names, chat, gear, gold, passwords or where you have been.
#
# With a yes that names them, from the guide's version 2.28.8 on, it also sends the places: where the player stood
# when a creature one of their quests wants was in sight and the guide does not know the way it walks (its name and
# number, up to 24 spots for each, without the time or the order). They are the player's own and say where the
# player has been, so a yes that was given before they were named is never taken for them. The guide leaves them as
# codes of their own, in a field of its own in its saved file: see "the places" below.
#
# With a yes of its own it also sends numbers from the game's combat log: damage, hits, misses, by spell and creature.
# No names, and never a line of the log. What exactly: see "the combat log: numbers only" below, and the file
# "combat-numbers-last-sent.txt" that is written beside this script after each send.
#
# With another yes it stays running in the background from sign-in on, watches the guide's saved file and sends
# when the game has written it (at each logout and /reload): see "the part that stays running" below. What starts
# it at sign-in is the player's own and needs no administrator: on Windows a shortcut in the Startup folder, on a
# Mac one file in Library/LaunchAgents of the player's own folder, on Linux one systemd user service. "Automatic
# sending on or off" in this folder ends it and takes that away again.
#
# What this script does: it finds the game folder, looks in the guide's saved file for those codes and for
# nothing else, sends them, and remembers what it sent so the same data is not sent twice. It changes no game
# file and needs no administrator rights. Run it with "Windows - Send my data.cmd" in this folder on Windows, with
# "Mac - Send my data.command" on a Mac and with "Linux - Send my data.sh" on Linux.
#
# It is one script for the three systems. On Windows it runs in Windows PowerShell 5.1, which is a part of
# Windows. On a Mac and on Linux it runs in PowerShell 7, which the two start files find or, after a yes, fetch.
# So nothing in here may be written in a way that only one of the two PowerShells reads.
#
# How it finds the game: it reads the names of folders in a few places (the folders above this one, the folder
# you typed last time, the game's entry in Windows' list of programs, Battle.net's list of its games, a game
# that is running, and the usual places on each drive; on a Mac the Applications folders and the other disks;
# on Linux the folders that Wine, Lutris, Steam and Bottles make). None of that is ever sent.
param(
  [switch]$Auto,            # started by the Startup shortcut: asks nothing, leaves the sending to the one that stays
  [switch]$Setup,           # only ask what may be sent by itself
  [switch]$Watch,           # the one that stays running and starts the sends
  [switch]$Watched,         # one send started by it
  [string]$Wow = '',        # the game folder; when given, it is the only place looked in
  [string]$Endpoint = '',   # for the tests: another address to post to
  [string]$Field = '',      # for the tests: the form field's name
  [string]$State = '',      # the "what was sent" file: on a Mac and on Linux the part that stays is told it; the tests name another
  [string]$StartupDir = '', # for the tests: another folder for the Startup shortcut
  [string]$Answer = '',     # for the tests: the answers to the questions, a letter each (y or n)
  [string]$Look = '',       # for the tests: a folder that plays this PC; nothing outside it is looked at
  [string]$System = '',     # for the tests: 'Mac' or 'Linux', the system the made-up PC of -Look is; it does nothing without -Look
  [string]$Typed = '',      # for the tests: the folders typed when asked, with | between them
  [int]$Wait = 15,          # for the tests: seconds between two looks for the internet
  [string]$Pace = ''        # for the tests: the five times of the background part; without it a test gets none
)

$Version = '1.4.2'

# ---------------------------------------------------------------- which system this is
# The one place that tells the systems apart. Windows PowerShell 5.1 runs on Windows only and has no $IsMacOS or
# $IsLinux, so they are asked for by name: where there is none, that gives nothing and is no error.
#   $Real  the system this really runs on: its file system, its programs.
#   $OS    the system whose rules are followed: where the game and this program's notes are, which words the player
#          reads, what is offered. It is $Real, except in a test whose made-up PC (-Look) is a Mac or runs Linux.
$Real = 'Windows'
if ($PSVersionTable.PSEdition -eq 'Core' -and -not (Get-Variable -Name 'IsWindows' -ValueOnly -ErrorAction SilentlyContinue)) {
  $Real = 'Linux'
  if (Get-Variable -Name 'IsMacOS' -ValueOnly -ErrorAction SilentlyContinue) { $Real = 'Mac' }
}
$OS = $Real
if ($Look -ne '' -and ($System -ceq 'Mac' -or $System -ceq 'Linux')) { $OS = $System }
$OnWindows = ($Real -eq 'Windows')
$ThisPC = @{ Windows = 'this PC'; Mac = 'this Mac'; Linux = 'this computer' }[$OS]
$Says = @{ Windows = 'Windows says: '; Mac = 'The Mac says: '; Linux = 'The system says: ' }[$OS]
$SignIn = @{ Windows = 'sign-in to Windows'; Mac = 'sign-in to this Mac'; Linux = 'sign-in' }[$OS]

# Where the codes go: the "formResponse" address of the author's form, and the name of the field that takes
# the code (the form's one question). Players can open the same form at forms.gle/oQCDgwnpdmfdC45J9 and paste
# a code by hand. With either line empty the script says so and sends nothing.
$FormUrl = 'https://docs.google.com/forms/d/e/1FAIpQLScUpTM01bRtffhjrr9LjjsJfKjZIhzIXkP4nbNSyZgP-FG3-Q/formResponse'
$FormField = 'entry.659937563'

$MaxCode = 32000          # the guide makes codes of 30,000 characters at most: the form refuses an answer past about 32,700
$MaxParts = 100
$MaxPlaces = 2            # ... and of the places it makes two codes at most (see "the places")
$LookEvery = 45           # the background part: seconds between two looks at the saved file's time and size,
$StepEvery = 5            #   ... while it waits for the game to finish writing,
$StillFor = 10            #   ... the file has to stand still before it is read,
$AutoEvery = 120          #   ... after a send before the next automatic one,
$RetryEvery = 120         #   ... after a send that failed (then twice that, and so on, an hour at most)
if ($Pace -match '^\d+,\d+,\d+,\d+,\d+$') { $LookEvery, $StepEvery, $StillFor, $AutoEvery, $RetryEvery = [int[]]$Pace.Split(',') }
$KeepRuns = 10            # how many runs are remembered, a line each
$ShortcutName = 'Jartins Leveling Guide - send my data.lnk'
# The two files the player starts, by system: the one that sends, and the one that switches automatic sending on or off.
$LauncherName = @{ Windows = 'Windows - Send my data.cmd'; Mac = 'Mac - Send my data.command'; Linux = 'Linux - Send my data.sh' }[$OS]
$SwitchName = @{ Windows = 'Windows - Automatic sending on or off.cmd'; Mac = 'Mac - Automatic sending on or off.command'; Linux = 'Linux - Automatic sending on or off.sh' }[$OS]
# Windows: what the two were called up to version 1.4.1. A Startup shortcut that such a version made leads to the
# first of them, and a copy on this PC that it made holds both.
$OldLauncher = 'Send my data.cmd'
$OldSwitch = 'Automatic sending on or off.cmd'
# All six start files by their old names, with the SHA-256 fingerprint each had in the versions named behind it.
# These are all the versions that were released with those names, and a file whose fingerprint is not here is never
# deleted (see Ask-OldFiles). tests/uploader_tests.py works the list out again from this repository's history.
$OldFiles = [ordered]@{
  'Send my data.cmd' = @(
    '79bdd3069d7f9ec4d6f728f7f2a83da7061ed824c412fea9ffaa6fa5f8f8945e',   # 1.0
    'f4729aca6fce36841a807efb07d80bc0531851f67fa86c13c402c264876476dc')   # 1.1.0, 1.2.0, 1.2.1, 1.4.0, 1.4.1
  'Automatic sending on or off.cmd' = @(
    'cab5c2a30deb9a7ba3e6e378d1135eba1f2f313e068e02458d09e492fcefb172',   # 1.0
    '643cd07c81c973504e9ed7ceac412526844d293bb7154af5b884da4bebfa92ed',   # 1.1.0
    '83fb70c8fb405c17b207d88647a12bb92f403bcddec357bdd03cdb8fe46aa6a5')   # 1.2.0, 1.2.1, 1.4.0, 1.4.1
  'Send my data.command' = @(
    '77c72c9ea970bb528095b2741d166a3800fa13c9da5c7e3914c78aa67ddb3b09')   # 1.4.0, 1.4.1
  'Automatic sending on or off.command' = @(
    '39c6d67ac3fcb1b43709d7cfa59f0ee4b9247bdd4551096345c16bec5ce83077')   # 1.4.0, 1.4.1
  'Send my data.sh' = @(
    '77c72c9ea970bb528095b2741d166a3800fa13c9da5c7e3914c78aa67ddb3b09')   # 1.4.0, 1.4.1
  'Automatic sending on or off.sh' = @(
    '39c6d67ac3fcb1b43709d7cfa59f0ee4b9247bdd4551096345c16bec5ce83077')   # 1.4.0, 1.4.1
}
# What starts the part that stays at sign-in on a Mac and on Linux: the name launchd knows it by on a Mac (its file
# in Library/LaunchAgents is named so too), and the name of the systemd user service on Linux.
$AgentName = 'com.github.jartin47.jartinslevelingguide-uploader'
$UnitName = 'jartinslevelingguide-uploader.service'
# What those two run: one line for /bin/sh. It starts PowerShell with this script and -Watch, in the shell's own
# place. When the script was deleted or moved away (the folder went without automatic sending being switched off),
# it takes away the file that started it instead: so what was set up ends by itself. It takes the script for
# deleted when its folder is there without it, or when the folder that one lay in is there and holds something.
# When that folder is not there either, or is empty, the disk is away rather than the program (a second disk or a
# locked folder that comes after sign-in, or the empty folder such a disk is hung into): then nothing is started
# and nothing is taken away, and the next sign-in, or the next run by hand, starts it. (When only PowerShell is
# gone, nothing is started and nothing is taken away either: the next run by hand sets it right.) Its words, in
# this order: the script, PowerShell, the file that starts it, on Linux the link that switches that file on (on a
# Mac the file once more), and then what the part that stays is told. Program-Deleted below asks the same as the
# line's end, for the part that stays.
$EntryLine = 'f=$1; p=$2; a=$3; b=$4; shift 4; if [ -f "$f" ]; then POWERSHELL_TELEMETRY_OPTOUT=1; POWERSHELL_UPDATECHECK=Off; export POWERSHELL_TELEMETRY_OPTOUT POWERSHELL_UPDATECHECK; exec "$p" -NoProfile -File "$f" -Watch "$@"; fi; d=$(dirname "$f"); if [ -d "$d" ] || [ -n "$(ls -A "$(dirname "$d")" 2>/dev/null)" ]; then rm -f "$a" "$b"; fi'
$NumbersName = 'combat-numbers-last-sent.txt'
$NoLog = 'No combat log was found for the numbers. To make one, type /combatlog in the game (from version 2.27.3 the guide has an option for it).'
$ShellName = 'Windows PowerShell'
if ($PSVersionTable.PSEdition -eq 'Core') { $ShellName = 'PowerShell 7 (pwsh)' }   # only when somebody started this script in it
$NetworkNote = 'Automatic sending works only while the network folder this program lies on can be reached; better copy the folder onto this PC.'
# Windows: the file this program puts into a copy it makes of itself (see Copy-Program). By it the copy is known as
# the program's own, and only such a copy is ever taken away again.
$CopyMark = 'This is a copy.txt'
$epoch = New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)
$English = [System.Globalization.CultureInfo]::InvariantCulture
$script:Answers = $Answer
$script:TypedLeft = @($Typed.Split('|'))
$script:Why = ''          # why the last thing failed, for the window
$script:WhyKept = ''      # the same without details, for the list of runs
$script:Games = @()       # the game folders found: a table each, with "path" and "how"
$script:Lock = $null
$script:Base = $PSScriptRoot   # the folder automatic sending starts from
$script:Uid = $null       # a Mac: the number launchd knows this user by, once it was asked for
$script:Missing = $null   # why automatic sending cannot be set up on this system, once it was looked at
$script:Said = ''         # what the system's tool that was run last wrote
$script:CopyWhy = ''      # why the part that stays was ended in this run, when this run ended it
$script:CopySaid = ''     # Windows: what became of the copy on this PC when automatic sending was switched off (see Tell-Copy)
$script:CopyLater = $false   # Windows: that copy is left for later, since the part that stays was still busy (see End-Copy)
$script:Kept = $true      # whether the state file could be written
$script:NoAnswer = $false # whether the last question got no answer at all
$script:AskedFirst = $false   # -Setup: whether this window has asked the one question without whose yes nothing is sent
if ($Watch -or $Watched) { $Auto = $true }

function Say([string]$text) { if (-not $Auto) { Write-Host $text } }

# A question, y or n. $enter: what Enter alone means ('y', 'n', or nothing: it is asked again).
function Ask([string]$question, [string]$enter = '') {
  $script:NoAnswer = $false
  $hint = ' (y/n)'
  if ($enter -ne '') { $hint = ' (y/n, Enter alone is ' + @{ y = 'yes'; n = 'no' }[$enter] + ')' }
  for ($try = 0; $try -lt 3; $try++) {
    if ($script:Answers.Length -gt 0) {
      $a = $script:Answers.Substring(0, 1)
      $script:Answers = $script:Answers.Substring(1)
    } elseif ($Answer -ne '') {
      $script:NoAnswer = $true
      return $false   # a test that gave too few answers: never wait at a prompt
    } else {
      $a = Read-Host ($question + $hint)
      if ($null -eq $a) { $script:NoAnswer = $true; return $false }   # the window's input is closed
    }
    if ($a -match '^\s*[yY]') { return $true }
    if ($a -match '^\s*[nN]') { return $false }
    if ($enter -ne '' -and $a.Trim() -eq '') { return $enter -eq 'y' }
  }
  return $false
}

function Get-Now {   # seconds since 1970. In a test the made-up PC's clock may go ahead or back.
  $t = [Math]::Floor(([DateTime]::UtcNow - $epoch).TotalSeconds)
  if ($Look -ne '' -and [System.IO.File]::Exists((Join $Look 'clock.txt'))) { try { $t += [int][System.IO.File]::ReadAllText((Join $Look 'clock.txt'), $Utf8) } catch { } }
  return [int]$t
}

# ---------------------------------------------------------------- what is kept between runs
function Read-State([string]$path) {
  $s = @{}
  if ([System.IO.File]::Exists($path)) {
    try {
      foreach ($line in ((Read-Shared $path) -split '\r?\n')) {
        $i = $line.IndexOf('=')
        if ($i -gt 0) { $s[$line.Substring(0, $i)] = $line.Substring($i + 1) }
      }
    } catch { }
  }
  return $s
}

function Write-State([string]$path, $s) {
  try {
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($path)) | Out-Null
    $lines = @()
    foreach ($k in ($s.Keys | Sort-Object)) { $lines += ($k + '=' + $s[$k]) }
    # written beside it and then put in its place, so that nobody ever reads half of it
    [System.IO.File]::WriteAllLines($path + '.new', [string[]]$lines, $Utf8)
    for ($try = 0; ; $try++) {
      try {
        if ([System.IO.File]::Exists($path)) { [System.IO.File]::Replace($path + '.new', $path, [NullString]::Value) } else { [System.IO.File]::Move($path + '.new', $path) }
        break
      } catch { if ($try -ge 10) { throw }; Start-Sleep -Milliseconds 100 }
    }
    $script:Kept = $true
  } catch {
    $script:Kept = $false
    Say ('Could not remember what was sent (' + $_.Exception.Message + '). The same data may be sent again next time.')
  }
}

function Read-Runs {
  try { return @([System.IO.File]::ReadAllLines($runsPath, $Utf8) | Where-Object { $_ -ne '' }) } catch { return @() }
}

# One line about this run: the time, who started it, how it went. No names, no folders, no data.
function Note-Run([string]$word, [string]$text) {
  if ($Watched -and ($word -eq 'nothing new' -or $word -eq 'waited')) { return }   # it looks often: only what happened is noted
  try {
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($runsPath)) | Out-Null
    $who = 'by hand'
    if ($Auto) { $who = 'by itself' }
    $line = [DateTime]::Now.ToString('yyyy-MM-dd HH:mm', $English) + ' | ' + $who + ' | ' + $word + ' | ' + $text
    $lines = @(Read-Runs)
    # the same failure again and again is one line, with the newest time
    if ($Watched -and $lines.Count -gt 0 -and $lines[-1].EndsWith($line.Substring(16)) -and $word -eq 'FAILED') { $lines = @($lines | Select-Object -SkipLast 1) }
    $lines = @($lines + $line | Select-Object -Last $KeepRuns)
    [System.IO.File]::WriteAllLines($runsPath, [string[]]$lines, $Utf8)
  } catch { }
}

# The end of every run: notes it, and keeps the window open when upload.ps1 was started without its launcher.
# (On Windows, that is: there such a window closes by itself. On a Mac and on Linux it is a terminal, which stays.)
function Finish([int]$code, [string]$word, [string]$text) {
  if ($word -ne '') { Note-Run $word $text }
  if ($script:Lock) { $script:Lock.Close() }
  # Windows: a copy of this program that a no to automatic sending left for later, because the part that stays was
  # still busy. That part deletes it at its own end, but not while a run is going. So when it has ended by now,
  # the copy goes here. This comes after this run has let go of its lock: from then on that part sees no run
  # going, and does it itself. It is looked for twice, for a part that looked for a run just before the lock went
  # and is ending now.
  if ($script:CopyLater) { try { foreach ($i in 1, 2) { if (-not (Read-Watch)) { Remove-Copy $false; break }; Start-Sleep -Milliseconds 500 } } catch { } }
  if ($OS -eq 'Windows' -and -not $Auto -and -not $env:JLG_LAUNCHER -and $Answer -eq '' -and -not [Console]::IsInputRedirected) {
    Write-Host ''
    Read-Host 'Press Enter to close this window' | Out-Null
  }
  exit $code
}

function When([double]$seconds) {
  $t = $epoch.AddSeconds($seconds).ToLocalTime()
  return $t.ToString('d MMM yyyy, HH:mm', $English)
}

# ---------------------------------------------------------------- finding the game
function Join([string]$a, [string]$b) { try { return [System.IO.Path]::Combine($a, $b) } catch { return '' } }

# A folder's name without the stroke at its end; the top of a drive, or of everything, keeps it.
function Trim-Dir([string]$path) {
  if ($OnWindows) {
    $path = $path.TrimEnd('\')
    if ($path -match '^[A-Za-z]:$') { $path += '\' }
    return $path
  }
  $path = $path.TrimEnd('/')
  if ($path -eq '') { return '/' }
  return $path
}

# Linux tells capital letters from small ones in the names of folders and files; Windows does not, and a Mac
# mostly does not.
function Same-Path([string]$a, [string]$b) {
  if ($Real -eq 'Linux') { return $a -ceq $b }
  return $a -ieq $b
}

function Inside([string]$path, [string]$top) {   # is the folder $path the folder $top, or somewhere in it?
  if (Same-Path $path $top) { return $true }
  $top = $top.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
  return $path.Length -gt $top.Length -and (Same-Path $path.Substring(0, $top.Length) $top)
}

# The folder or file named $name in the folder $dir, whatever capital and small letters its name is written
# with there: the game inside Wine does not care about them, Linux does. (On Windows every way of writing it
# leads to the same one, so nothing is looked up.)
function Find-Part([string]$dir, [string]$name) {
  if ($dir -eq '') { return '' }
  $p = Join $dir $name
  if ($OnWindows -or $p -eq '' -or [System.IO.Directory]::Exists($p) -or [System.IO.File]::Exists($p)) { return $p }
  try {
    foreach ($e in [System.IO.Directory]::GetFileSystemEntries($dir)) {
      if ([System.IO.Path]::GetFileName($e) -ieq $name) { return $e }
    }
  } catch { }
  return $p
}

function Find-Parts([string]$dir, [string[]]$names) {
  foreach ($n in $names) { $dir = Find-Part $dir $n }
  return $dir
}

# The folders in a folder. Off Windows they come in no order at all, so they are put into one: the same PC
# then gives the same answer every time.
function Dirs-In([string]$dir, [string]$like = '*') {
  $d = [System.IO.Directory]::GetDirectories($dir, $like)
  if (-not $OnWindows) { [Array]::Sort($d, [System.StringComparer]::Ordinal) }
  return , $d
}

# The files in a folder whose names fit. (Off Windows the system's own search tells capital letters from small.)
function Files-In([string]$dir, [string]$like) {
  if ($OnWindows) { return , [System.IO.Directory]::GetFiles($dir, $like) }
  $f = @([System.IO.Directory]::GetFiles($dir) | Where-Object { [System.IO.Path]::GetFileName($_) -like $like })
  [Array]::Sort($f, [System.StringComparer]::Ordinal)
  return , $f
}

# Where a folder really is, when its name is only a signpost to it (a "symbolic link"). PowerShell 7.2 and later
# can tell; where it cannot, the name itself is the answer.
function Real-Dir([string]$path) {
  try { $t = [System.IO.Directory]::ResolveLinkTarget($path, $true); if ($t) { return $t.FullName } } catch { }
  return $path
}

# On a Mac and on Linux: a folder named from the top, such as /Applications. (In a test the made-up PC's top is
# the folder -Look names, and its home folder is "home" in there: so a test never leaves that folder.)
function Rooted([string]$path) {
  if ($Look -eq '') { return $path }
  return (Join $Look $path.TrimStart('/'))
}

# A folder the system's own settings name (WINEPREFIX, XDG_DATA_HOME), '' when it names none. It has to be a whole
# folder name, and in a test it has to lie inside the made-up PC.
function Own-Env([string]$name) {
  $v = [string][Environment]::GetEnvironmentVariable($name)
  try {
    if ($v -eq '' -or -not [System.IO.Path]::IsPathRooted($v)) { return '' }
    if ($Look -ne '' -and -not (Inside ([System.IO.Path]::GetFullPath($v)) $Look)) { return '' }
  } catch { return '' }
  return $v
}

function Add-Game([string]$path, [string]$how) {
  if (-not [System.IO.Directory]::Exists((Find-Parts $path 'WTF', 'Account'))) { return }
  foreach ($g in $script:Games) { if (Same-Path $g.path $path) { return } }
  $script:Games += @{ path = $path; how = $how }
}

# The game folders (those that hold WTF\Account) at a folder, in every folder above it, and in a "World of
# Warcraft" folder right beside any of these. The game keeps each of its versions in a folder of its own, such
# as _forever_, inside the World of Warcraft folder.
function Add-GamesNear([string]$path, [string]$how) {
  try { $at = Trim-Dir ([System.IO.Path]::GetFullPath($path)) } catch { return }
  if ($Look -ne '' -and -not (Inside $at $Look)) { return }   # a test never looks at a folder outside its made-up PC
  for ($i = 0; $i -lt 40 -and $at; $i++) {
    foreach ($root in @($at, (Find-Part $at 'World of Warcraft'))) {
      Add-Game $root $how
      try { $inside = Dirs-In $root '_*_' } catch { $inside = @() }
      foreach ($d in $inside) { Add-Game $d $how }
    }
    if ($Look -ne '' -and (Same-Path $at $Look)) { break }
    $at = [System.IO.Path]::GetDirectoryName($at)
  }
}

function Lines-Of([string]$path) { try { return @([System.IO.File]::ReadAllLines($path, $Utf8)) } catch { return @() } }

# The folders Windows has on record for the game: what its installer wrote, and Windows' list of programs.
function Folders-FromWindows {
  if ($Look -ne '') { return Lines-Of (Join $Look 'windows.txt') }
  $out = @()
  foreach ($soft in 'HKLM:\SOFTWARE\WOW6432Node', 'HKLM:\SOFTWARE', 'HKCU:\SOFTWARE') {
    $keys = @(Get-Item -LiteralPath ($soft + '\Blizzard Entertainment\World of Warcraft') -ErrorAction SilentlyContinue)
    $keys += @(Get-ChildItem -LiteralPath ($soft + '\Blizzard Entertainment\World of Warcraft') -ErrorAction SilentlyContinue)
    foreach ($k in $keys) { if ($k) { $out += [string]$k.GetValue('InstallPath') } }
    $keys = @(Get-ChildItem -Path ($soft + '\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft*') -ErrorAction SilentlyContinue)
    $keys += @(Get-Item -Path ($soft + '\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft*') -ErrorAction SilentlyContinue)
    foreach ($k in $keys) { if ($k) { $out += [string]$k.GetValue('InstallLocation') } }
  }
  return @($out | Where-Object { $_ })
}

# The folders in Battle.net's own list of its games. It is no text file, but the folders stand in it as text.
# Windows: the list is in ProgramData. A Mac: in /Users/Shared. Linux: inside each of Wine's folders, see below.
function Folders-FromBattleNet {
  if ($OS -eq 'Linux') { return Folders-FromBattleNetInWine }
  if ($OS -eq 'Mac') {
    $list = Rooted '/Users/Shared/Battle.net/Agent/product.db'
    $named = '/[^\x00-\x1f"<>|?*:\uFFFD]+'
  } else {
    $list = Join $env:ProgramData 'Battle.net\Agent\product.db'
    if ($Look -ne '') { $list = Join $Look 'product.db' }
    $named = '[A-Za-z]:[\\/][^\x00-\x1f"<>|?*:]+'
  }
  try {
    if (-not [System.IO.File]::Exists($list)) { return @() }
    $text = Read-Shared $list
    $found = @([regex]::Matches($text, $named) | ForEach-Object { $_.Value } | Select-Object -Unique)
    if ($OS -eq 'Mac') { $found = @($found | ForEach-Object { Rooted $_ }) }
    return $found
  } catch { return @() }
}

# Where a game that is running was started from. On Linux this is left out: there the game runs inside Wine, and
# the program that the system shows is Wine's own, whose place says nothing about the game's.
function Folders-FromRunningGame {
  if ($OS -eq 'Linux') { return @() }
  if ($Look -ne '') {
    $lines = Lines-Of (Join $Look 'running.txt')
    if ($OS -eq 'Mac') { $lines = @($lines | Where-Object { $_ } | ForEach-Object { Rooted $_ }) }
    return $lines
  }
  $names = @('Wow*')
  if ($OS -eq 'Mac') { $names = @('World of Warcraf*', 'Wow*') }   # a Mac may cut a program's name short
  return @(Get-Process -Name $names -ErrorAction SilentlyContinue | ForEach-Object { try { $_.Path } catch { } } | Where-Object { $_ })
}

# The usual places on every fixed drive. Only these folders are tried; no drive is searched.
function Folders-Usual {
  if ($OS -eq 'Mac') { return Folders-UsualOnMac }
  if ($OS -eq 'Linux') { return Folders-UsualInWine }
  $drives = @()
  if ($Look -ne '') {
    try { $drives = @([System.IO.Directory]::GetDirectories((Join $Look 'drives'))) } catch { }
  } else {
    foreach ($d in [System.IO.DriveInfo]::GetDrives()) {
      if ($d.DriveType -eq [System.IO.DriveType]::Fixed -and $d.IsReady) { $drives += $d.Name }
    }
  }
  $out = @()
  foreach ($d in $drives) {
    foreach ($p in '', 'Program Files (x86)', 'Program Files', 'Games', 'Game', 'Blizzard', 'Blizzard Games', 'Battle.net') {
      $f = Join (Join $d $p) 'World of Warcraft'
      if ([System.IO.Directory]::Exists($f)) { $out += $f }
    }
  }
  return $out
}

# A Mac: the Applications folder, the player's own, and a few folders on every other disk (they all show up
# under /Volumes). Only these folders are tried; no disk is searched.
function Folders-UsualOnMac {
  $tops = @((Rooted '/Applications'), (Join $HomeDir 'Applications'), (Join $HomeDir 'Games'), (Rooted '/Users/Shared'))
  try {
    foreach ($disk in (Dirs-In (Rooted '/Volumes'))) {
      if (Same-Path (Trim-Dir (Real-Dir $disk)) (Trim-Dir (Rooted '/'))) { continue }   # the Mac's own disk has a name there too
      foreach ($p in '', 'Applications', 'Games', 'Blizzard', 'Battle.net') { $tops += (Join $disk $p) }
    }
  } catch { }
  $out = @()
  foreach ($t in $tops) {
    $f = Find-Part $t 'World of Warcraft'
    if ([System.IO.Directory]::Exists($f)) { $out += $f }
  }
  return $out
}

# Linux: the game is a Windows program there, and lies inside a folder that Wine, or a program built on Wine, made
# to play a Windows PC: "drive_c" in it is that PC's drive C. These are the places where such folders usually are:
# plain Wine, Lutris, Steam's Proton and Bottles, the last two also as Flatpak. Nobody has seen them with this game
# yet: they are a try before the question, no more.
function Wine-Folders {
  $out = @()
  $given = Own-Env 'WINEPREFIX'
  if ($given -ne '') { $out += $given }
  $out += (Join $HomeDir '.wine')
  $many = @((Join $HomeDir 'Games'),                                                   # Lutris
    (Join $HomeDir '.local/share/bottles/bottles'),                                    # Bottles
    (Join $HomeDir '.var/app/com.usebottles.bottles/data/bottles/bottles'))            #   ... as a Flatpak
  foreach ($m in $many) { try { $out += @(Dirs-In $m) } catch { } }
  $steam = '.steam/steam', '.steam/root', '.local/share/Steam',                        # Steam's Proton
    '.var/app/com.valvesoftware.Steam/.local/share/Steam', '.var/app/com.valvesoftware.Steam/.steam/steam'   #   ... as a Flatpak
  foreach ($s in $steam) {
    try { foreach ($d in (Dirs-In (Join (Real-Dir (Join $HomeDir $s)) 'steamapps/compatdata'))) { $out += (Join $d 'pfx') } } catch { }
  }
  return @($out | ForEach-Object { Trim-Dir (Real-Dir $_) } | Select-Object -Unique | Where-Object { [System.IO.Directory]::Exists((Join $_ 'drive_c')) })
}

function Folders-UsualInWine {
  $out = @()
  foreach ($wine in (Wine-Folders)) {
    foreach ($p in '', 'Program Files (x86)', 'Program Files', 'Games', 'Game', 'Blizzard', 'Blizzard Games', 'Battle.net') {
      $f = Find-Parts (Join $wine 'drive_c') $p, 'World of Warcraft'
      if ([System.IO.Directory]::Exists($f)) { $out += $f }
    }
  }
  return $out
}

# Battle.net's list inside each of Wine's folders. It names the game's folder as Windows would (C:\Games\...), and
# Wine keeps a signpost for each drive letter in "dosdevices".
function Folders-FromBattleNetInWine {
  $out = @()
  foreach ($wine in (Wine-Folders)) {
    try {
      $list = Find-Parts (Join $wine 'drive_c') 'ProgramData', 'Battle.net', 'Agent', 'product.db'
      if (-not [System.IO.File]::Exists($list)) { continue }
      foreach ($m in [regex]::Matches((Read-Shared $list), '([A-Za-z]):[\\/]([^\x00-\x1f"<>|?*:]+)')) {
        $letter = $m.Groups[1].Value.ToLowerInvariant()
        $at = Real-Dir (Join $wine ('dosdevices/' + $letter + ':'))
        if (-not [System.IO.Directory]::Exists($at)) { if ($letter -ne 'c') { continue }; $at = Join $wine 'drive_c' }
        foreach ($part in $m.Groups[2].Value.Split([char[]]'\/')) { if ($part -ne '') { $at = Find-Part $at $part } }
        $out += $at
      }
    } catch { }
  }
  return @($out | Select-Object -Unique)
}

function Find-Games([string]$remembered) {
  if ($Wow -ne '') { Add-GamesNear $Wow 'the folder given'; return }
  # A Mac and Linux, the part that stays and the runs it starts: while the guide's saved file is found in the folder
  # that was kept (see Keep-Folder; a folder the player typed is kept the same way), nothing else is looked at. The
  # search over the usual places and the other disks is for a run by hand: from the background it could bring up
  # the Mac's question about another disk out of nowhere, or hang on a disk on the network. Only when the kept
  # folder has the file no more, the part that stays looks everywhere, as before. (Windows stays as it was.)
  if ($OS -ne 'Windows' -and ($Watch -or $Auto) -and $remembered -and -not ($testing -and $Look -eq '')) {
    Add-GamesNear $remembered 'the folder used before'
    if (@(All-Saves).Count -gt 0) { return }
    $script:Games = @()
  }
  Add-GamesNear $PSScriptRoot 'near this program'
  if ($testing -and $Look -eq '') { return }   # a test that names no PC to look at never looks at the real one
  if ($remembered) { Add-GamesNear $remembered 'the folder used before' }
  if ($OS -eq 'Windows') { foreach ($f in (Folders-FromWindows)) { Add-GamesNear $f 'from Windows'' list of programs' } }
  foreach ($f in (Folders-FromBattleNet)) { Add-GamesNear $f 'from Battle.net''s list of games' }
  foreach ($f in (Folders-FromRunningGame)) { Add-GamesNear $f 'the game that is running' }
  foreach ($f in (Folders-Usual)) { Add-GamesNear $f 'a usual place for the game' }
}

# every account's saved file of the guide in one game folder (never a .bak: that is the save before the last one)
function Saves-In([string]$game) {
  $out = @()
  try {
    foreach ($account in (Dirs-In (Find-Parts $game 'WTF', 'Account'))) {
      $f = Find-Parts $account 'SavedVariables', 'JartinsLevelingGuide.lua'
      if ([System.IO.File]::Exists($f)) { $out += $f }
    }
  } catch { }
  return $out
}

function All-Saves {
  $out = @()
  foreach ($g in $script:Games) { $out += @(Saves-In $g.path) }
  return $out
}

# A Mac and Linux: the folder the guide's saved file was found in is kept in this program's notes, as a folder that
# was typed is. The part that stays is started by the system, without the settings of the window this was started
# in (WINEPREFIX, for one), and on a Mac perhaps from a copy that does not lie near the game: so it could not
# find the game by itself in every place a run by hand finds it. And while the saved file is there, the part that
# stays looks nowhere else (see Find-Games).
function Keep-Folder($state) {
  if ($OS -eq 'Windows' -or $Auto -or $Wow -ne '' -or $state['folder']) { return }
  if ($script:Games.Count -eq 0) { Find-Games '' }
  foreach ($g in $script:Games) {
    if (@(Saves-In $g.path).Count -gt 0) { $state['folder'] = $g.path; return }
  }
}

# A folder as it arrives in a terminal window on a Mac or on Linux when it is dragged there or pasted: in quotes,
# or with a backslash before each space and bracket, or as a "file://" address.
function Typed-Folder([string]$t) {
  if ($t -match '^file://[^/]*(/.*)$') { try { return [System.Uri]::UnescapeDataString($Matches[1]).Trim() } catch { return '' } }
  $out = New-Object System.Text.StringBuilder
  $quote = ''
  for ($i = 0; $i -lt $t.Length; $i++) {
    $c = [string]$t[$i]
    if ($quote -eq "'") { if ($c -eq "'") { $quote = '' } else { [void]$out.Append($c) } }
    elseif ($c -eq '\' -and $i + 1 -lt $t.Length -and ($quote -eq '' -or '"\$`'.Contains([string]$t[$i + 1]))) { $i++; [void]$out.Append($t[$i]) }
    elseif ($quote -eq '"') { if ($c -eq '"') { $quote = '' } else { [void]$out.Append($c) } }
    elseif ($c -eq "'" -or $c -eq '"') { $quote = $c }
    else { [void]$out.Append($c) }
  }
  return $out.ToString().Trim()
}

# What was typed on a Mac or on Linux, as the folder it names: taken as it stands when that is a folder or a file,
# and else read as a terminal hands a folder over. '' when it is no whole folder name either way.
function Typed-Path([string]$typed) {
  $last = ''
  foreach ($t in @($typed, (Typed-Folder $typed))) {
    $p = ''
    if ($t -eq '~' -or $t.StartsWith('~/')) { $p = Join $HomeDir $t.Substring(1).TrimStart('/') }   # "~" is the home folder
    elseif ($t.StartsWith('/')) { $p = Rooted $t }
    if ($p -eq '') { continue }
    if ([System.IO.Directory]::Exists($p) -or [System.IO.File]::Exists($p)) { return $p }
    $last = $p
  }
  return $last
}

# Asks for the folder until the guide's saved file is found there; an empty answer or a third miss ends it. The
# folder is remembered when the game is in it, also when the guide has not saved anything there yet.
function Ask-Folder($state) {
  Say ''
  if ($OS -eq 'Mac') {
    Say 'Where is World of Warcraft on this Mac? Type or paste the folder, or drag the folder from the Finder into this'
    Say 'window, then press Enter. To find it: in Battle.net click the gear beside the Play button and let it show the'
    Say 'game in the Finder.'
  } elseif ($OS -eq 'Linux') {
    Say 'Where is World of Warcraft on this computer? Type or paste the folder, or drag the folder into this window,'
    Say 'then press Enter. It lies inside the folder that Wine, Lutris, Steam or Bottles made for the game: look there'
    Say 'for drive_c, then Program Files (x86), then World of Warcraft.'
  } else {
    Say 'Where is World of Warcraft on this PC? Type or paste the folder, or drag the folder into this window,'
    Say 'then press Enter. To find it: in Battle.net click the gear beside the Play button, then Show in Explorer.'
  }
  Say 'To stop, press Enter without typing anything.'
  for ($try = 0; $try -lt 3; $try++) {
    if ($Typed -ne '' -or $Answer -ne '') {   # a test: never wait at a prompt
      $t = ''
      if ($script:TypedLeft.Count -gt 0) { $t = $script:TypedLeft[0]; $script:TypedLeft = @($script:TypedLeft | Select-Object -Skip 1) }
    } else {
      $t = '' + (Read-Host 'Folder')   # (nothing at all when the window's input is closed)
    }
    $t = $t.Trim()
    if ($OS -eq 'Windows') {
      if ($t -match '^"(.*)"$' -or $t -match "^'(.*)'$") { $t = $Matches[1].Trim() }   # a dragged folder comes in quotes
      if ($t -eq '') { return }
      if ($t -notmatch '^([A-Za-z]:|\\\\)') {
        Say 'That is not a whole folder name. It starts with a drive, such as D:\Games\World of Warcraft.'
        continue
      }
    } else {
      if ($t -eq '') { return }
      $t = Typed-Path $t
      if ($t -eq '') {
        Say ('That is not a whole folder name. It starts with /, such as ' + @{ Mac = '/Applications/World of Warcraft'; Linux = '/home/you/Games/world-of-warcraft' }[$OS] + '.')
        continue
      }
    }
    $before = @(All-Saves).Count
    $known = $script:Games
    $script:Games = @()
    Add-GamesNear $t 'the folder you typed'
    $here = $script:Games.Count
    $script:Games = @($script:Games) + @($known)
    if ($here -eq 0) {
      Say 'World of Warcraft is not in that folder (there should be a folder named WTF inside its _forever_ folder).'
      continue
    }
    $state['folder'] = $t
    Write-State $statePath $state
    if (@(All-Saves).Count -gt $before) {
      Say ('Found it. This program remembers the folder (on ' + $ThisPC + ' only; it is never sent).')
      Say ''
      return
    }
    Say 'That is the game, but the guide has not saved anything there yet. If you play from another folder, type that one.'
  }
}

# ---------------------------------------------------------------- reading the codes
# A file's text, also while another program has it open.
function Read-Shared([string]$path) {
  $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
  $f = New-Object System.IO.FileStream($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, $share)
  try { return (New-Object System.IO.StreamReader($f, [System.Text.Encoding]::UTF8)).ReadToEnd() } finally { $f.Close() }
}

# The codes the guide left in one saved file: $null when there are none, a table with "bad" set when what is
# there cannot be trusted (the file was cut short, or is not the guide's), else install id, digest and codes.
# $name: the field they are in. "uploadCode" is the quest data. "uploadWalks" is the places (see "the places"): the
# same form, two codes at most, and "creatures" where the other has "quests". Each is found by its own name and read
# to where its own braces balance, so nothing of one is ever taken for the other.
function Read-Staged([string]$path, [string]$name = 'uploadCode') {
  try { $text = Read-Shared $path } catch { return @{ bad = 'it could not be read, another program is using it'; again = $true } }
  $key = '["' + $name + '"] = {'
  $at = $text.IndexOf($key, [System.StringComparison]::Ordinal)
  if ($at -lt 0) { return $null }
  # The table ends where its braces balance. The strings in it are codes, hex digits and numbers: none holds a brace.
  $rest = $text.Substring($at + $key.Length - 1)
  $depth = 0
  $end = -1
  foreach ($m in [regex]::Matches($rest, '[{}]')) {
    if ($m.Value -eq '{') { $depth++ } else { $depth-- }
    if ($depth -eq 0) { $end = $m.Index; break }
  }
  if ($end -lt 0) { return @{ bad = 'the saved file ends in the middle of the code'; again = $true } }
  $block = $rest.Substring(0, $end + 1)
  $install = [regex]::Match($block, '\["pid"\] = "([0-9a-f]{6})"').Groups[1].Value
  $digest = [regex]::Match($block, '\["digest"\] = "([0-9a-f]{6})"').Groups[1].Value
  $quests = [regex]::Match($block, '\["quests"\] = (\d{1,7})').Groups[1].Value
  $creatures = [regex]::Match($block, '\["creatures"\] = (\d{1,7})').Groups[1].Value
  $made = [double]('0' + [regex]::Match($block, '\["at"\] = (\d{1,11})').Groups[1].Value)
  if ($install -eq '' -or $digest -eq '' -or -not [regex]::IsMatch($block, '\["v"\] = 1,')) {
    if ($name -ne 'uploadCode') { return @{ bad = 'they are of a kind this program does not know (look for a newer version of it)' } }
    return @{ bad = 'the upload code in the saved file is not one this program knows' }
  }
  $codes = @()
  $size = 0
  foreach ($m in [regex]::Matches($block, '"(JLG1\.([0-9a-f]{6})\.[0-9a-f]{6}\.(\d{1,7})\.([A-Za-z0-9_-]+))"')) {
    $code = $m.Groups[1].Value
    if ($m.Groups[2].Value -ne $install) { return @{ bad = 'a code in the saved file names another install' } }
    if ([int]$m.Groups[3].Value -ne $m.Groups[4].Value.Length) { return @{ bad = 'a code in the saved file is cut short' } }
    if ($code.Length -gt $MaxCode) { return @{ bad = 'a code in the saved file is too long for the form (update the guide, then save again)' } }
    $codes += $code
    $size += $code.Length
  }
  if ($codes.Count -eq 0) { return @{ bad = 'the saved file holds no whole code' } }
  $most = $MaxParts
  if ($name -ne 'uploadCode') { $most = $MaxPlaces }
  if ($codes.Count -gt $most) { return @{ bad = 'the saved file holds too many codes' } }
  return @{ install = $install; digest = $digest; quests = $quests; creatures = $creatures; codes = $codes; size = $size; made = $made }
}

# The game may be writing the file at this moment: what could not be read whole is read again a little later.
function Read-StagedPatiently([string]$path, [string]$name = 'uploadCode') {
  $s = Read-Staged $path $name
  for ($try = 0; $try -lt 2 -and $s -and $s.ContainsKey('again'); $try++) {
    Start-Sleep -Milliseconds 1500
    $s = Read-Staged $path $name
  }
  return $s
}

# ---------------------------------------------------------------- the combat log: numbers only
# With the player's own yes (asked apart from the yes for the quest data) this part counts what is in the game's
# combat logs and sends the counts. The log itself never leaves this PC, nor does any line of it.
#
# How names are kept out: a line of the log is taken apart by one pattern ($LogLine) that skips the names without
# picking them up, and nothing but numbers and the class words below is ever written into a record. The ids the log
# has for players and creatures are held in memory while a log is read, to tell a creature's kind and to count each
# player once; of a creature's id only its kind (the number Wowhead knows it by) goes on. Right before anything is
# kept, shown or sent, Test-Numbers looks at the whole record again and refuses it unless it is made of the known
# rows with nothing in them but numbers, class words, points and a "-" for an unknown place.
#
# Who is "me": the log marks the player who wrote it in the flags of every unit ("mine", and a player). Without such
# a line in what is read, nothing of it is counted. Other players count only while they are in the group, and only as
# one sum for each class. The class is known when at least three casts were spells that only one class has (by their
# numbers), else the word is OTHER.
$LogVersion = '22'        # the kind of log this program knows, and the game's own number in the log's first line
$LogProject = '18'
$LogDays = 30             # logs older than this are left alone
$LogBudget = 300MB        # read at most this much in one run; the rest is read in the next
$LogBlock = 1MB        # and this much at a time
$MaxRecord = 30000        # characters in one part
$MaxWaiting = 20          # parts that may wait to be sent before no more is read
$Pause = 6                # seconds without a blow that end a fight
$MaxRest = 300            # a longer time between two fights is no rest

# Spells only one class casts (all ranks), by number: they tell a player's class.
$ClassSpells = @{
  WARRIOR = @'
78 100 284 285 772 845 1608 1680 1715 2565 5242 5308 6178 6192 6343 6546 6547 6548 6572 6574 6673
7369 7372 7373 7379 7384 7386 7405 7887 8198 8204 8205 8380 11549 11550 11551 11564 11565 11566
11567 11572 11573 11574 11578 11580 11581 11584 11585 11596 11597 11600 11601 11608 11609 12294
20569 20647 20658 20660 20661 20662 21551 21552 21553 23881 23892 23893 23894 23922 23923 23924
23925 25286 25288 25289
'@
  PALADIN = @'
635 639 647 879 1026 3472 5614 5615 10312 10313 10314 10328 10329 19740 19742 19750 19834 19835
19836 19837 19838 19850 19852 19853 19854 19939 19940 19941 19942 19943 19968 19980 19981 19982
19993 20116 20154 20162 20271 20287 20288 20289 20290 20291 20292 20293 20305 20306 20307 20308
20922 20923 20924 21082 21084 25290 25291 25292 26573 412020 415068 415069 415070 415071 415072
415073 1313342 1313343 1313344 1313345 1313346 1313348 1313349 1313350 1313351 1313352
'@
  HUNTER = @'
1130 1495 1978 2643 2973 2974 3044 5116 13549 13550 13551 13552 13553 13554 13555 14260 14261 14262
14263 14264 14265 14266 14267 14268 14269 14270 14271 14281 14282 14283 14284 14285 14286 14287
14323 14324 14325 25295 409691 409693 409748 409750 409751 409752 409754 409755 415335 415336 415337
415338 415340 415341 415342 415343 425728 425729 425730 425732 425733 425734 425735 425736 425737
'@
  ROGUE = @'
53 703 1752 1757 1758 1759 1760 1766 1767 1768 1769 1776 1777 1943 2098 2589 2590 2591 5171 6760
6761 6762 6774 8621 8623 8624 8629 8631 8632 8633 8639 8640 8676 8721 8724 8725 11267 11268 11269
11273 11274 11275 11279 11280 11281 11285 11286 11289 11290 11293 11294 11299 11300 16511 25300
31016
'@
  PRIEST = @'
17 139 585 589 591 592 594 598 600 970 984 992 1004 2050 2052 2053 2054 2055 2060 2061 2767 3747
6060 6063 6064 6065 6066 6074 6075 6076 6077 6078 8092 8102 8103 8104 8105 8106 9472 9473 9474 10892
10893 10894 10898 10899 10900 10901 10915 10916 10917 10927 10928 10929 10933 10934 10945 10946
10947 10963 10964 10965 14914 15261 15262 15263 15264 15265 15266 15267 15407 17311 17312 17313
17314 18807 25314 25315 425268 425269 425270 425271 425272 425273 425274 425275 425276 425277
'@
  SHAMAN = @'
324 325 331 332 403 421 529 547 548 905 913 915 930 939 943 945 959 1064 2860 6041 8004 8005 8008
8010 8042 8044 8045 8046 8050 8052 8053 8056 8058 8134 10391 10392 10395 10396 10412 10413 10414
10431 10432 10447 10448 10466 10467 10468 10472 10473 10605 10622 10623 15207 15208 17364 25357
29228 408439 408440 408441 408442 408443 408472 408473 408474 408475 408477 408479 408481 408482
408484 408507
'@
  MAGE = @'
10 116 120 122 133 143 145 205 837 865 1449 2120 2121 2136 2137 2138 2948 3140 5143 5144 5145 6131
6141 7322 8400 8401 8402 8406 8407 8408 8412 8413 8416 8417 8422 8423 8427 8437 8438 8439 8444 8445
8446 8492 10148 10149 10150 10151 10159 10160 10161 10179 10180 10181 10185 10186 10187 10197 10199
10201 10202 10205 10206 10207 10211 10212 10215 10216 10230 11366 12505 12522 12523 12524 12525
12526 18809 25304 25306 25345 400616 400618 400619 400620 400621 400622 400623
'@
  WARLOCK = @'
172 348 686 689 695 699 705 707 709 1088 1094 1106 1454 1455 1456 1949 2941 5676 5740 6219 6222 6223
7641 7648 7651 11659 11660 11661 11665 11667 11668 11671 11672 11677 11678 11683 11684 11687 11688
11689 11699 11700 17877 17919 17920 17921 17922 17923 18265 18867 18868 18869 18870 18871 18879
18880 18881 25307 25309 25311 403677 403685 403686 403687 403688 403689
'@
  DRUID = @'
769 774 779 780 1058 1079 1082 1430 1822 1823 1824 2090 2091 2912 3029 3627 5176 5177 5178 5179 5180
5185 5186 5187 5188 5189 5201 5221 6778 6780 6800 6807 6808 6809 8903 8905 8910 8921 8924 8925 8926
8927 8928 8929 8936 8938 8939 8940 8941 8949 8950 8951 8972 8992 9492 9493 9745 9750 9752 9754 9758
9829 9830 9833 9834 9835 9839 9840 9841 9849 9850 9856 9857 9858 9875 9876 9880 9881 9888 9889 9894
9896 9904 9908 9912 22568 22827 22828 22829 25297 25298 25299 31018 411128 414644 414647 1235826
1235827 1328616 1328617 1328618
'@
}
$ClassWords = 'WARRIOR|PALADIN|HUNTER|ROGUE|PRIEST|SHAMAN|MAGE|WARLOCK|DRUID|OTHER'
$BlowFields = 'hits', 'critical', 'glancing', 'crushing', 'missed', 'dodged', 'parried', 'blocked whole', 'resisted whole', 'absorbed whole',
  'other misses', 'damage of hits', 'smallest hit', 'largest hit', 'damage of criticals', 'smallest critical', 'largest critical',
  'hits before armor', 'criticals before armor', 'overkill', 'partly blocked', 'amount blocked', 'amount resisted', 'amount absorbed'
$Misses = @{ MISS = 4; DODGE = 5; PARRY = 6; BLOCK = 7; RESIST = 8; ABSORB = 9 }   # any other word: 10
# the events that are counted: what each is, and which kind of blow (0 plain, 1 over time, 2 ranged, 3 a shield that hurts)
$LogEvents = @{
  SWING_DAMAGE = 1, 0; SWING_DAMAGE_LANDED = 2, 0; SWING_MISSED = 3, 0
  SPELL_DAMAGE = 4, 0; SPELL_PERIODIC_DAMAGE = 4, 1; RANGE_DAMAGE = 4, 2; DAMAGE_SHIELD = 4, 3
  SPELL_MISSED = 5, 0; SPELL_PERIODIC_MISSED = 5, 1; RANGE_MISSED = 5, 2; DAMAGE_SHIELD_MISSED = 5, 3
  SPELL_HEAL = 6, 0; SPELL_PERIODIC_HEAL = 6, 1; SPELL_CAST_SUCCESS = 7, 0; UNIT_DIED = 8, 0
}

# One line of the log. Groups 1-7: the time. 8: the event. 9 and 11: the ids of who did it and to whom, 10 and 12:
# their flags. 13: what follows. 14: the place, when the line says that the place changed. The names stand between
# quotes and are in no group. "our" is set when either side is the player or the group (the last figure of the flags
# is 1 for one's own, 2 for the party, 4 for the raid, 8 for anybody else): lines without it are passed over here.
$aName = '(?:nil|"[^\r\n]*?")'
$aFlag = '[0-9a-f]*(?:(?<our>[1-7])|[089a-f])),0x[0-9a-f]+'
$LogLine = '^(?:(\d{1,2})/(\d{1,2})/(\d{4}) (\d\d):(\d\d):(\d\d)\.(\d{3})[^ \r\n]*  (?:(?<8>' +
  (@($LogEvents.Keys | Where-Object { $_ -ne 'UNIT_DIED' } | Sort-Object) -join '|') + ')|(?<our>(?<8>UNIT_DIED)))' +
  ',(?<9>[0-9A-Za-z-]+),' + $aName + ',0x(?<10>' + $aFlag + ',(?<11>[0-9A-Za-z-]+),' + $aName + ',0x(?<12>' + $aFlag +
  '(?(our)|(?!)),?(?<13>[^\r\n]*)|[^ \r\n]+ [^ \r\n]+  ZONE_CHANGE,(?<14>\d{1,5}),)'

function Short-Hash([byte[]]$bytes) {
  $sha = [System.Security.Cryptography.SHA256]::Create()
  try { return [BitConverter]::ToString($sha.ComputeHash($bytes), 0, 6).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
}

# What is counted while logs are read. It lives in memory only.
function New-Count {
  $o = [System.Text.RegularExpressions.RegexOptions]
  $c = @{
    line = New-Object regex($LogLine, ($o::Multiline -bor $o::Compiled -bor $o::CultureInvariant))
    spell = New-Object regex('^(\d{1,8}),"[^\r\n]*?",0x-?[0-9a-f]+(?:,(.*))?$', ($o::Compiled -bor $o::CultureInvariant))
    classOf = @{}; sides = @{}; kinds = @{}; levels = @{}; ourFoes = @{}; casts = @{}
    parts = [ordered]@{}; part = $null; key = ''
    me = ''; place = '-'; day = ''; date = ''; dayAt = 0; advanced = $true; blow = 'SWING_DAMAGE_LANDED'
    from = -1; to = 0; mine = $false; others = $false; before = -1; blows = 0
  }
  foreach ($w in $ClassSpells.Keys) { foreach ($id in ($ClassSpells[$w] -split '\s+')) { if ($id) { $c.classOf[$id] = $w } } }
  return $c
}

# Who a unit is, by its flags: 1 me, 2 my pet or totem, 3 a player of the group, 4 one of their pets, 5 a creature
# that is no friend, 0 anybody else (strangers, and anyone who fights against us, a charmed friend too).
function Side-Of([string]$flags) {
  $f = [Convert]::ToInt32($flags, 16)
  $near = $f -band 15
  if ($near -ge 1 -and $near -le 7) {
    if (-not ($f -band 0x10)) { return 0 }
    if ($f -band 0x400) { if ($near -eq 1) { return 1 } else { return 3 } }
    if ($f -band 0x3800) { if ($near -eq 1) { return 2 } else { return 4 } }
    return 0
  }
  if (($f -band 0x800) -and -not ($f -band 0x10)) { return 5 }
  return 0
}

# A creature's kind (the sixth part of its id), '' for anything that is no creature.
function Kind-Of([string]$id) {
  if ($id -match '^(?:Creature|Vehicle)-\d+-\d+-\d+-\d+-(\d{1,7})-') { return $Matches[1] }
  return ''
}

# The day and the place a line belongs to: everything is counted apart for each.
function Set-Part($c) {
  $c.key = $c.day + '|' + $c.place + '|' + $c.me
  if (-not $c.parts.Contains($c.key)) {
    $c.parts[$c.key] = @{ day = $c.day; place = $c.place; me = $c.me; blows = @{}; casts = @{}; heals = @{}; foes = @{}; group = @{}
      fights = (New-Object 'double[]' 8); self = (New-Object 'long[]' 7) }
  }
  $c.part = $c.parts[$c.key]
}

function End-Fight($c) {
  if ($c.from -ge 0 -and $c.mine) {
    $f = $c.part.fights
    $long = $c.to - $c.from
    if ($c.others) { $f[2]++; $f[3] += $long } else { $f[0]++; $f[1] += $long }
    if ($long -gt $f[4]) { $f[4] = $long }
    if ($c.before -ge 0 -and $c.from -ge $c.before -and $c.from - $c.before -le $MaxRest) { $f[5]++; $f[6] += $c.from - $c.before }
    $c.before = $c.to
  }
  $c.from = -1; $c.mine = $false; $c.others = $false
}

# One blow that landed, or a critical one ($t: the line's numbers, the amount at $o).
function Add-Hit([long[]]$r, $t, [int]$o) {
  $n = [long]$t[$o]; $over = [long]$t[$o + 2]; $resisted = [long]$t[$o + 4]; $blocked = [long]$t[$o + 5]; $absorbed = [long]$t[$o + 6]
  $glancing = $t[$o + 8] -eq '1'; $crushing = $t[$o + 9] -eq '1'
  if ($t[$o + 7] -eq '1') { $r[1]++; $i = 14; $r[18] += [long]$t[$o + 1] } else { $r[0]++; $i = 11; $r[17] += [long]$t[$o + 1] }
  $r[$i] += $n
  if ($glancing) { $r[2]++ }
  if ($crushing) { $r[3]++ }
  if ($over -gt 0) { $r[19] += $over }
  if ($blocked -gt 0) { $r[20]++; $r[21] += $blocked }
  if ($resisted -gt 0) { $r[22] += $resisted }
  if ($absorbed -gt 0) { $r[23] += $absorbed }
  # the smallest and the largest are of plain blows only: nothing taken off, no glancing or crushing one
  if (-not ($glancing -or $crushing -or $blocked -gt 0 -or $resisted -gt 0 -or $absorbed -gt 0)) {
    if ($r[$i + 1] -eq 0 -or $n -lt $r[$i + 1]) { $r[$i + 1] = $n }
    if ($n -gt $r[$i + 2]) { $r[$i + 2] = $n }
  }
}

# Counts the whole lines in one piece of a log.
function Count-Lines($c, [string]$text) {
  $m = $c.line.Match($text)
  while ($m.Success) {
    try { Count-Line $c $m.Groups } catch { }   # a line that is not as it should be is passed over
    $m = $m.NextMatch()
  }
}

function Count-Line($c, $g) {
  if ($g[14].Success) {   # another continent or dungeon
    if ($g[14].Value -ne $c.place) { End-Fight $c; $c.before = -1; $c.place = $g[14].Value; $c.key = ''; $c.levels.Clear(); $c.ourFoes.Clear() }
    return
  }
  $event = $LogEvents[$g[8].Value]
  $what = $event[0]
  $from = $g[9].Value; $to = $g[11].Value
  $a = $c.sides[$g[10].Value]
  if ($null -eq $a) { $a = Side-Of $g[10].Value; $c.sides[$g[10].Value] = $a }
  $b = $c.sides[$g[12].Value]
  if ($null -eq $b) { $b = Side-Of $g[12].Value; $c.sides[$g[12].Value] = $b }
  if ($what -eq 7 -and ($a -lt 1 -or $a -gt 4)) { return }   # somebody else's spell on one of us
  # a swing's first line is only looked at for the creature's level when the second one is what counts
  if ($what -eq 1 -and $c.blow -ne 'SWING_DAMAGE' -and ($a -ne 5 -or $c.levels.ContainsKey($from))) { return }

  # ---- when, where and whose
  $date = $g[3].Value + $g[1].Value.PadLeft(2, '0') + $g[2].Value.PadLeft(2, '0')
  if ($date -ne $c.date) {
    $c.dayAt = 86400 * (New-Object DateTime ([int]$g[3].Value), ([int]$g[1].Value), ([int]$g[2].Value)).Subtract($epoch.Date).TotalDays
    $c.date = $date
  }
  $at = $c.dayAt + 3600 * [int]$g[4].Value + 60 * [int]$g[5].Value + [int]$g[6].Value + [int]$g[7].Value / 1000
  # Past midnight a fight stays whole, with the day it began on, and so does what follows it up to the next blow:
  # a day without a fight is not sent, so a fight cut in two would lose its first half.
  if ($date -ne $c.day -and ($c.from -lt 0 -or ($what -le 5 -and ($at - $c.to -gt $Pause -or $at -lt $c.to - 1)))) {
    End-Fight $c
    $c.day = $date; $c.key = ''
  }
  $me = ''
  if ($a -eq 1) { $me = $from } elseif ($b -eq 1) { $me = $to }
  if ($me -ne '' -and $me -ne $c.me) {
    $new = $c.day + '|' + $c.place + '|' + $me
    if ($c.me -eq '' -and $c.key -ne '' -and -not $c.parts.Contains($new)) {   # the first line that says who "me" is
      $c.parts[$new] = $c.part; $c.part.me = $me
      $c.parts.Remove($c.key); $c.key = $new
    } else { End-Fight $c; $c.before = -1; $c.key = '' }
    $c.me = $me
  }
  if ($c.key -eq '') { Set-Part $c }
  $part = $c.part

  if ($what -eq 8) {
    if ($c.ourFoes.ContainsKey($to)) { $c.ourFoes[$to][0]++; $c.ourFoes.Remove($to) }
    elseif ($b -eq 1) { $part.self[6]++ }
    elseif ($b -eq 3 -and $part.group.ContainsKey($to)) { $part.group[$to][6]++ }
    return
  }

  # ---- the numbers of the line. With the game's "advanced" logging on, 19 fields about one of the two stand first.
  $rest = $g[13].Value
  $spell = '0'
  if ($what -gt 3) {
    $s = $c.spell.Match($rest)
    if (-not $s.Success) { return }
    $spell = $s.Groups[1].Value
    $rest = $s.Groups[2].Value
  }
  $t = $rest.Split(',')
  $o = 0
  if ($t.Length -ge 19 -and $what -ne 3 -and $what -ne 5) {
    $o = 19
    $level = [Math]::Max(0, [int]$t[18])
    if ($t[0] -eq $c.me) {   # one's own attack power, spell power, armor, health and item level
      if ($what -ne 1) {
        $self = $part.self
        $self[0]++; $self[1] += [long]$t[4]; $self[2] += [long]$t[5]; $self[3] += [long]$t[6]
        if ([long]$t[3] -gt $self[4]) { $self[4] = [long]$t[3] }
        if ($level -gt $self[5]) { $self[5] = $level }
      }
    } elseif (($a -eq 5 -and $t[0] -eq $from) -or ($b -eq 5 -and $t[0] -eq $to)) {
      $c.levels[$t[0]] = $level
      $kind = $c.kinds[$t[0]]
      if ($null -eq $kind) { $kind = Kind-Of $t[0]; $c.kinds[$t[0]] = $kind }
      if ($kind -ne '') {
        $k = $kind + '.' + $level
        $foe = $part.foes[$k]
        if ($null -eq $foe) { $foe = New-Object 'long[]' 4; $part.foes[$k] = $foe }
        if ([long]$t[3] -gt $foe[1]) { $foe[1] = [long]$t[3] }
        if ([long]$t[6] -gt $foe[2]) { $foe[2] = [long]$t[6] }
        $foe[3] = [long]$t[10].Split('|')[0]
        if (($a -ge 1 -and $a -le 4) -and -not $c.ourFoes.ContainsKey($t[0])) { $c.ourFoes[$t[0]] = $foe }
      }
    }
  }

  # ---- casts and healing
  if ($what -eq 7) {
    if ($a -le 2) { $k = [string]($a - 1) + '.' + $spell; $part.casts[$k] = 1 + $part.casts[$k] }
    if ($a -eq 1 -or $a -eq 3) {
      $w = $c.classOf[$spell]
      if ($w) {
        if (-not $c.casts.ContainsKey($from)) { $c.casts[$from] = @{} }
        $c.casts[$from][$w] = 1 + $c.casts[$from][$w]
      }
    }
    return
  }
  if ($what -eq 6) {
    if ($t.Length -ne $o + 5) { return }
    $n = [long]$t[$o]; $over = [long]$t[$o + 2]
    if ($a -eq 1 -or $a -eq 2) {
      $k = [string]($a - 1) + '.' + $spell + '.' + $event[1]
      $r = $part.heals[$k]
      if ($null -eq $r) { $r = New-Object 'long[]' 6; $part.heals[$k] = $r }
      if ($t[$o + 4] -eq '1') { $r[1]++ } else {
        $r[0]++
        if ($r[4] -eq 0 -or $n -lt $r[4]) { $r[4] = $n }
        if ($n -gt $r[5]) { $r[5] = $n }
      }
      $r[2] += $n; $r[3] += $over
    } elseif ($a -ge 3 -and $a -le 4) { (Group-Row $part $from $a)[4] += $n - $over }
    return
  }

  # ---- a blow: ours at a creature that is no friend, or its at one of us
  $dealt = $a -ge 1 -and $a -le 4 -and $b -eq 5
  if (-not $dealt -and -not ($a -eq 5 -and $b -ge 1 -and $b -le 4)) { return }
  if ($what -le 2 -and $g[8].Value -ne $c.blow) { return }   # each swing stands in the log twice
  $foeId = $from
  if ($dealt) { $foeId = $to }
  $kind = $c.kinds[$foeId]
  if ($null -eq $kind) { $kind = Kind-Of $foeId; $c.kinds[$foeId] = $kind }
  if ($kind -eq '') { return }
  $level = 0 + $c.levels[$foeId]
  $missed = -1
  $hand = $event[1]
  if ($what -eq 3 -or $what -eq 5) {
    $missed = $Misses[$t[0]]
    if ($null -eq $missed) { $missed = 10 }
    if ($what -eq 3 -and $t.Length -gt 1 -and $t[1] -eq '1') { $hand = 4 }   # the off hand: the log says so for misses only
  } elseif ($t.Length -ne $o + 10 + [int]($what -eq 4) -or $t[$o] -notmatch '^\d{1,9}$') { return }

  if ($c.from -ge 0 -and ($at - $c.to -gt $Pause -or $at -lt $c.to - 1)) { End-Fight $c }
  if ($c.from -lt 0) { $c.from = $at }
  $c.to = $at

  if ($dealt -and $missed -lt 0 -and -not $c.ourFoes.ContainsKey($foeId)) {   # only in a log without the 19 fields
    $k = $kind + '.' + $level
    if ($null -eq $part.foes[$k]) { $part.foes[$k] = New-Object 'long[]' 4 }
    $c.ourFoes[$foeId] = $part.foes[$k]
  }
  $row = $null
  if ($dealt) { if ($a -le 2) { $row = 'M.' + ($a - 1) + '.' + $spell + '.' + $hand + '.' + $level } }
  elseif ($b -eq 1) { $row = 'T.' + $kind + '.' + $level + '.' + $spell + '.' + $hand }
  if (($dealt -and $a -le 2) -or (-not $dealt -and $b -le 2)) { $c.mine = $true; $c.blows++ } else { $c.others = $true }
  if ($row) {
    $r = $part.blows[$row]
    if ($null -eq $r) { $r = New-Object 'long[]' 24; $part.blows[$row] = $r }
    if ($missed -ge 0) {
      $r[$missed]++
      if ($missed -eq 9 -and $t.Length -gt 2) { $r[23] += [long]$t[2] }
    } else { Add-Hit $r $t $o }
  }
  if ($dealt -and $a -ge 3) {
    $r = Group-Row $part $from $a
    if ($missed -ge 0) { $r[3]++ } else {
      $r[0] += [long]$t[$o]
      if ($t[$o + 7] -eq '1') { $r[2]++ } else { $r[1]++ }
    }
  } elseif (-not $dealt -and $b -eq 3 -and $missed -lt 0) { (Group-Row $part $to $b)[5] += [long]$t[$o] }
}

# The sums of one other player (all pets of others together), held apart in memory until the class is known.
function Group-Row($part, [string]$id, [int]$side) {
  if ($side -eq 4) { $id = 'PET' }
  if (-not $part.group.ContainsKey($id)) { $part.group[$id] = New-Object 'long[]' 7 }
  return , $part.group[$id]
}

function Class-Of($c, [string]$id) {
  if ($id -eq 'PET') { return 'PET' }
  $seen = $c.casts[$id]
  if ($null -eq $seen -or $seen.Count -ne 1) { return 'OTHER' }
  foreach ($w in $seen.Keys) { if ($seen[$w] -ge 3) { return $w } }
  return 'OTHER'
}

# Reads one log from where the last run stopped, a piece at a time, and says how far it got: always the end of a
# whole line. The game may be writing to it.
function Read-Log($c, [string]$path, [long]$at, [long]$most) {
  $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
  $f = New-Object System.IO.FileStream($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, $share)
  try {
    $f.Position = $at
    $end = $at + $most
    $piece = New-Object 'byte[]' $LogBlock
    $have = 0
    while ($at -lt $end) {
      $n = $f.Read($piece, $have, $piece.Length - $have)
      if ($n -le 0) { break }
      $have += $n
      $last = [Array]::LastIndexOf($piece, [byte]10, $have - 1)
      if ($last -lt 0) {
        if ($have -eq $piece.Length) { $at += $have; $have = 0 }   # no log has a line this long
        continue
      }
      Count-Lines $c ([System.Text.Encoding]::UTF8.GetString($piece, 0, $last + 1))
      $at += $last + 1
      $have -= $last + 1
      [Buffer]::BlockCopy($piece, $last + 1, $piece, 0, $have)
    }
  } finally { $f.Close() }
  End-Fight $c
  $c.before = -1
  return $at
}

# ---- the record: "JLG1.c0bba7.<checksum>.<length>.<rows>". The form takes nothing that doesn't begin like one of the
# guide's own codes, so this does; "c0bba7" stands where a code has its install id, and says that these are combat
# numbers. No guide code has a point in its last part, so whoever reads only those passes over this.
# Rows are joined with "_", the fields of a row with ".": letters a web form takes as they are.
#   P part, of how many, this program's version (120 is 1.2.0), the log's version
#   D day, place (0 and 1 are the continents, else the dungeon's number), class of the player
#   F fights alone, their seconds, fights with others, their seconds, the longest, rests, their seconds, other players
#   A samples, attack power, spell power, armor (sums over the samples), most health, item level, deaths
#   C 0 self or 1 pet, spell, casts
#   M 0 self or 1 pet, spell (0 a swing), kind of blow, level of the creature, then the 24 fields in $BlowFields
#   T creature, its level, spell (0 a swing), kind of blow, then the same 24 fields
#   H 0 self or 1 pet, spell, kind (1 over time), heals, criticals, amount, too much, smallest, largest heal
#   N creature, its level, killed, most health, most armor, what it runs on (0 mana, 1 rage)
#   O class (or PET, or OTHER), players, damage, hits, criticals, misses, healing, damage taken, deaths
$CombatMark = 'JLG1.c0bba7.'
$num = '\.\d{1,12}'
$NumberRow = '(?:' +
  "D\.20\d{6}\.(?:-|\d{1,5})\.(?:$ClassWords)|F(?:$num){8}|A(?:$num){7}|C\.[01]\.\d{1,8}$num|M\.[01]\.\d{1,8}\.[0-4]\.\d{1,3}(?:$num){24}|" +
  "T\.\d{1,7}\.\d{1,3}\.\d{1,8}\.[0-4](?:$num){24}|H\.[01]\.\d{1,8}\.[01](?:$num){6}|N\.\d{1,7}\.\d{1,3}(?:$num){4}|O\.(?:$ClassWords|PET)(?:$num){8})"
$NumberRows = '^P\.\d{1,3}\.\d{1,3}\.\d{1,5}\.\d{1,3}(?:_' + $NumberRow + ')+$'

function Check-Sum([string]$text) {   # the one the guide's own codes carry
  $h = 5381
  foreach ($b in [System.Text.Encoding]::ASCII.GetBytes($text)) { $h = ($h * 33 + $b) % 16777213 }
  return ([int]$h).ToString('x6')
}

# The last look at a record: true only when every bit of it is one of the rows above.
function Test-Numbers([string]$code) {
  if (-not $code.StartsWith($CombatMark, [System.StringComparison]::Ordinal) -or $code.Length -gt $MaxCode) { return $false }
  $p = $code.Split([char[]]'.', 5)
  if ($p.Length -ne 5) { return $false }
  return $p[4] -cmatch $NumberRows -and $p[4] -notmatch '\n' -and $p[3] -ceq [string]$p[4].Length -and $p[2] -ceq (Check-Sum $p[4])
}

# The records for what was counted: none, one, or several when one would be too long for the form.
function Make-Records($c) {
  $pieces = New-Object System.Collections.ArrayList
  $piece = New-Object System.Text.StringBuilder
  foreach ($key in @($c.parts.Keys)) {
    $part = $c.parts[$key]
    if ($part.me -eq '' -or ($part.fights[0] + $part.fights[2]) -eq 0) { continue }   # nothing of one's own in it
    $head = '_D.' + $part.day + '.' + $part.place + '.' + (Class-Of $c $part.me)
    $others = @{}
    $people = 0
    foreach ($id in @($part.group.Keys)) {
      $w = Class-Of $c $id
      if (-not $others.ContainsKey($w)) { $others[$w] = New-Object 'long[]' 8 }
      if ($w -ne 'PET') { $others[$w][0]++; $people++ }
      for ($i = 0; $i -lt 7; $i++) { $others[$w][$i + 1] += $part.group[$id][$i] }
    }
    $part.fights[7] = $people
    $rows = New-Object System.Collections.ArrayList
    [void]$rows.Add('F.' + (@($part.fights | ForEach-Object { [long][Math]::Round($_) }) -join '.'))
    [void]$rows.Add('A.' + ($part.self -join '.'))
    foreach ($k in ($part.casts.Keys | Sort-Object)) { [void]$rows.Add('C.' + $k + '.' + $part.casts[$k]) }
    foreach ($k in ($part.blows.Keys | Sort-Object)) { [void]$rows.Add($k + '.' + ($part.blows[$k] -join '.')) }
    foreach ($k in ($part.heals.Keys | Sort-Object)) { [void]$rows.Add('H.' + $k + '.' + ($part.heals[$k] -join '.')) }
    foreach ($k in ($part.foes.Keys | Sort-Object)) { [void]$rows.Add('N.' + $k + '.' + ($part.foes[$k] -join '.')) }
    foreach ($k in ($others.Keys | Sort-Object)) { [void]$rows.Add('O.' + $k + '.' + ($others[$k] -join '.')) }
    if ($piece.Length -gt 0 -and $piece.Length + $head.Length -gt $MaxRecord - 400) { [void]$pieces.Add($piece.ToString()); [void]$piece.Clear() }
    [void]$piece.Append($head)
    foreach ($r in $rows) {
      if ($r -cnotmatch ('^' + $NumberRow + '$')) { continue }   # a number that cannot be (below nothing, say): without that row
      if ($piece.Length + $r.Length -gt $MaxRecord - 100) { [void]$pieces.Add($piece.ToString()); [void]$piece.Clear(); [void]$piece.Append($head) }
      [void]$piece.Append('_').Append($r)
    }
  }
  if ($piece.Length -gt 0) { [void]$pieces.Add($piece.ToString()) }
  $out = @()
  for ($i = 0; $i -lt $pieces.Count; $i++) {
    $body = 'P.' + ($i + 1) + '.' + $pieces.Count + '.' + $Version.Replace('.', '') + '.' + $LogVersion + $pieces[$i]
    $out += $CombatMark + (Check-Sum $body) + '.' + $body.Length + '.' + $body
  }
  return $out
}

# The logs with something new in them, oldest first. "combat.log.<sign>" holds how far a log was read, its size and
# time then, and the place its last line was in. The sign is made from the log's first line (the moment it was begun
# and the game's version), so a new log under an old name is a new one, and a copy of a log is the same one.
function Find-Logs($state) {
  $found = @{}
  $script:LogsSeen = 0; $script:LogsUnknown = 0; $script:LogsPlain = 0
  foreach ($game in $script:Games) {
    try { $files = Files-In (Find-Part $game.path 'Logs') 'WoWCombatLog*.txt' } catch { continue }
    foreach ($path in $files) {
      try {
        $i = New-Object System.IO.FileInfo($path)
        if ($i.LastWriteTimeUtc -lt [DateTime]::UtcNow.AddDays(-$LogDays)) { continue }
        $f = New-Object System.IO.FileStream($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read,
          ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
        try { $top = New-Object 'byte[]' 400; $n = $f.Read($top, 0, 400); $size = $f.Length } finally { $f.Close() }
      } catch { continue }
      $first = [System.Text.Encoding]::ASCII.GetString($top, 0, $n)
      $end = $first.IndexOf("`n")
      if ($end -lt 0 -or $first.Substring(0, $end) -notmatch 'COMBAT_LOG_VERSION,(\d+),ADVANCED_LOG_ENABLED,(\d),BUILD_VERSION,[\d.]+,PROJECT_ID,(\d+)\s*$') { continue }
      $version = $Matches[1]; $advanced = $Matches[2]
      if ($Matches[3] -ne $LogProject) { continue }   # another version of the game
      $script:LogsSeen++
      if ($version -ne $LogVersion) { $script:LogsUnknown++; continue }
      $sign = Short-Hash ([System.Text.Encoding]::ASCII.GetBytes($first.Substring(0, $end)))
      $was = @(([string]$state['combat.log.' + $sign]).Split(' ')) + @('', '', '', '')
      $from = [long]('0' + $was[0])
      $place = $was[3]
      if ($place -notmatch '^\d{1,5}$') { $place = '-' }
      if ($size -lt $from) { $from = 0; $place = '-' }   # shorter than it was: begun anew
      $time = $i.LastWriteTimeUtc.Ticks
      if ($from -gt 0 -and $was[1] -eq [string]$size -and $was[2] -eq [string]$time) { continue }
      if ($size -le $from) { continue }
      if ($found.ContainsKey($sign) -and $found[$sign].size -ge $size) { continue }   # the same log in two places: the longer one
      $found[$sign] = @{ sign = $sign; path = $path; from = $from; size = $size; time = $time; place = $place; advanced = $advanced -eq '1' }
      if ($advanced -ne '1') { $script:LogsPlain++ }
    }
  }
  return , @($found.Values | Sort-Object { $_.time })
}

function Waiting-Records($state) { return , @($state.Keys | Where-Object { $_ -like 'combat.todo.*' } | Sort-Object) }

# Reads what is new and keeps the records in the state file, together with how far each log was read: from then on
# nothing is counted twice, and nothing is lost when a send fails.
function Count-Logs($state, $logs) {
  $c = New-Count
  $left = $LogBudget
  $watch = [System.Diagnostics.Stopwatch]::StartNew()
  $read = 0
  foreach ($l in $logs) {
    if ($left -le 0) { break }
    if ($l.size - $l.from -gt 20MB) { Say ('Reading your combat log (' + [Math]::Round(($l.size - $l.from) / 1MB) + ' MB). This can take a minute.') }
    $c.me = ''; $c.place = $l.place; $c.key = ''; $c.day = ''
    $c.levels.Clear(); $c.ourFoes.Clear()
    $c.blow = 'SWING_DAMAGE'
    if ($l.advanced) { $c.blow = 'SWING_DAMAGE_LANDED' }
    try { $at = Read-Log $c $l.path $l.from $left } catch { continue }
    $left -= $at - $l.from
    $read += $at - $l.from
    $state['combat.log.' + $l.sign] = [string]$at + ' ' + $l.size + ' ' + $l.time + ' ' + $c.place
  }
  $n = 0
  foreach ($k in (Waiting-Records $state)) { $n = [int]$k.Substring(12) }
  foreach ($code in @(Make-Records $c)) {
    if (-not (Test-Numbers $code)) { throw 'the numbers did not pass the last look, so nothing of them is kept or sent' }
    $n++
    $state['combat.todo.' + $n.ToString('0000')] = $code
  }
  foreach ($k in @($state.Keys | Where-Object { $_ -like 'combat.log.*' })) {   # what is known of logs long gone
    $t = @(([string]$state[$k]).Split(' ')) + @('', '')
    if ([long]('0' + $t[2]) -lt [DateTime]::UtcNow.AddDays(-3 * $LogDays).Ticks) { $state.Remove($k) }
  }
  Write-State $statePath $state
  Say ('Combat log: ' + [Math]::Round($read / 1MB, 1).ToString($English) + ' MB read in ' + [Math]::Round($watch.Elapsed.TotalSeconds) + ' s, ' + $c.blows + ' blows of yours counted.')
}

# What was sent, in words, beside this program. It is made from the very text that was sent.
function Show-Numbers($codes) {
  $L = New-Object System.Collections.ArrayList
  [void]$L.Add('Combat numbers last sent by "Send my data", ' + [DateTime]::Now.ToString('d MMM yyyy, HH:mm', $English) + '. This is all of it.')
  [void]$L.Add('Spells, creatures and dungeons are numbers here, as they are in what is sent. Wowhead knows them by the same numbers.')
  foreach ($code in $codes) {
    foreach ($r in $code.Split([char[]]'.', 5)[4].Split('_')) {
      $f = $r.Split('.')
      if ($f[0] -eq 'M' -or $f[0] -eq 'T') {
        $spell = $f[2]; $hand = $f[3]
        if ($f[0] -eq 'T') { $spell = $f[3]; $hand = $f[4] }
        $way = 'spell ' + $spell
        if ($spell -eq '0') { $way = 'swings' }
        $way += @('', ' (over time)', ' (ranged)', ' (shield)', ' (off hand)')[[int]$hand]
        if ($f[0] -eq 'M') { $line = @('You: ', 'Your pet or totem: ')[[int]$f[1]] + $way + ' at level ' + $f[4] } else { $line = 'At you: creature ' + $f[1] + ', level ' + $f[2] + ', ' + $way }
        $said = @()
        for ($i = 0; $i -lt 24; $i++) { if ($f[$i + 5] -ne '0') { $said += $BlowFields[$i] + ' ' + $f[$i + 5] } }
        [void]$L.Add('  ' + $line + ': ' + ($said -join ', '))
      }
      elseif ($f[0] -eq 'P') { [void]$L.Add(''); [void]$L.Add('Part ' + $f[1] + ' of ' + $f[2] + ' (program ' + $f[3] + ', kind of log ' + $f[4] + ')') }
      elseif ($f[0] -eq 'D') { [void]$L.Add('Day ' + $f[1] + ', place ' + $f[2] + ', you are: ' + $f[3]) }
      elseif ($f[0] -eq 'F') { [void]$L.Add('  Fights alone ' + $f[1] + ' (' + $f[2] + ' s), with others ' + $f[3] + ' (' + $f[4] + ' s), longest ' + $f[5] + ' s, rests ' + $f[6] + ' (' + $f[7] + ' s), others in the group ' + $f[8]) }
      elseif ($f[0] -eq 'A') { [void]$L.Add('  Yourself, sums over ' + $f[1] + ' looks: attack power ' + $f[2] + ', spell power ' + $f[3] + ', armor ' + $f[4] + '; most health ' + $f[5] + ', item level ' + $f[6] + ', deaths ' + $f[7]) }
      elseif ($f[0] -eq 'C') { [void]$L.Add('  Casts of ' + @('yours', 'your pet or totem')[[int]$f[1]] + ', spell ' + $f[2] + ': ' + $f[3]) }
      elseif ($f[0] -eq 'H') { [void]$L.Add('  Healing of ' + @('yours', 'your pet or totem')[[int]$f[1]] + ', spell ' + $f[2] + @('', ' (over time)')[[int]$f[3]] + ': heals ' + $f[4] + ', critical ' + $f[5] + ', amount ' + $f[6] + ', too much ' + $f[7] + ', smallest ' + $f[8] + ', largest ' + $f[9]) }
      elseif ($f[0] -eq 'N') { [void]$L.Add('  Creature ' + $f[1] + ', level ' + $f[2] + ': killed ' + $f[3] + ', most health ' + $f[4] + ', most armor ' + $f[5] + ', kind of power ' + $f[6]) }
      elseif ($f[0] -eq 'O') { [void]$L.Add('  Others in the group, ' + $f[1] + ': players ' + $f[2] + ', damage ' + $f[3] + ', hits ' + $f[4] + ', criticals ' + $f[5] + ', misses ' + $f[6] + ', healing ' + $f[7] + ', damage taken ' + $f[8] + ', deaths ' + $f[9]) }
    }
  }
  [void]$L.Add(''); [void]$L.Add('The same, letter for letter as it was sent:')
  foreach ($code in $codes) { [void]$L.Add($code) }
  foreach ($dir in @($PSScriptRoot, [System.IO.Path]::GetDirectoryName($statePath))) {
    try { [System.IO.File]::WriteAllLines((Join $dir $NumbersName), [string[]]$L, $Utf8); return (Join $dir $NumbersName) } catch { }
  }
  return ''
}

function Tell-Numbers {
  Say ''
  Say 'One more thing you can help with, if you like. The guide''s author also works out which talents and gear are'
  Say 'worth it, and that needs real fights.'
  Say 'Numbers from your combat log: damage, hits, misses, by spell and creature. No names.'
  Say ('They are counted on ' + $ThisPC + '. The log itself is never sent, nor any line of it. With the numbers go the day, the')
  Say 'number of the dungeon or continent, and your class; other players of your group count only as one sum for each'
  Say 'class. They go to the same form as the quest data, so count them as public. Afterwards you find all that was'
  Say ('sent in "' + $NumbersName + '".')
}

# Asks once. Enter alone is a no. "Automatic sending on or off" asks again.
function Ask-Numbers($state) {
  Tell-Numbers
  $again = '"Automatic sending on or off"'
  if (Ask 'Send numbers from your combat log too?' 'n') {
    $state['combat'] = '1'
    Say ('Yes: numbers from your combat log are sent too. ' + $again + ' stops that again.')
  } elseif (-not $script:NoAnswer) {
    $state['combat'] = '0'
    foreach ($k in (Waiting-Records $state)) { $state.Remove($k) }
    Say ('No numbers from your combat log are sent. ' + $again + ' asks again, should you change your mind.')
  }
}

# The combat numbers in a run: asks for the yes when there is something to send and nobody was asked yet, counts,
# sends. Gives 'sent', 'waited', 'FAILED' or '' (nothing to do), with $script:CombatWhy as the words for it.
function Do-Combat($state) {
  $script:CombatWhy = ''
  if ($state['combat'] -eq '0' -or ($Auto -and $state['combat'] -ne '1')) { return '' }
  $logs = Find-Logs $state
  if ($script:LogsUnknown -gt 0) { Say 'Your combat log is of a newer kind than this program knows. Look for a newer version of this program.' }
  if ($state['combat'] -ne '1') {
    if ($script:LogsSeen -eq 0) { Say $NoLog; return '' }
    if ($logs.Count -eq 0) { return '' }
    Ask-Numbers $state
    Write-State $statePath $state
    if ($state['combat'] -ne '1') { return '' }
  }
  $last = 0
  [int]::TryParse([string]$state['combat.sent'], [ref]$last) | Out-Null
  if ($Auto -and $last -gt 0 -and $last -le $now -and $now - $last -lt $AutoEvery) { return 'waited' }
  $waiting = Waiting-Records $state
  if ($logs.Count -gt 0 -and $waiting.Count -lt $MaxWaiting) {
    Count-Logs $state $logs
    $waiting = Waiting-Records $state
  } elseif ($script:LogsSeen -eq 0 -and $waiting.Count -eq 0) { Say $NoLog }
  if ($script:LogsPlain -gt 0) { Say 'Your log has no levels in it. Turn on "Advanced Combat Logging" in the game''s options (System, Network) for better numbers.' }
  if (-not $script:Kept) { $script:CombatWhy = 'what was read could not be remembered'; return 'FAILED' }   # else the same would go again and again
  if ($waiting.Count -eq 0) {
    if ($script:LogsSeen -gt 0) { Say 'Combat numbers: nothing new to send.' }
    return ''
  }
  if ($Auto) { Wait-ForInternet ([System.Uri]$url) }
  $sent = @()
  $result = 'sent'
  foreach ($k in $waiting) {
    $code = [string]$state[$k]
    if (Test-Numbers $code) {   # looked at once more: the state file is a plain file
      if (-not (Send-Code $url $fld $code)) { $result = 'FAILED'; $script:CombatWhy = $script:WhyKept; Say ('Combat numbers: a part was not taken (' + $script:Why + ').'); break }
      $sent += $code
      $state['combat.sent'] = $now
    }
    $state.Remove($k)
    Write-State $statePath $state
    if (-not $script:Kept) { break }
  }
  if ($sent.Count -gt 0) {
    $shown = Show-Numbers $sent
    Say ('Combat numbers: ' + $sent.Count + ' part(s) sent. Thank you! No names are in them; read them yourself in')
    Say ('  ' + $shown)
  }
  if ($result -eq 'sent') {
    if ($sent.Count -eq 0) { return '' }
    $script:CombatWhy = [string]$sent.Count + ' part(s)'
  } else { Say 'Nothing is lost: run this again later.' }
  return $result
}

# ---------------------------------------------------------------- the places
# From its version 2.28.8 on the guide notes where the player stood when a creature one of their quests wants was in
# sight and the guide does not know the way it walks: the creature's name and number and up to 24 spots for each,
# without the time or the order. It leaves them in its saved file as codes of their own, in the field "uploadWalks"
# and never in "uploadCode": a version of this program that knows nothing of them (1.4.0 and older) reads that one
# field, and so never sends them.
# They say where the player has been, so they go only after a yes that named them. That yes is a line of its own in
# the notes, "walks": 1 yes, 0 no, no line while nobody was asked.
#   - Who is asked for the first time gets the one question for the quest data and the places, and its words name
#     both (Tell-Sending). A yes sets both lines.
#   - Who said yes with a version that knew nothing of the places is asked about them once (Ask-Walks): by hand only,
#     and only when there are places to send. Enter alone is a no. A run by itself never asks, and sends none
#     without that yes.
#   - "Automatic sending on or off" asks again, both ways.
# What was sent of them is remembered apart from the quest data: "walks.sent.<install>" and "walks.part.<install>",
# kept as "sent.<install>" and "part.<install>" are. None of these lines begins with "sent." or "part.": an older
# version that finds them in the notes keeps them and must not take them for its own, least of all for something
# that still waits to be sent.
function Tell-Walks {
  Say ''
  Say 'New with version 2.28.8 of the guide: some creatures your quests want walk around, and the guide does'
  Say 'not know their way. So it notes where you stood when you saw one: the creature''s name and number and'
  Say 'up to 24 spots for each, without the time or the order. These are places you have been. They go to'
  Say 'the same form as the quest data, so count them as public.'
}

function Places-Of($w) {   # "places for 3 creature(s)"
  if ([string]$w['creatures'] -eq '') { return 'places' }
  return 'places for ' + $w['creatures'] + ' creature(s)'
}

function Ready-Places($w) {
  Say ('Ready: install ' + $w['install'] + ', ' + (Places-Of $w) + ', ' + $w['size'] + ' characters in ' + $w['codes'].Count + ' part(s).')
}

# Asks. Enter alone is a no. "Automatic sending on or off" asks again. $ready: the places that wait for the answer.
function Ask-Walks($state, $ready = @()) {
  Tell-Walks
  foreach ($w in $ready) { Ready-Places $w }
  if ($Setup -and $state['walks'] -eq '1') { Say 'So far your answer is yes.' }
  if ($Setup -and $state['walks'] -eq '0') { Say 'So far your answer is no.' }
  $again = '"Automatic sending on or off"'
  if (Ask 'Send these places where you stood too?' 'n') {
    $state['walks'] = '1'
    Say ('Yes: these places are sent too. ' + $again + ' stops that again.')
    if ($Setup) { Say 'They go with the next send.' }
  } elseif (-not $script:NoAnswer) {
    $state['walks'] = '0'
    foreach ($k in @($state.Keys | Where-Object { $_ -like 'walks.part.*' })) { $state.Remove($k) }
    Say ('These places are not sent, and "Send my data" does not ask again. ' + $again + ' asks')
    Say 'again, should you change your mind.'
  }
}

# The places in a run, after the quest data: asks for their yes when nobody was asked yet (by hand only), and sends
# them. Gives 'sent', 'FAILED' or '' (none went), with $script:WalksWhy as the words for it.
function Do-Walks($state, $todo) {
  $script:WalksWhy = ''
  $todo = @($todo | Where-Object { $null -ne $_ })
  if ($todo.Count -eq 0 -or $state['consent'] -ne '1' -or $state['walks'] -eq '0') { return '' }
  if ($state['walks'] -ne '1') {
    if ($Auto) { return '' }
    Ask-Walks $state $todo
    Write-State $statePath $state
    if ($state['walks'] -ne '1') { return '' }
  }
  if (-not $script:Kept) { $script:WalksWhy = 'what is sent could not be remembered'; return 'FAILED' }   # else the same would go again and again
  $result = 'sent'
  $parts = 0
  foreach ($w in $todo) {
    $partKey = 'walks.part.' + $w['install']
    $taken = @(([string]$state[$partKey]).Split(' ') | Where-Object { $_ })
    $ok = $true
    $n = 0
    foreach ($code in $w['codes']) {
      $n++
      $sum = $code.Split('.')[2] + '.' + $code.Split('.')[3]   # a code's own checksum and length
      if ($taken -contains $sum) { continue }
      if (-not (Send-Code $url $fld $code)) {
        $ok = $false
        Say ('Install ' + $w['install'] + ', places: part ' + $n + ' of ' + $w['codes'].Count + ' was not taken (' + $script:Why + ').')
        break
      }
      $parts++
      $taken += $sum
      $state[$partKey] = $taken -join ' '
      Write-State $statePath $state
    }
    if ($ok) {
      $state['walks.sent.' + $w['install']] = (@($w['digest'], $now) + @($w['before'] | Select-Object -First 4)) -join ' '
      $state.Remove($partKey)
      Write-State $statePath $state
      Say ('Sent: install ' + $w['install'] + ', ' + (Places-Of $w) + ', ' + $w['codes'].Count + ' part(s). Thank you!')
    } else {
      $result = 'FAILED'
      $script:WalksWhy = $script:WhyKept
    }
  }
  if ($result -eq 'sent') { $script:WalksWhy = [string]$parts + ' part(s)' }
  return $result
}

# ---------------------------------------------------------------- sending
# Right after sign-in the internet is often not there yet: wait for it, two minutes at most. (Where the internet
# goes through a proxy this look finds nothing and the send is tried all the same.)
function Wait-ForInternet([System.Uri]$to) {
  for ($try = 0; $try -lt 8; $try++) {
    if ($try -gt 0) { Start-Sleep -Seconds $Wait }
    $c = New-Object System.Net.Sockets.TcpClient
    try { if ($c.ConnectAsync($to.Host, $to.Port).Wait(5000)) { return } } catch { } finally { $c.Close() }
  }
}

# One code, as one answer to the form. True only when the form took it: a redirect (a form that asks for a
# sign-in) or an error page is a failure, and the code is sent again next time.
function Send-Code([string]$url, [string]$field, [string]$code) {
  $status = 0
  try {
    $r = Invoke-WebRequest -Uri $url -Method Post -Body @{ $field = $code } -ContentType 'application/x-www-form-urlencoded' `
      -UseBasicParsing -TimeoutSec 90 -MaximumRedirection 0 -UserAgent 'Mozilla/5.0 (guide data uploader)' -ErrorAction Stop
    $status = [int]$r.StatusCode
    if ($status -ge 200 -and $status -lt 300) { return $true }
  } catch {
    if ($_.FullyQualifiedErrorId -match 'Redirect') { $status = 302 }
    elseif ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
    if ($status -eq 0) {
      $script:WhyKept = 'the form could not be reached'
      $script:Why = 'the form could not be reached, is the internet working? ' + $Says + $_.Exception.Message
      return $false
    }
  }
  $script:WhyKept = 'the form answered ' + $status
  if ($status -ge 300 -and $status -lt 400) { $script:WhyKept = 'the form is closed or wants a sign-in' }
  $script:Why = $script:WhyKept
  return $false
}

# ---------------------------------------------------------------- automatic sending
# Why automatic sending should not start from this folder, or '' when it may.
function Bad-Place {
  $sep = [string][System.IO.Path]::DirectorySeparatorChar
  $here = $script:Base + $sep
  $temp = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath()).TrimEnd($sep) + $sep
  $same = [System.StringComparison]::OrdinalIgnoreCase
  if ($Real -eq 'Linux') { $same = [System.StringComparison]::Ordinal }
  if ($here.StartsWith($temp, $same)) {
    return 'this folder is a temporary one that ' + @{ Windows = 'Windows'; Mac = 'the Mac'; Linux = 'the system' }[$OS] + ' empties'
  }
  if ($here -match '[\\/]Interface[\\/]AddOns[\\/]JartinsLevelingGuide[\\/]') {
    return 'this folder is inside the addon''s own folder, which is replaced when the addon is updated'
  }
  if ((Copy-Why $script:Base) -eq 'kept out') { return 'the Mac keeps programs that run in the background out of this folder' }
  return ''
}

function Shortcut-Path {
  $dir = $StartupDir
  if ($dir -eq '') { $dir = [Environment]::GetFolderPath('Startup') }
  return (Join $dir $ShortcutName)
}

# Makes, or takes away, what starts the part that stays at sign-in. True when that is done; else $script:Why says why not.
function Set-AutoStart([bool]$on, $state = $null) {
  if ($OS -ne 'Windows') { return (Set-Entry $on $state) }
  $lnk = Shortcut-Path
  try {
    if (-not $on) {
      if ([System.IO.File]::Exists($lnk)) { [System.IO.File]::Delete($lnk) }
      return $true
    }
    $bad = Bad-Place
    if ($bad -ne '') { $script:Why = $bad + '. Move it somewhere else, your Desktop for example'; return $false }
    $shell = New-Object -ComObject WScript.Shell
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = (Join $script:Base $LauncherName)
    $s.Arguments = '-Auto'
    $s.WorkingDirectory = $env:SystemRoot   # never this folder: it may be on the network
    $s.WindowStyle = 7   # minimised: it shows in the taskbar for a moment
    $s.Description = 'Sends the quest data the leveling guide collected to its author'
    $s.Save()
    return $true
  } catch {
    $script:Why = 'Windows says: ' + $_.Exception.Message
    return $false
  }
}

# ---------------------------------------------------------------- automatic sending on a Mac and on Linux: what starts it
# The system's own tools: launchctl on a Mac, systemctl on Linux, "id" and "cp". They are the only programs of the
# system this script runs, and only for automatic sending. None is ever run as an administrator. (In a test they
# are stand-ins in the "tools" folder of the made-up PC; where a test puts none there, the system has none.)
function Tool([string]$name) {
  if ($Look -ne '') {
    $t = Join (Join $Look 'tools') $name
    if ($OnWindows) { $t += '.cmd' }
    if ([System.IO.File]::Exists($t)) { return $t }
    return ''
  }
  foreach ($d in '/bin', '/usr/bin', '/usr/sbin', '/sbin') { if ([System.IO.File]::Exists($d + '/' + $name)) { return ($d + '/' + $name) } }
  try { return [string](@(Get-Command -Name $name -CommandType Application -ErrorAction Stop)[0].Source) } catch { return '' }
}

# A program and the words it is started with, for either PowerShell: PowerShell 7 hands the words over one by one,
# Windows PowerShell knows only one line of them.
function Start-Info([string]$file, [string[]]$words) {
  $start = New-Object System.Diagnostics.ProcessStartInfo($file)
  if ($PSVersionTable.PSEdition -eq 'Core') { foreach ($w in $words) { $start.ArgumentList.Add([string]$w) } }
  else { $start.Arguments = (@($words | ForEach-Object { Quoted $_ }) -join ' ') }
  $start.UseShellExecute = $false
  $start.CreateNoWindow = $true
  return $start
}

# Runs one of the system's tools and waits for it. Gives its exit status (127 when it is not there), and
# $script:Said is what it wrote.
function Run-Tool([string]$name, [string[]]$words, [int]$seconds = 60) {
  $script:Said = ''
  $t = Tool $name
  if ($t -eq '') { $script:Said = 'there is no ' + $name + ' here'; return 127 }
  try {
    $start = Start-Info $t $words
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $run = [System.Diagnostics.Process]::Start($start)
    $out = $run.StandardOutput.ReadToEndAsync()
    $err = $run.StandardError.ReadToEndAsync()
    if (-not $run.WaitForExit(1000 * $seconds)) {
      try { $run.Kill() } catch { }
      $script:Said = 'it gave no answer'
      return 124
    }
    $text = ''
    if ($out.Wait(5000)) { $text += $out.Result }
    if ($err.Wait(5000)) { $text += ' ' + $err.Result }
    $script:Said = ($text -replace '\s+', ' ').Trim()
    $code = $run.ExitCode
    $run.Dispose()
    return $code
  } catch {
    $script:Said = $_.Exception.Message
    return 127
  }
}

function User-Number {   # a Mac: the number launchd knows this user by ('' when it cannot be told)
  if ($null -eq $script:Uid) {
    $script:Uid = ''
    if ((Run-Tool 'id' @('-u')) -eq 0 -and $script:Said -match '^\d+$') { $script:Uid = $script:Said }
  }
  return $script:Uid
}

# The one file that tells the system to start the part that stays at sign-in.
#   A Mac:  Library/LaunchAgents/<$AgentName>.plist in the player's own folder: a "launch agent" of this user alone.
#   Linux:  .config/systemd/user/<$UnitName> in the player's home folder (or where XDG_CONFIG_HOME says): a systemd
#           user service. It is switched on by a link in "default.target.wants" beside it, which systemctl makes.
# Neither needs an administrator, and neither lies outside the player's own folder.
function Entry-Path {
  if ($OS -eq 'Mac') { return [System.IO.Path]::GetFullPath((Join $HomeDir ('Library/LaunchAgents/' + $AgentName + '.plist'))) }
  $config = Own-Env 'XDG_CONFIG_HOME'
  if ($config -eq '') { $config = Join $HomeDir '.config' }
  return [System.IO.Path]::GetFullPath((Join $config ('systemd/user/' + $UnitName)))
}

function Entry-Link { return (Join (Join ([System.IO.Path]::GetDirectoryName((Entry-Path))) 'default.target.wants') $UnitName) }   # Linux

# What a test gives its runs goes on to whatever they start.
function Test-Words {
  $w = @()
  if ($testing) {
    if ($Endpoint -ne '') { $w += @('-Endpoint', $Endpoint, '-Field', $Field) }
    if ($Look -ne '') { $w += @('-Look', $Look) }
    if ($System -ne '') { $w += @('-System', $System) }
    $w += @('-Wait', [string]$Wait)
    if ($Pace -ne '') { $w += @('-Pace', $Pace) }
  }
  return $w
}

# The PowerShell the file names: the one that runs this. When that one lies in this program's own folder (the start
# file fetched it there) and automatic sending starts from a copy, it is the copy's.
function Base-PowerShell([string]$dir) {
  $ps = Own-PowerShell
  if (-not (Same-Path $dir $PSScriptRoot) -and $ps.Length -gt $PSScriptRoot.Length -and (Inside $ps $PSScriptRoot)) {
    return (Join $dir $ps.Substring($PSScriptRoot.Length).TrimStart('/', '\'))
  }
  return $ps
}

# The words behind $EntryLine for the program in the folder $dir (see there). The part that stays is told where this
# program's notes are: the system starts it without this window's settings, and it has to find the same ones.
function Entry-Words([string]$dir) {
  $second = Entry-Path
  if ($OS -eq 'Linux') { $second = Entry-Link }
  return (@((Join $dir 'upload.ps1'), (Base-PowerShell $dir), (Entry-Path), $second, '-State', $statePath) + @(Test-Words))
}

# Why the file cannot name these words, or '' when it can. It is text, and a few letters would end a line or a word
# in it. (A made-up PC on Windows names its folders with \, so there that letter is let through.)
function Entry-Bad($words) {
  $odd = '["\\%$]'
  if ($OnWindows) { $odd = '["%$]' }
  foreach ($w in $words) {
    if ($w -match '[\x00-\x1f\x7f]') { return 'the name of a folder has a letter in it that cannot be written down' }
    if ($OS -eq 'Linux' -and $w -match $odd) { return 'the name of a folder has one of the letters " \ % $ in it, which a systemd user service cannot name' }
  }
  return ''
}

# The file's text for the program in the folder $dir.
function Entry-Text([string]$dir) {
  $words = @('/bin/sh', '-c', $EntryLine, 'sh') + @(Entry-Words $dir)
  if ($OS -eq 'Mac') {
    $L = @('<?xml version="1.0" encoding="UTF-8"?>',
      '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
      '<!-- Jartin''s Leveling Guide, the uploader: starts its automatic sending at sign-in. "Automatic sending on or off" in the uploader''s folder takes this file away. -->',
      '<plist version="1.0">', '<dict>', '  <key>Label</key>', ('  <string>' + $AgentName + '</string>'), '  <key>ProgramArguments</key>', '  <array>')
    foreach ($w in $words) { $L += ('    <string>' + ([string]$w).Replace('&', '&amp;').Replace('<', '&lt;').Replace('>', '&gt;') + '</string>') }
    $L += @('  </array>', '  <key>RunAtLoad</key>', '  <true/>', '  <key>ProcessType</key>', '  <string>Background</string>', '</dict>', '</plist>')
    return ($L -join "`n") + "`n"
  }
  $line = @()
  foreach ($w in $words) {
    if ($w -ceq $EntryLine) { $line += ("'" + $w.Replace('$', '$$') + "'") }   # systemd reads $$ as one $
    elseif ($w -match '^[A-Za-z0-9_./-]+$') { $line += $w }
    else { $line += ('"' + $w + '"') }
  }
  # (Description is the service's name as systemd shows it, in "Started ..." for one: a title, not a sentence.)
  $L = @('# Jartin''s Leveling Guide, the uploader: starts its automatic sending at sign-in.',
    '# "Automatic sending on or off" in the uploader''s folder takes this file away.',
    '[Unit]', 'Description=Jartin''s Leveling Guide uploader (automatic sending)', '',
    '[Service]', ('ExecStart=' + ($line -join ' ')), '', '[Install]', 'WantedBy=default.target')
  return ($L -join "`n") + "`n"
}

# Makes a folder. Gives the folders that were not there before, the deepest first, with | between them: what is
# made for automatic sending is taken away with it.
function Make-Dirs([string]$dir) {
  $made = @()
  $d = $dir
  while ($d -and -not [System.IO.Directory]::Exists($d)) { $made += $d; $d = [System.IO.Path]::GetDirectoryName($d) }
  [System.IO.Directory]::CreateDirectory($dir) | Out-Null
  return ($made -join '|')
}

function Drop-File([string]$path) { try { [System.IO.File]::Delete($path) } catch { } }
function Drop-Dir([string]$path) { try { [System.IO.Directory]::Delete($path) } catch { } }   # only a folder with nothing in it goes

# Only the player may read and write the file. (Apple's guide to launch agents: such a file must not be writable
# for the group or for others, "file mode set to 600 or 400". The file names the player's folders, and only the
# player's own launchd or systemd has to read it: so it is the same on Linux, where systemd's pages name no mode.)
function Own-Mode([string]$file) {
  if ($OnWindows) { return }
  try { [System.IO.File]::SetUnixFileMode($file, [System.IO.UnixFileMode]'UserRead, UserWrite') }   # PowerShell 7.3 and later
  catch { try { & chmod 600 $file 2>$null } catch { } }
}

# Can a file in the folder with the notes be held so that no second program gets it? That is how there is never more
# than one part that stays. On a Mac and on Linux such a hold is an agreement between programs, and a disk on the
# network may not keep it.
function Holds-Alone {
  $probe = $statePath + '.probe'
  $a = $null
  $b = $null
  try {
    $a = New-Object System.IO.FileStream($probe, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    try { $b = New-Object System.IO.FileStream($probe, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None) } catch { return $true }
    return $false
  } catch { return $false }
  finally {
    if ($b) { $b.Close() }
    if ($a) { $a.Close() }
    Drop-File $probe
  }
}

# Why automatic sending cannot be set up on this system at all, or '' when it can. (Never on Windows.)
function Auto-Missing {
  if ($OS -eq 'Windows') { return '' }
  if ($null -ne $script:Missing) { return $script:Missing }
  $script:Missing = ''
  if ($OS -eq 'Mac') {
    if ((Tool 'launchctl') -eq '' -or (User-Number) -eq '') { $script:Missing = 'this Mac has no launchctl, the program that starts things at sign-in' }
  } elseif ((Run-Tool 'systemctl' @('--user', 'show-environment')) -ne 0) {
    $script:Missing = 'this system has no systemd for your own programs (systemctl --user), which is what would start it at sign-in'
  }
  if ($script:Missing -eq '' -and -not (Holds-Alone)) {
    $script:Missing = 'the folder with this program''s notes is on a disk where a file cannot be held for one program alone (a network disk, most likely)'
  }
  return $script:Missing
}

# Makes the file (and on Linux has systemctl switch it on), or takes it away.
function Set-Entry([bool]$on, $state) {
  if ($null -eq $state) { $state = @{} }
  if (-not $on) { Remove-Entry $state; return $true }
  $script:Why = Auto-Missing
  if ($script:Why -ne '') { return $false }
  $bad = Bad-Place
  if ($bad -ne '') {
    $script:Why = $bad + '. Move it somewhere else, ' + @{ Mac = 'into your own folder for example (not into Desktop, Documents or Downloads)'; Linux = 'into your home folder for example' }[$OS]
    return $false
  }
  $bad = Entry-Bad (Entry-Words $script:Base)
  if ($bad -ne '') { $script:Why = $bad + '. Move this program''s folder, or give it a plainer name'; return $false }
  try {
    $path = Entry-Path
    $made = Make-Dirs ([System.IO.Path]::GetDirectoryName($path))
    $all = @(($made + '|' + [string]$state['autodirs']).Split('|') | Where-Object { $_ } | Select-Object -Unique)
    if ($all.Count -gt 0) { $state['autodirs'] = $all -join '|' }
    [System.IO.File]::WriteAllText($path, (Entry-Text $script:Base), $Utf8)
    Own-Mode $path
  } catch { $script:Why = $Says + $_.Exception.Message; return $false }
  if ($OS -eq 'Linux') {
    if ((Run-Tool 'systemctl' @('--user', 'daemon-reload')) -ne 0 -or (Run-Tool 'systemctl' @('--user', 'enable', $UnitName)) -ne 0) {
      $script:Why = $Says + $script:Said
      Remove-Entry $state
      return $false
    }
  }
  return $true
}

# Takes away what Set-Entry made: the file, on Linux the link that switches it on, and the folders that were made
# for them, when nothing else is in them.
function Remove-Entry($state) {
  $path = Entry-Path
  if ($OS -eq 'Linux') {
    $link = Entry-Link
    $was = [System.IO.File]::Exists($path) -or [System.IO.File]::Exists($link)
    if ($was) { Run-Tool 'systemctl' @('--user', 'disable', $UnitName) | Out-Null }
    Drop-File $link
    Drop-Dir ([System.IO.Path]::GetDirectoryName($link))   # (systemctl made it for the link; it goes only when nothing else is in it)
    Drop-File $path
    if ($was) { Run-Tool 'systemctl' @('--user', 'daemon-reload') | Out-Null }
  } else { Drop-File $path }
  foreach ($d in (@(([string]$state['autodirs']).Split('|') | Where-Object { $_ }) | Sort-Object -Property Length -Descending)) { Drop-Dir $d }
  $state.Remove('autodirs')
}

# The system starts the part that stays, in the same way as it does at sign-in: so what runs after a yes is what
# will run after the next sign-in. Gives the tool's exit status.
function System-Start {
  if ($OS -eq 'Linux') { return (Run-Tool 'systemctl' @('--user', 'restart', $UnitName)) }
  $domain = 'gui/' + (User-Number)
  Run-Tool 'launchctl' @('bootout', ($domain + '/' + $AgentName)) | Out-Null   # what launchd still knows of an earlier one; an error when it knows none
  for ($try = 0; ; $try++) {
    $code = Run-Tool 'launchctl' @('bootstrap', $domain, (Entry-Path))
    if ($code -eq 0 -or $try -ge 4) { return $code }
    Start-Sleep -Milliseconds 1000   # (launchd may still be busy with the one that was ended)
  }
}

# Another version of this program lies in this one's place: the system starts the part that stays anew. That ends
# the one that asks for it, so it is the last thing that one does.
function System-Restart {
  if ($OS -eq 'Linux') { Run-Tool 'systemctl' @('--user', 'restart', '--no-block', $UnitName) | Out-Null }
  else { Run-Tool 'launchctl' @('kickstart', '-k', ('gui/' + (User-Number) + '/' + $AgentName)) | Out-Null }
}

function Forget-Job {   # a Mac: launchd forgets what it was told to start
  Run-Tool 'launchctl' @('bootout', ('gui/' + (User-Number) + '/' + $AgentName)) | Out-Null
}

# The copy of this program beside its notes goes with automatic sending: a Mac's in the Library, Windows' in
# %LOCALAPPDATA%\JartinsLevelingGuide\Uploader. The folder this runs from goes only when the part that stays asks
# for it, at its own end: a window that was started in that folder cannot take it away (on Windows its start file
# would break off in the middle, and the folder would stay, empty).
# On Windows only a copy this program made goes (Copy-Marked), or one the player was asked about and said yes to
# ($asked: see Tell-Copy). And of that only what this program puts there, file by file and by name, and then the
# folder when it is empty: nothing is looked for inside it, so nothing that lies deeper and nothing a link leads
# to is ever touched, and neither are the notes beside it. (The start files' old names are among them: version
# 1.4.1 and older put them there, and a newer version that copies itself into that folder leaves them where they are.)
# $script:CopyLeft says afterwards why the folder is still there, when it is: 'other' (something lies in it that
# this program did not put there; what it did put there is gone), or what Windows said.
function Remove-Copy([bool]$own, [bool]$asked = $false) {
  $script:CopyLeft = ''
  $dir = Local-Dir
  if ($OS -eq 'Linux' -or ((Inside $PSScriptRoot $dir) -and -not $own)) { return }
  if ($OS -eq 'Mac') {
    try { if ([System.IO.Directory]::Exists($dir)) { [System.IO.Directory]::Delete($dir, $true) } } catch { }
    return
  }
  if (-not $asked -and -not (Copy-Marked)) { return }
  $mark = Join $dir $CopyMark
  for ($try = 0; $try -lt 4; $try++) {   # (the part that stays has only just ended, and may still be on its way out)
    $script:CopyLeft = ''
    try {
      # a folder that only leads to another one (a link) is nobody's copy
      if ([int][System.IO.File]::GetAttributes($dir) -band [int][System.IO.FileAttributes]::ReparsePoint) { $script:CopyLeft = 'it is a link to another folder'; return }
      foreach ($n in @('upload.ps1', $LauncherName, $SwitchName, $OldLauncher, $OldSwitch, 'README.txt', 'LICENSE', $NumbersName)) {
        $f = Join $dir $n
        if ([System.IO.File]::Exists($f)) { [System.IO.File]::SetAttributes($f, [System.IO.FileAttributes]::Normal); [System.IO.File]::Delete($f) }
      }
      # the file that says "this is a copy" goes last: while anything of the copy is left, it is known as one
      if ([System.IO.File]::Exists($mark)) { [System.IO.File]::SetAttributes($mark, [System.IO.FileAttributes]::Normal); [System.IO.File]::Delete($mark) }
      if (@([System.IO.Directory]::GetFileSystemEntries($dir)).Count -gt 0) { $script:CopyLeft = 'other'; return }
      [System.IO.Directory]::Delete($dir)
    } catch { $script:CopyLeft = $_.Exception.Message }
    if (-not [System.IO.Directory]::Exists($dir)) { $script:CopyLeft = ''; return }
    Start-Sleep -Milliseconds 400
  }
  if ($script:CopyLeft -eq '') { $script:CopyLeft = 'Windows did not say why' }
  # Not all of it went. The folder stays known as this program's copy, so that the next no takes the rest.
  try { if (-not [System.IO.File]::Exists($mark)) { Mark-Copy $dir } } catch { }
}

# Windows: is the folder beside the notes a copy this program made? Copy-Program puts the file $CopyMark into it,
# after the player's yes to keeping a copy there. (Version 1.2.1 and older left no such file. A copy of theirs
# cannot be told from a folder the player put there, so it goes only after a yes of its own: see Tell-Copy.)
function Copy-Marked {
  try { return [System.IO.File]::Exists((Join (Local-Dir) $CopyMark)) } catch { return $false }
}

function Mark-Copy([string]$dir) {
  $text = "This folder is a copy of the uploader of Jartin's Leveling Guide. The uploader made it itself, with your yes,`r`n" +
    "because the folder you unpacked lies on the network: automatic sending starts from this copy.`r`n" +
    "`"$SwitchName`" in the folder you unpacked, with a no, deletes this copy again.`r`n"
  [System.IO.File]::WriteAllText((Join $dir $CopyMark), $text, $Utf8)
}

# Windows: is a run of this program going right now? (Every run but the part that stays holds "<state file>.lock".)
function Run-Going {
  $lock = $statePath + '.lock'
  if (-not [System.IO.File]::Exists($lock)) { return $false }
  try {
    (New-Object System.IO.FileStream($lock, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::ReadWrite)).Close()
    return $false
  } catch { return [System.IO.File]::Exists($lock) }   # it cannot be opened and is there: a run holds it
}

# Windows, after a no to automatic sending: the copy on this PC goes too. $script:CopySaid keeps what became of
# it, for Tell-Copy. $ended: the part that stays has ended.
function End-Copy([bool]$ended) {
  $script:CopySaid = ''
  $dir = Local-Dir
  if (-not [System.IO.Directory]::Exists($dir)) { return }
  if (-not (Copy-Marked)) {
    # Not known as this program's own: an older version made it, or the player put it there. The window asks
    # about it (Tell-Copy), unless this very window runs from it.
    if ((Version-In $dir) -and -not (Inside $PSScriptRoot $dir)) { $script:CopySaid = 'older' }
    return
  }
  if (Inside $PSScriptRoot $dir) { $script:CopySaid = 'own'; return }
  if (-not $ended) {   # the part that stays is still busy: it does it at its own end, or this run at its end (Finish)
    $script:CopySaid = 'later'
    $script:CopyLater = $true
    return
  }
  Remove-Copy $false
  $script:CopySaid = 'gone'
  if ($script:CopyLeft -ne '') { $script:CopySaid = $script:CopyLeft }
}

# Windows: what became of the copy on this PC when automatic sending was switched off, in the window's words.
# About a copy that this version cannot know as its own it asks here, and only a typed yes deletes it: Enter
# alone, no answer and a window that was closed leave it. (Only a window asks. The start at sign-in and the part
# that stays never come here, and Remove-Copy takes no such copy from them.)
function Tell-Copy {
  $said = $script:CopySaid
  $script:CopySaid = ''
  if ($said -eq '') { return }
  if ($said -eq 'gone') { Say 'The copy of this program on this PC was deleted too:' }
  elseif ($said -eq 'other') {
    Say 'The copy of this program on this PC was deleted too. Its folder stays, because something lies in it that this'
    Say 'program did not put there:'
  }
  elseif ($said -eq 'later') { Say 'The copy of this program on this PC is deleted when that part has ended:' }
  elseif ($said -eq 'own') {
    Say 'This window was started in the copy of this program on this PC, and a window cannot delete the folder it runs'
    Say 'from. Delete that folder yourself when this window is closed, or answer no once more in the folder you unpacked:'
  }
  elseif ($said -eq 'older') {
    Say 'An older copy of this program lies in'
    Say ('  ' + (Local-Dir))
    Say 'An older version of this program put it there, or you did: this version cannot tell which.'
    if (Ask 'Delete it too?' 'n') {
      Remove-Copy $false $true
      if ($script:CopyLeft -eq '') { Say 'It was deleted.' }
      elseif ($script:CopyLeft -eq 'other') { Say 'It was deleted. Its folder stays, because something lies in it that this program does not put there.' }
      else { Say ('It could not be deleted (' + $script:CopyLeft + '). Delete that folder yourself, or answer no once more.') }
    } else {
      Say 'The older copy stays where it is. The next no to automatic sending asks about it again.'
    }
    return
  }
  else {
    Say ('The copy of this program on this PC could not be deleted (' + $said + ').')
    Say 'Delete that folder yourself, or answer no once more:'
  }
  Say ('  ' + (Local-Dir))
}

# Is automatic sending switched off, as far as this program's notes can be read? (Notes that are gone say so too.)
function Switched-Off {
  if (-not [System.IO.File]::Exists($statePath)) { return $true }
  try { [void](Read-Shared $statePath) } catch { return $false }
  return ((Read-State $statePath)['auto'] -ne '1')
}

# When automatic sending is on, the file has to be there, lead to this copy and to this PowerShell, and on Linux be
# switched on.
function Repair-Entry($state) {
  $path = Entry-Path
  $what = ''
  if (-not [System.IO.File]::Exists($path)) { $what = 'was gone' }
  else {
    $has = ''
    try { $has = [System.IO.File]::ReadAllText($path, $Utf8) } catch { }
    if ($has -cne (Entry-Text $script:Base)) { $what = 'led to another copy of this program, or to another PowerShell' }
    elseif ($OS -eq 'Linux' -and -not [System.IO.File]::Exists((Entry-Link))) { $what = 'was switched off' }
  }
  if ($what -eq '') { Tell-Idle $state; return }
  $name = @{ Mac = 'its file in Library/LaunchAgents'; Linux = 'its systemd user service' }[$OS]
  if (Set-AutoStart $true $state) {
    Say ('Automatic sending is on, but ' + $name + ' ' + $what + '. Repaired: it starts ' + @('this copy', 'the copy in your Library')[[int](-not (Same-Path $script:Base $PSScriptRoot))] + ' now.')
    $state['autoseen'] = $now
  } else {
    Say ('Automatic sending does not work: ' + $name + ' ' + $what + ', and no new one was made (' + $script:Why + ').')
  }
  Say ''
}

# Windows marks files that came from the internet and may ask before it starts them, at every sign-in too.
function Tell-Mark {
  if ($OS -ne 'Windows') { return }
  $mark = $null
  try { $mark = Get-Item -LiteralPath (Join $script:Base $LauncherName) -Stream Zone.Identifier -ErrorAction SilentlyContinue } catch { }
  if ($mark) {
    Say 'Windows may ask at each sign-in whether to run it, because it came from the internet. To stop that: right-click'
    Say ('"' + $LauncherName + '" in this folder, choose Properties, tick Unblock, then OK.')
  }
}

# When automatic sending is on, its shortcut has to lead to this copy. A copy that was moved, or that went away
# with an old version of the addon, leaves one that leads nowhere, and Windows says nothing about it.
function Repair-AutoStart($state) {
  if ($Auto -or $state['auto'] -ne '1') { return }
  Choose-Home $state
  if ($OS -ne 'Windows') { Repair-Entry $state; return }
  $lnk = Shortcut-Path
  $leads = ''
  if ([System.IO.File]::Exists($lnk)) {
    try { $leads = [string](New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath } catch { }
    if ($leads -ieq (Join $script:Base $LauncherName)) { Tell-Idle $state; return }
    $what = 'led to a folder that is gone'
    if ($leads -ne '' -and [System.IO.File]::Exists($leads)) { $what = 'led to another copy of this program' }
    # (this very folder, by the name the start file had up to 1.4.1, whether or not that file is still there)
    if ($leads -ieq (Join $script:Base $OldLauncher)) { $what = 'led to the old name of its start file' }
  } else {
    $what = 'was gone'
  }
  if (Set-AutoStart $true) {
    Say ('Automatic sending is on, but its Startup shortcut ' + $what + '. Repaired: it starts ' + @('this copy', 'the copy on this PC')[[int]($script:Base -ine $PSScriptRoot)] + ' now.')
    $state['autoseen'] = $now
    Tell-Mark
  } else {
    Say ('Automatic sending does not work: its Startup shortcut ' + $what + ', and no new one was made (' + $script:Why + ').')
  }
  Say ''
}

# The shortcut is right and still nothing has run by itself for a week: say what can hold it back. "autoseen" is
# when the last automatic run was, or when the shortcut was made.
function Tell-Idle($state) {
  $seen = 0
  if (-not [int]::TryParse([string]$state['autoseen'], [ref]$seen)) { $state['autoseen'] = $now; return }
  if ($now - $seen -lt 7 * 86400 -or (Read-Watch)) { return }
  if ($OS -eq 'Windows') {
    Say ('Automatic sending is on, but it has not run by itself since ' + (When $seen) + '. It runs when you sign in to')
    Say 'Windows; waking the PC from sleep is not enough. If you did sign in since then: open Task Manager, Startup apps, and'
    Say 'see that "Send my data" is not disabled there.'
    Tell-Mark
  } elseif ($OS -eq 'Mac') {
    Say ('Automatic sending is on, but it has not run by itself since ' + (When $seen) + '. It starts when you sign in to')
    Say 'this Mac; waking it from sleep is not enough. If you did sign in since then: open System Settings, General, Login'
    Say 'Items, and see that "sh" is allowed in the background there.'
  } else {
    Say ('Automatic sending is on, but it has not run by itself since ' + (When $seen) + '. It starts when you sign in;')
    Say 'waking the computer from sleep is not enough. If you did sign in since then, this line in a terminal tells what'
    Say ('the system has to say about it:  systemctl --user status ' + $UnitName)
  }
  Say ''
}

# What is sent and where it goes: said before the one question without whose yes nothing is ever sent. That question
# is for the quest data and for the places (see "the places"), so these words name both. $walks: what the notes say
# about the places; after a no to them ('0') the words say that they are not sent, and the yes is not one to them.
function Tell-Sending([string]$hostName, [string]$walks = '') {
  $at = ''
  if ($hostName -ne '') { $at = ' at ' + $hostName }
  Say 'This sends the data the guide collected to the guide''s author, to make the guide better for everyone:'
  Say 'quest givers, turn-in NPCs, quest levels, objective spots, flight masters and flight paths, docks, zone'
  Say 'map placement, dungeon drops, and with newer versions of the guide innkeepers and where you picked up a'
  Say 'quest whose giver the game does not name. Yours, and what other copies of the guide passed to yours in'
  Say 'game, under random install ids. No character names, account names, chat, gear or passwords.'
  Say ''
  if ($walks -eq '0') {
    Say 'Not sent, because you said no to them: the places where you stood when you saw a creature that walks'
    Say 'around. "Automatic sending on or off" asks again.'
  } else {
    Say 'With version 2.28.8 of the guide or newer, places too: where you stood when you saw a creature one of'
    Say 'your quests wants and whose way the guide does not know (its name and number, up to 24 spots for each,'
    Say 'without the time or the order). These are places you have been. They go to the same form as the quest'
    Say 'data, so count them as public. A yes below is a yes to them too.'
    Say ('To send the rest without them: answer n here. Then start "' + $SwitchName + '",')
    Say ('answer n to sending by itself and n to the places, and start "' + $LauncherName + '" again.')
  }
  Say ''
  Say ('It goes to a form' + $at + ' that the author owns. The answers are kept in a sheet that can be read')
  Say 'by anyone who has its address, so count the data as public. The site sees your internet address, as any'
  Say 'web page does; the author does not.'
  Say ''
}

function Form-Host {   # the site the form is on, as the player is told it
  $u = $Endpoint
  if ($u -eq '') { $u = $FormUrl }
  try { return [string]([System.Uri]$u).Host } catch { return '' }
}

# Switches automatic sending off: the notes say so, what starts it at sign-in is taken away, and the part that stays
# is told to end. $true when nothing of it runs any more; $false when it is still busy with a send (then it ends,
# and on a Mac and on Linux takes away the rest, as soon as that is done).
function End-AutoStart($state) {
  # a Mac and Linux: what was set up goes as well, the file that starts it and on a Mac the copy in the Library
  $had = ($OS -ne 'Windows') -and ($state['auto'] -eq '1' -or [System.IO.File]::Exists((Entry-Path)) -or (Read-Watch))
  if ($OS -eq 'Windows') { Set-AutoStart $false | Out-Null }
  $state['auto'] = '0'
  Write-State $statePath $state
  $ended = [bool](Stop-Watch)
  if ($OS -eq 'Windows') { End-Copy $ended }   # the copy on this PC goes too
  if ($OS -ne 'Windows') {
    Set-AutoStart $false $state | Out-Null
    Write-State $statePath $state
    if ($ended) {   # (one that is still busy does all this itself, when it is done)
      if ($OS -eq 'Mac') {
        if ($had) { Forget-Job }
        Remove-Copy $false
      }
      Drop-File (Watch-Hold)
      Drop-File (Watch-End)   # (one that was told to end and was then ended by force has left it)
    }
  }
  return $ended
}

function Ask-AutoStart($state) {
  Say ''
  $miss = Auto-Missing
  if ($miss -ne '') {   # (never on Windows) nothing is asked, and nothing is kept about it: it is looked at anew each time
    Say ('Sending by itself after you play is not possible here: ' + $miss + '.')
    Say 'Start this program after you have played.'
    return
  }
  if ($OS -eq 'Windows') {
    Say 'This program can send by itself after you play. For that it stays running in the background, from sign-in to'
    Say 'Windows on: it watches the guide''s saved file, and when the game has written it (at each logout and /reload) it'
    Say ('sends what is new. It is started by a shortcut in your Startup folder, and Task Manager lists it as "' + $ShellName + '".')
    Say ('"' + $SwitchName + '" in this folder ends it at once.')
  } elseif ($OS -eq 'Mac') {
    Say 'This program can send by itself after you play. For that it stays running in the background, from sign-in to'
    Say 'this Mac on: it watches the guide''s saved file, and when the game has written it (at each logout and /reload) it'
    Say 'sends what is new. It is started by one small file in Library/LaunchAgents in your own folder, and Activity'
    Say 'Monitor lists it as "pwsh". The Mac may tell you that "sh" was added to what runs in the background: that is this.'
    Say ('"' + $SwitchName + '" in this folder ends it at once and takes that file away again.')
  } else {
    Say 'This program can send by itself after you play. For that it stays running in the background, from sign-in on:'
    Say 'it watches the guide''s saved file, and when the game has written it (at each logout and /reload) it sends what'
    Say 'is new. It is started by a systemd user service: one small file in .config/systemd/user in your home folder. No'
    Say 'administrator is needed for it, and the system lists it as "pwsh".'
    Say ('"' + $SwitchName + '" in this folder ends it at once and takes that file away again.')
  }
  if (Ask 'Send new data by itself after you play?') {
    # Nothing is ever sent without the yes to sending itself. "Send my data" asks for it when it has something to
    # send. Whoever switches automatic sending on before that is asked here: else the part that stays would have
    # nothing it may send, and the player would never be told.
    if ($state['consent'] -ne '1') {
      $script:AskedFirst = $true   # its words name the places: this window asks about them once more only after a no to them (see -Setup)
      Say ''
      Say 'Before it can send by itself, the one question this program asks before it sends anything:'
      Tell-Sending (Form-Host) ([string]$state['walks'])
      if (-not (Ask 'Send it, whenever the guide has something new?')) {
        if ($state['auto'] -eq '1' -or (Read-Watch)) { End-AutoStart $state | Out-Null; Tell-Copy }   # what was set up without that yes goes
        # ("auto" goes from the notes, so that "Send my data" asks about automatic sending again. Not while a part
        # that was still busy has the copy on this PC to delete: it does that only when the notes say off.)
        if (-not $script:CopyLater) { $state.Remove('auto') }
        Write-State $statePath $state
        Say 'Automatic sending stays off: nothing is sent without your yes to that. "Send my data" asks again when it'
        Say 'has something to send.'
        return
      }
      $state['consent'] = '1'
      if ($state['walks'] -ne '0') { $state['walks'] = '1' }   # the one question is for both: its words named the places
      Write-State $statePath $state
    }
    Choose-Home $state
    if (Set-AutoStart $true $state) {
      $state['auto'] = '1'
      $state['autoseen'] = $now
      Write-State $statePath $state   # the one that stays looks for this
      if ($OS -eq 'Mac' -and -not (Same-Path $script:Base $PSScriptRoot)) {
        Say 'Automatic sending is on. It runs from the copy in your Library, and goes on when this folder is moved or'
        Say ('deleted: to end it, use "' + $SwitchName + '".')
      } else {
        Say ('Automatic sending is on. Leave this folder where it is; if you move it, run "' + $LauncherName + '" once.')
        if ($OS -ne 'Windows' -and (Inside (Base-PowerShell $script:Base) $script:Base)) {
          Say 'PowerShell 7 lies in this folder too (the folder "powershell-..."), and automatic sending needs it there.'
        }
      }
      Tell-Mark
      if (-not $testing -or $Pace -ne '') {
        $w = Read-Watch
        if ($w -and (-not (Same-Path $w['dir'] $script:Base) -or $w['version'] -ne [string](Version-In $script:Base))) { Stop-Watch | Out-Null; $w = $null }
        if ($w -or (Start-Watch $script:Base)) { $state['watched'] = '1'; Say 'It is running now, in the background.' }
        else { Say ('It could not be started now (' + $script:Why + '). It starts at your next ' + $SignIn + '.') }
      }
    } else {
      if ($OS -eq 'Windows') { Say ('Automatic sending stays off: no Startup shortcut was made (' + $script:Why + ').') }
      else { Say ('Automatic sending stays off: ' + $script:Why + '.') }
      $state.Remove('auto')
    }
  } else {
    if (End-AutoStart $state) { Say ('Automatic sending is off, and nothing of it is running. Run "' + $LauncherName + '" whenever you like.') }
    else { Say 'Automatic sending is off. The part in the background is still busy and ends as soon as it is done.' }
    Tell-Copy
  }
}

# ---------------------------------------------------------------- automatic sending: the part that stays running
# One small process of this same script, started at sign-in by the Startup shortcut (through -Auto) and at once when
# automatic sending is switched on. (On a Mac and on Linux the system itself starts it both times, as its file in
# Library/LaunchAgents or its systemd user service says.) It watches one thing: the time and size of the guide's saved file, which the game
# writes at every /reload and at logout. When that changed and has stood still for some seconds, it starts one
# ordinary run (-Auto -Watched), which reads the file, sends what is new (with the yes for them, the combat numbers
# too) and ends. So nothing heavy stays in memory. After a send it waits two minutes, so that several /reloads in a
# row become one more send; after a failed one it tries again after longer and longer pauses, an hour at most.
# While it runs it holds "<state file>.watch" open, so there is never a second one, and that file says when it last
# looked. It ends when automatic sending is switched off, when this program is gone, or was replaced by another
# version (which it then starts). (On a Mac and on Linux "gone" means deleted or moved away; while only the disk it
# lies on is away, it waits for it: see Program-Deleted.)
# Two things Windows gives it have no like on a Mac and on Linux, so there it has its own:
#   - Holding a file open keeps no second program from opening it there, unless both ask for the file for
#     themselves alone. So it holds a second, empty file that way, "<state file>.watch.one", and whoever wants to
#     know whether one is running tries to get that file.
#   - There is no bell two programs can share by a name. So "end now" is said with a file, "<state file>.watch.end",
#     which it looks for every half second while it waits, and takes away when it ends.
function Watch-Path { return ($statePath + '.watch') }
function Watch-Hold { return ($statePath + '.watch.one') }
function Watch-End { return ($statePath + '.watch.end') }

function Watch-Bell {   # Windows: what "end now" is said with
  return 'Local\JartinsLevelingGuide-' + (Short-Hash ([System.Text.Encoding]::UTF8.GetBytes($statePath.ToLowerInvariant())))
}

# Waits, and gives $true as soon as the part that stays is told to end.
function Wait-Bell($bell, [int]$seconds) {
  if ($bell) { return $bell.WaitOne(1000 * $seconds) }
  $clock = [System.Diagnostics.Stopwatch]::StartNew()
  while ($true) {
    if ([System.IO.File]::Exists((Watch-End))) { return $true }
    if ($clock.Elapsed.TotalSeconds -ge $seconds) { return $false }
    Start-Sleep -Milliseconds 500
  }
}

# What the running one wrote about itself, or $null when none is running.
function Read-Watch {
  $path = Watch-Path
  for ($try = 0; ; $try++) {
    if (-not [System.IO.File]::Exists($path)) { return $null }
    try {   # nobody holds it: left over from a PC that went off
      if ($OS -eq 'Windows') {
        (New-Object System.IO.FileStream($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)).Close()
        [System.IO.File]::Delete($path)
      } else {   # (there it is the file beside it that is held: see Watch-Hold. While this has it, no part that stays can begin.)
        $probe = New-Object System.IO.FileStream((Watch-Hold), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
        try { [System.IO.File]::Delete($path) } finally { $probe.Close() }
      }
      return $null
    } catch { }
    $w = @{}
    try {   # of a word that stands in it twice the first counts: behind the text there can be the rest of a longer, older one
      foreach ($line in (Read-Shared $path).Split("`n")) {
        $i = $line.IndexOf('=')
        if ($i -gt 0 -and -not $w.ContainsKey($line.Substring(0, $i))) { $w[$line.Substring(0, $i)] = $line.Substring($i + 1).Trim() }
      }
    } catch { }
    # Somebody holds the file and nothing is in it yet: the one that holds it has just begun, and is about to write.
    # So it is looked at again for a moment before that is taken for all there is to know.
    if ($w['pid'] -or $try -ge 10) { return $w }
    Start-Sleep -Milliseconds 150
  }
}

function Quoted([string]$text) { return '"' + $text.TrimEnd('\') + '"' }

# The same word by word, as a Mac and Linux start it: there the run is told where this program's notes are, as the
# part that stays was told. (PowerShell 7 knows -ExecutionPolicy and -WindowStyle on Windows only; they are here
# for a made-up Mac or Linux on Windows.)
function Own-Words([string]$dir, [string[]]$rest) {
  $w = @('-NoProfile')
  if ($OnWindows) { $w += @('-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden') }
  return ($w + @('-File', (Join $dir 'upload.ps1')) + $rest + @('-State', $statePath) + @(Test-Words))
}

# How this script is started again on Windows. (In a test the test's own arguments go along.)
function Own-Arguments([string]$dir, [string]$rest) {
  $a = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ' + (Quoted (Join $dir 'upload.ps1')) + ' ' + $rest
  if ($testing) {
    if ($Endpoint -ne '') { $a += ' -Endpoint ' + (Quoted $Endpoint) + ' -Field ' + (Quoted $Field) }
    if ($Look -ne '') { $a += ' -Look ' + (Quoted $Look) }
    $a += ' -State ' + (Quoted $script:State) + ' -StartupDir ' + (Quoted $StartupDir) + ' -Wait ' + $Wait + ' -Pace ' + $Pace
  }
  return $a
}

# The PowerShell that runs the part that stays and its sends: Windows' own, as the two .cmd files use it. When this
# script runs in PowerShell 7 (on a Mac and on Linux always), it is that one.
# On a Mac and on Linux the start file says which PowerShell it started, by the name it found it under (JLG_PWSH).
# That name stays good when PowerShell is updated; the place the program itself lies in may not (a snap, for one,
# puts every version into a folder of its own).
function Own-PowerShell {
  if ($PSVersionTable.PSEdition -eq 'Core') {
    $told = [string]$env:JLG_PWSH
    if (-not $OnWindows -and $env:JLG_LAUNCHER -and $told.StartsWith('/') -and [System.IO.File]::Exists($told)) { return $told }
    try { return [System.Diagnostics.Process]::GetCurrentProcess().MainModule.FileName } catch { }
  }
  return (Join $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe')
}

function Launch-Watch([string]$dir) {
  Start-Process -FilePath (Own-PowerShell) -ArgumentList (Own-Arguments $dir '-Watch') -WindowStyle Hidden -WorkingDirectory $env:SystemRoot
}

# Starts the one that stays. True when it runs a moment later.
function Start-Watch([string]$dir) {
  if ($testing -and $Pace -eq '') { return $false }   # a test that did not ask for it gets none
  if ($OS -eq 'Windows') {
    try { Launch-Watch $dir } catch { $script:Why = 'Windows says: ' + $_.Exception.Message; return $false }
  } elseif ((System-Start) -ne 0) {   # a Mac and Linux: the system starts it, from the folder its file names
    $script:Why = $Says + $script:Said
    return $false
  }
  $clock = [System.Diagnostics.Stopwatch]::StartNew()
  for ($i = 0; $i -lt 80 -and $clock.Elapsed.TotalSeconds -lt 40; $i++) {
    Start-Sleep -Milliseconds 250
    $w = Read-Watch
    if ($w -and $w['looked']) { return $true }
  }
  $script:Why = 'it did not start'
  return $false
}

# Ends it, and waits until it has ended. It finishes a send it is in the middle of.
function Stop-Watch {
  if (-not (Read-Watch)) { return $true }
  if ($OS -eq 'Windows') {
    try { $bell = [System.Threading.EventWaitHandle]::OpenExisting((Watch-Bell)); $bell.Set() | Out-Null; $bell.Close() } catch { }
  } else {
    try { [System.IO.File]::WriteAllText((Watch-End), 'end now', $Utf8) } catch { }
  }
  $clock = [System.Diagnostics.Stopwatch]::StartNew()
  for ($i = 0; $i -lt 80 -and $clock.Elapsed.TotalSeconds -lt 40; $i++) {
    if (-not (Read-Watch)) {
      if ($OS -ne 'Windows') { Drop-File (Watch-End) }   # (one that was ended by force meanwhile has left it)
      return $true
    }
    Start-Sleep -Milliseconds 250
  }
  return $false
}

function File-Sign([string]$path) {   # time and size; '' when it cannot be seen
  try { $i = New-Object System.IO.FileInfo($path); if ($i.Exists) { return [string]$i.LastWriteTimeUtc.Ticks + ' ' + $i.Length } } catch { }
  return ''
}

function Sign-Of($files) {
  $all = @($files | Sort-Object | ForEach-Object { $_ + ' ' + (File-Sign $_) }) -join '|'
  if ($all -eq '') { return '' }
  return Short-Hash ([System.Text.Encoding]::UTF8.GetBytes($all))
}

function Last-Sent($state) {   # when anything was last sent from this PC, 0 for never
  $last = 0
  foreach ($k in $state.Keys) {
    if ($k -like 'sent.*' -or $k -eq 'combat.sent' -or $k -like 'walks.sent.*') {
      $t = 0
      $words = ([string]$state[$k]).Split(' ')
      if ([int]::TryParse($words[[Math]::Min(1, $words.Length - 1)], [ref]$t) -and $t -gt $last) { $last = $t }
    }
  }
  return $last
}

# A Mac and Linux: was this program deleted or moved away, or is only the disk it lies on away just now? Deleted,
# when its folder is there without it, or when the folder that one lay in is there and holds something. A disk that
# is away leaves nothing there, or only the empty folder it is hung into. ($EntryLine asks the same at sign-in.)
function Program-Deleted([string]$dir) {
  try {
    if ([System.IO.File]::Exists((Join $dir 'upload.ps1'))) { return $false }
    if ([System.IO.Directory]::Exists($dir)) { return $true }
    $above = [System.IO.Path]::GetDirectoryName($dir)
    if (-not $above -or -not [System.IO.Directory]::Exists($above)) { return $false }
    foreach ($e in [System.IO.Directory]::EnumerateFileSystemEntries($above)) { return $true }
    return $false
  } catch { return $false }
}

function Run-Watch {
  $hold = $null
  try {
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($statePath)) | Out-Null
    if ($OS -ne 'Windows') {
      Keep-Private ([System.IO.Path]::GetDirectoryName($statePath))
      for ($try = 0; ; $try++) {   # (whoever asks whether one is running holds this file for a moment)
        try {
          $hold = New-Object System.IO.FileStream((Watch-Hold), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
          break
        } catch { if ($try -ge 10) { throw }; Start-Sleep -Milliseconds 100 }
      }
      Drop-File (Watch-End)   # an "end now" that nobody heard is not meant for this one
    }
    $file = New-Object System.IO.FileStream((Watch-Path), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite,
      [System.IO.FileShare]::Read)
  } catch {   # one is running already
    if ($hold) { $hold.Close() }
    return
  }
  $bell = $null
  if ($OS -eq 'Windows') {
    $bell = New-Object System.Threading.EventWaitHandle($false, [System.Threading.EventResetMode]::ManualReset, (Watch-Bell))
    $bell.Reset() | Out-Null
  }
  $own = [System.Diagnostics.Process]::GetCurrentProcess()
  try { $own.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal } catch { }   # the runs it starts have it too
  $program = Join $PSScriptRoot 'upload.ps1'
  $mine = File-Sign $program
  $network = On-Network $PSScriptRoot
  $since = Get-Now
  Write-Watch $file @{ since = $since; says = 'it has just started' }   # at once: whoever reads the file finds who holds it
  $searched = 0; $next = 0; $fails = 0; $gone = 0; $off = 0; $other = ''; $troubles = 0; $fresh = $true; $again = $false; $lost = $false
  $seen = ''; $still = $since
  while ($true) {
    $t = Get-Now
    $pause = $LookEvery
    try {
      $s = Read-State $statePath
      if ($s['auto'] -ne '1') {   # switched off; seen twice, since another program may hold the file for a moment
        $off++
        if ($off -ge 2) { break }
        if (Wait-Bell $bell $StepEvery) { break }
        continue
      }
      $off = 0
      # ---- this program itself: gone, or another version in its place?
      $sign = File-Sign $program
      if ($sign -eq '') {
        $gone++
        if ($gone -ge 3 -and -not $network) {
          if ($OS -eq 'Windows' -or (Program-Deleted $PSScriptRoot)) { $lost = $true; break }
          # A Mac and Linux, and the disk this program lies on is away: nothing is started and nothing is taken
          # away. It waits for the disk, and goes on when the program is there again.
          Write-Watch $file @{ since = $since; looked = $t; says = 'the folder of this program cannot be reached just now; it waits for it' }
          if (Wait-Bell $bell $LookEvery) { break }
          continue
        }
      } else { $gone = 0 }
      if ($sign -ne '' -and $sign -ne $mine) { if ($sign -eq $other) { $again = $true; break }; $other = $sign }   # the same twice: it is all there
      # ---- the game's folders: looked for at the start and then once an hour
      if ($searched -eq 0 -or $t - $searched -ge 3600 -or $t -lt $searched -or ($script:Games.Count -eq 0 -and $t - $searched -ge 300)) {
        $script:Games = @()
        Find-Games $s['folder']
        $searched = $t
      }
      # ---- has the saved file changed since it was last dealt with, and does it stand still?
      $saved = Sign-Of @(All-Saves)
      if ($saved -ne $seen -or $still -gt $t) { if ($seen -ne '') { $next = 0 }; $seen = $saved; $still = $t }
      $new = $saved -ne '' -and $saved -ne $s['saves.done']
      $left = $fails -gt 0 -or @($s.Keys | Where-Object { $_ -like 'combat.todo.*' -or $_ -like 'part.*' -or $_ -like 'walks.part.*' }).Count -gt 0   # something the form did not take yet
      $last = Last-Sent $s
      if ($last -gt $t) { $last = 0 }               # the clock was set back
      if ($next - $t -gt 3600) { $next = 0 }
      # Never a run before the yes to sending itself: such a run would end at once, and the next look would start
      # the next one, for as long as the player is signed in. (1.2.1 and older could be switched on without that yes.)
      if ($s['consent'] -ne '1') { $says = 'it waits for your yes to sending, which "Send my data" asks for when it has something to send' }
      elseif ($saved -eq '') { $says = 'the guide has not saved anything that it can find' }
      elseif (-not $new -and -not $left) { $says = 'nothing new since the last send' }
      elseif ($t - $still -lt $StillFor) { $says = 'the game has just saved; it sends in a moment'; $pause = $StepEvery }
      elseif ($t -lt $next) { $says = 'the last try did not work; it tries again at ' + (When $next); $pause = [Math]::Min($LookEvery, $next - $t) }
      elseif ($t - $last -lt $AutoEvery) { $says = 'there is something new; it waits two minutes after each send'; $pause = [Math]::Min($LookEvery, $AutoEvery - $t + $last) }
      else {
        Write-Watch $file @{ since = $since; looked = $t; says = 'sending now' }
        if ($OS -eq 'Windows') {
          $start = New-Object System.Diagnostics.ProcessStartInfo((Own-PowerShell), (Own-Arguments $PSScriptRoot '-Auto -Watched'))
          $start.UseShellExecute = $false; $start.CreateNoWindow = $true
        } else { $start = Start-Info (Own-PowerShell) (Own-Words $PSScriptRoot @('-Auto', '-Watched')) }
        $start.WorkingDirectory = '/'   # never this folder: it may be on the network
        if ($OnWindows) { $start.WorkingDirectory = $env:SystemRoot }
        $run = [System.Diagnostics.Process]::Start($start)
        if (-not $run.WaitForExit(1800000)) { try { $run.Kill(); $run.WaitForExit() } catch { } }
        $code = $run.ExitCode
        $run.Dispose()
        $t = Get-Now
        if ($code -eq 0) { $fails = 0; $next = 0; $says = 'the last run went well'; $still = $t }
        else {
          $fails++
          $next = $t + [int][Math]::Min(3600, $RetryEvery * [Math]::Pow(2, [Math]::Min(10, $fails - 1)))
          $says = 'the last try did not work; it tries again at ' + (When $next)
          $pause = [Math]::Min($LookEvery, $next - $t)
        }
      }
      Write-Watch $file @{ since = $since; looked = $t; says = $says }
      $troubles = 0
      if ($fresh) { $fresh = $false; [GC]::Collect() }
      try { $own.MaxWorkingSet = $own.MaxWorkingSet } catch { }   # gives memory back to Windows while it waits
    } catch { $troubles++; if ($troubles -ge 20) { break } }
    if (Wait-Bell $bell ([Math]::Max(1, $pause))) { break }
  }
  if ($OS -eq 'Windows' -and -not $again) {
    # Switched off with a no (the notes say so; notes that are gone say nothing), and no run of this program is
    # going: then no window is there to take away the copy on this PC, which automatic sending ran from. (This one
    # was still busy when the no came, and the window said that the copy is deleted when it has ended.) So it
    # goes now. While a run is going, that run does it (see End-Copy and Finish), or has said why it cannot.
    # This comes before the file of this part is let go: a window that waits for this one's end waits for that
    # file, and holds its run until then. So a copy that such a window stands in is never taken from under it.
    try { if ((Read-State $statePath)['auto'] -eq '0' -and -not (Run-Going)) { Remove-Copy $true } } catch { }
  }
  $file.Close()
  try { [System.IO.File]::Delete((Watch-Path)) } catch { }
  if ($OS -eq 'Windows') {
    $bell.Close()
    if ($again) { Launch-Watch $PSScriptRoot }
    return
  }
  # A Mac and Linux. Automatic sending was switched off, or this program is gone: then what was set up for it goes
  # too, also when nobody else takes it away (a send was still going when it was switched off, or the folder was
  # deleted without switching it off).
  $over = $lost
  try {
    if (-not $over) { $over = Switched-Off }
    if ($over) {
      if ($OS -eq 'Mac') { User-Number | Out-Null }   # asked now: in a moment this program's own folder may be gone
      Remove-Entry (Read-State $statePath)
      if (-not $lost) { Remove-Copy $true }
    }
  } catch { }
  Drop-File (Watch-End)
  $hold.Close()
  if ($over) { Drop-File (Watch-Hold) }
  if ($again) { System-Restart }                       # the system starts the other version, and ends this one
  elseif ($over -and $OS -eq 'Mac') { Forget-Job }     # launchd forgets it, which ends this one: so it comes last
}

# The new text is written over the old one, and only then the file is cut to the new text's length. (Until 1.2.1
# the file was emptied first: whoever read it between the two steps found nothing in it, and took that for
# "nothing is running".)
function Write-Watch($file, $w) {
  $text = 'version=' + $Version + "`r`ndir=" + $PSScriptRoot + "`r`npid=" + $PID + "`r`n"
  foreach ($k in ($w.Keys | Sort-Object)) { $text += $k + '=' + $w[$k] + "`r`n" }
  $bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
  $file.Position = 0
  $file.Write($bytes, 0, $bytes.Length)
  $file.Flush()
  $file.SetLength($bytes.Length)
  $file.Flush()
}

# ---------------------------------------------------------------- a copy on this PC, for a program on a network folder
# (and on a Mac for a program in a folder the Mac keeps programs in the background out of)
function On-Network([string]$dir) {
  if ($OS -ne 'Windows') { return $false }
  if ($dir.StartsWith('\\')) { return $true }
  try { return (New-Object System.IO.DriveInfo($dir.Substring(0, 1))).DriveType -eq [System.IO.DriveType]::Network } catch { return $false }
}

function Local-Dir { return [System.IO.Path]::GetFullPath((Join ([System.IO.Path]::GetDirectoryName($statePath)) 'Uploader')) }

function Version-In([string]$dir) {   # the version of the program in a folder, $null when none is there
  try { return [version][regex]::Match([System.IO.File]::ReadAllText((Join $dir 'upload.ps1'), $Utf8), "(?m)^\`$Version = '(\d+\.\d+\.\d+)'").Groups[1].Value } catch { return $null }
}

# Why automatic sending should start from a copy and not from the folder $dir, or '' when it may start from there.
#   Windows: 'network', when the folder is on the network: often it cannot be reached yet right after sign-in.
#   A Mac:   'kept out', when the folder is one the Mac keeps programs that run in the background out of, or asks
#            about each time: Desktop, Documents and Downloads, what iCloud and its kin keep in step, other disks.
function Copy-Why([string]$dir) {
  if ($OS -eq 'Windows') { if (On-Network $dir) { return 'network' }; return '' }
  if ($OS -ne 'Mac') { return '' }
  $tops = @((Rooted '/Volumes'))
  foreach ($p in 'Desktop', 'Documents', 'Downloads', 'Library/Mobile Documents', 'Library/CloudStorage') { $tops += (Join $HomeDir $p) }
  foreach ($t in $tops) { try { if (Inside $dir ([System.IO.Path]::GetFullPath($t))) { return 'kept out' } } catch { } }
  return ''
}

# The copy itself: the program, its start file and its two texts. On Windows the file that switches automatic
# sending on and off as well, and the small file that says that the folder is this program's copy ($CopyMark).
# On a Mac also PowerShell, when the start file fetched it into this folder: the copy cannot use one that lies
# where the Mac keeps it out.
function Copy-Program([string]$dir) {
  [System.IO.Directory]::CreateDirectory($dir) | Out-Null
  # Windows: from the player's yes on, the folder is known as this program's own copy (see Remove-Copy). First of
  # all, so that a copy that was not made whole is known as one too.
  if ($OS -eq 'Windows') { Mark-Copy $dir }
  $names = @('upload.ps1', $LauncherName, 'README.txt', 'LICENSE')
  if ($OS -eq 'Windows') { $names += $SwitchName }
  foreach ($n in $names) {
    if ([System.IO.File]::Exists((Join $PSScriptRoot $n))) { [System.IO.File]::Copy((Join $PSScriptRoot $n), (Join $dir $n), $true) }
  }
  if ($OS -eq 'Windows') { return }
  $ps = Base-PowerShell $dir
  if (-not (Inside $ps $dir) -or [System.IO.File]::Exists($ps)) { return }
  $top = (Own-PowerShell).Substring($PSScriptRoot.Length).TrimStart('/', '\').Split([char[]]'/\')[0]   # "powershell-7.7.1"
  Say 'PowerShell 7 lies in this folder, so it is copied too (about 200 MB). That takes a moment.'
  Drop-File (Join $dir $top)
  try { if ([System.IO.Directory]::Exists((Join $dir $top))) { [System.IO.Directory]::Delete((Join $dir $top), $true) } } catch { }
  if ((Run-Tool 'cp' @('-Rp', (Join $PSScriptRoot $top), (Join $dir $top)) 900) -ne 0) { throw ('PowerShell could not be copied: ' + $script:Said) }
}

# Sets $script:Base, the folder automatic sending starts from: this one, or, when it should not start from this one
# (see Copy-Why) and the player says yes, a copy beside this program's notes. An automatic run never asks and never copies.
function Choose-Home($state) {
  $script:Base = $PSScriptRoot
  $why = Copy-Why $PSScriptRoot
  if ($Auto -or $why -eq '') { return }
  $dir = Local-Dir
  $there = Version-In $dir
  if ($there -and $there -ge [version]$Version -and ($why -eq 'network' -or [System.IO.File]::Exists((Base-PowerShell $dir)))) { $script:Base = $dir; return }
  if ($why -eq 'network') {
    if ($state['localcopy'] -eq '0' -and -not $Setup) { Say $NetworkNote; Say ''; return }
    Say 'This program lies on a network folder. Automatic sending from there only works while Windows can reach that'
    Say 'folder, which is often not so right after sign-in. A copy on this PC is better. It would go to'
  } else {
    Say 'This folder is one the Mac keeps programs that run in the background out of (Desktop, Documents, Downloads,'
    Say 'or another disk). So automatic sending needs a copy of this program in your Library. It would go to'
  }
  Say ('  ' + $dir)
  if ($there) { Say ('where version ' + $there + ' is now.') }
  Say '"Automatic sending on or off" takes the copy away again.'
  if (-not (Ask 'Keep a copy there and let automatic sending use it?' 'y')) {
    if ($why -eq 'network') {   # (a Mac is asked again the next time: without the copy there is no automatic sending there)
      if (-not $script:NoAnswer) { $state['localcopy'] = '0' }
      Say $NetworkNote
    } elseif ($there -and [System.IO.File]::Exists((Base-PowerShell $dir))) {
      # A Mac, and an older copy is there: automatic sending runs from it, and a no changes nothing in that. So it
      # stays the folder automatic sending starts from (nothing is set up anew, nothing is started anew), and the
      # window says what is true.
      $script:Base = $dir
      Say ('Then the older copy stays as it is, and it is the one that sends by itself: version ' + $there + ', in')
      Say ('  ' + $dir)
      Say ('This version, ' + $Version + ', sends when you start it.')
    }
    Say ''
    return
  }
  try {
    $ran = [bool](Read-Watch)
    if (-not (Stop-Watch)) { throw 'the one that is running did not end' }
    if ($ran -and $OS -eq 'Mac') { $script:CopyWhy = 'Automatic sending was ended for a moment, to put the copy of this program in its place.' }
    Copy-Program $dir
    $script:Base = $dir
    $state.Remove('localcopy')
    Say 'Copied. Automatic sending uses that copy from now on.'
  } catch {
    Say ('The copy was not made (' + $_.Exception.Message + ').')
    if ($why -eq 'network') { Say $NetworkNote }
  }
  Say ''
}

# By hand, with automatic sending on: is it running, and if not, why; and it is started.
function Tell-Watch($state) {
  if ($testing -and $Pace -eq '') { return }
  $w = Read-Watch
  $why = ''
  if ($w -and (-not (Same-Path $w['dir'] $script:Base) -or $w['version'] -ne [string](Version-In $script:Base))) {
    if (-not (Stop-Watch)) {
      Say ('Automatic sending is running from another copy of this program, and did not end when told to. ' + @{ Windows = 'Restart the PC.'; Mac = 'Restart the Mac.'; Linux = 'Sign out and in again.' }[$OS])
      Say ''
      return
    }
    $w = $null
    $why = 'Until now it ran from another copy, or an older version, of this program.'
  }
  if ($w) {
    Say ('Automatic sending is running in the background, since ' + (When ([double]('0' + $w['since']))) + '.')
    if ($w['looked']) { Say ('It last looked at ' + (When ([double]('0' + $w['looked']))) + ': ' + $w['says'] + '.') }   # (one that has just started has not looked yet)
    Say ''
    $state['watched'] = '1'
    return
  }
  if ($why -eq '') { $why = $script:CopyWhy }
  if ($why -eq '') {
    $why = @{ Windows = 'It was ended in Task Manager, or did not start at the last sign-in to Windows.'
      Mac = 'It was ended in Activity Monitor, or did not start at the last sign-in to this Mac.'
      Linux = 'It was ended, or did not start at the last sign-in.' }[$OS]
    if ($OS -eq 'Windows' -and $state['watched'] -ne '1') { $why = 'Before version 1.2.0 it ran only once at each sign-in to Windows, and at most once in 20 hours.' }
  }
  if (Start-Watch $script:Base) {
    $state['watched'] = '1'
    if ($why -eq $script:CopyWhy) { Say $why } else { Say ('Automatic sending is on, but was not running. ' + $why) }
    Say 'It is running now, in the background: it sends a moment after each logout or /reload.'
  } else {
    Say ('Automatic sending is on, but is not running, and could not be started (' + $script:Why + ').')
    if ($OS -eq 'Mac') { Say 'If the Mac holds it back: open System Settings, General, Login Items, and allow "sh" in the background there.' }
  }
  Say ''
}

# ---------------------------------------------------------------- the start files by their old names
# When this version is unzipped over version 1.4.1 or older, the start files by their old names stay in the folder
# beside the new ones. "Send my data" names them and asks once whether to delete them. Only a typed yes does.
#   - Only in a window that a start file by its NEW name opened: those set JLG_LAUNCHER to 2, the old ones to 1. An
#     old .cmd file that is deleted while it runs cannot go on, and its window closes before anything was read.
#   - Only in the folder this program runs from, and only when all six new files are there.
#   - On Windows only when the Startup shortcut does not lead to an old name (any more): see Leads-Right.
#   - Only a file that is as a released version had it ($OldFiles). Anything else by such a name stays.
# The answer is remembered for this one folder, as "keepold.<fingerprint of the folder's name>", as long as one of
# the files is still there. When nobody could answer, nothing is remembered.

# A file's SHA-256 fingerprint. '' for a link, for a file that is empty or larger than any start file ever was, and
# for one that cannot be read: none of these is a file a release brought.
function File-Print([string]$path) {
  try {
    $i = Get-Item -LiteralPath $path -Force   # (a link is asked for by its kind: OneDrive's files look like links otherwise)
    if ($i.LinkType -eq 'SymbolicLink' -or $i.Length -lt 1 -or $i.Length -gt 65536) { return '' }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([System.IO.File]::ReadAllBytes($path))).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
  } catch { return '' }
}

# Windows: what does the Startup shortcut lead to, now that Repair-AutoStart is done? With automatic sending on it has
# to lead to the new name; with it off there is none, or at least none that leads to an old name. (On a Mac and on
# Linux nothing that starts automatic sending names a start file.)
function Leads-Right($state) {
  if ($OS -ne 'Windows') { return $true }
  $lnk = Shortcut-Path
  if (-not [System.IO.File]::Exists($lnk)) { return ($state['auto'] -ne '1') }
  try { $leads = [string](New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath } catch { return $false }
  if ($state['auto'] -eq '1') { return ($leads -ieq (Join $script:Base $LauncherName)) }
  return ([System.IO.Path]::GetFileName($leads) -ine $OldLauncher)
}

function Ask-OldFiles($state) {
  if ($Auto) { return }
  if ($env:JLG_LAUNCHER -eq '1' -and [System.IO.File]::Exists((Join $PSScriptRoot $LauncherName))) {
    Say ('You started this by its old name. From now on start "' + $LauncherName + '": it does the same.')
    Say ''
    return
  }
  if ($env:JLG_LAUNCHER -ne '2') { return }
  $here = $PSScriptRoot
  if ($Real -ne 'Linux') { $here = $here.ToLowerInvariant() }   # (Same-Path says why)
  $key = 'keepold.' + (Short-Hash ($Utf8.GetBytes($here)))
  if ($state[$key]) { return }
  $old = @()     # what a release brought
  $other = @()   # what has such a name and is something else
  foreach ($n in $OldFiles.Keys) {
    $new = @{ '.cmd' = 'Windows - '; '.command' = 'Mac - '; '.sh' = 'Linux - ' }[[System.IO.Path]::GetExtension($n)] + $n
    if (-not [System.IO.File]::Exists((Join $PSScriptRoot $new))) { return }
    $f = Join $PSScriptRoot $n
    if (-not [System.IO.File]::Exists($f)) { continue }
    if ($OldFiles[$n] -contains (File-Print $f)) { $old += $n } else { $other += $n }
  }
  if ($old.Count -eq 0 -or -not (Leads-Right $state)) { return }

  Say 'In this folder there are still start files by their old names, from an older version. They are not needed any more:'
  foreach ($n in $old) { Say ('  ' + $n) }
  if (-not (Ask 'Delete these old files?' 'n')) {
    if ($script:NoAnswer) { Say 'Nothing was deleted. This question comes again the next time.' }
    else {
      $state[$key] = '1'
      Write-State $statePath $state
      Say 'Nothing was deleted, and you are not asked again. You may delete them yourself whenever you like.'
    }
    Say ''
    return
  }
  $stay = @()
  foreach ($n in $old) {
    $f = Join $PSScriptRoot $n
    try {
      if (-not [System.IO.File]::Exists($f)) { continue }
      # (looked at once more: the question may have stood there for a while)
      if ($OldFiles[$n] -notcontains (File-Print $f)) { throw 'it was changed just now' }
      if ((New-Object System.IO.FileInfo($f)).IsReadOnly) { throw 'it is read-only' }   # somebody wanted to keep it
      [System.IO.File]::Delete($f)
    } catch { $stay += ($n + ' (' + $_.Exception.GetBaseException().Message + ')') }
  }
  if ($stay.Count -eq 0) { Say 'Deleted.' }
  else {
    if ($stay.Count -lt $old.Count) { Say 'Deleted, but not these:' } else { Say 'Nothing could be deleted:' }
    foreach ($l in $stay) { Say ('  ' + $l) }
    Say 'You may delete them yourself whenever you like. You are not asked again.'
    $state[$key] = '1'
    Write-State $statePath $state
  }
  if ($other.Count -gt 0) {
    Say 'These have an old name too, but are not as an older version brought them. So they stay:'
    foreach ($n in $other) { Say ('  ' + $n) }
  }
  Say ''
}

# ---------------------------------------------------------------- the run
Say ("Jartin's Leveling Guide: send my data, version " + $Version)
Say ''

if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
  if ($OS -eq 'Windows') {
    Say 'Windows does not let this program work on this PC: a security setting (Smart App Control, or a rule set by'
    Say 'whoever looks after the PC) holds scripts back. Nothing was sent. You can hand your data over yourself:'
  } else {
    Say ('A security setting on ' + $ThisPC + ' holds scripts back, so this program cannot work here.')
    Say 'Nothing was sent. You can hand your data over yourself:'
  }
  Say 'type /jlg export in game, copy the code and paste it at forms.gle/oQCDgwnpdmfdC45J9'
  exit 2
}
if ($PSVersionTable.PSEdition -eq 'Core' -and $PSVersionTable.PSVersion.Major -lt 7) {
  Say ('This program needs PowerShell 7 or newer. The one that started it is PowerShell ' + $PSVersionTable.PSVersion + ', which is too old. Nothing was sent.')
  if ($Real -eq 'Windows') {
    Say 'To get on: start "Windows - Send my data.cmd" in this folder instead. It uses the PowerShell that Windows has.'
  } else {
    if ([string]$env:JLG_PWSH -ne '') { Say ('The old one is ' + $env:JLG_PWSH) }
    Say 'To get on: install PowerShell 7 or newer in its place, as Microsoft''s own page says:'
    Say ('  https://learn.microsoft.com/powershell/scripting/install/' + @{ Mac = 'install-powershell-on-macos'; Linux = 'linux-overview' }[$Real])
    Say 'Or take the old one away. Then "Send my data" no longer finds it, and offers to fetch PowerShell 7 into this'
    Say 'folder. Then start this again.'
  }
  exit 2
}
if ($System -ne '' -and $OS -cne $System) {
  Say '-System is for the tests only: it names Mac or Linux, and needs -Look.'
  exit 2
}

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
  [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
  [System.Net.ServicePointManager]::Expect100Continue = $false
} catch { }
# Every file this program reads or writes is text in UTF-8, said so each time: left to themselves the two
# PowerShells do not agree. (Without the mark some programs put in front of it.)
$Utf8 = New-Object System.Text.UTF8Encoding($false)
# PowerShell 7 reports to Microsoft that it was started, and looks for a newer version of itself, unless it is
# told not to. The start files for a Mac and for Linux tell it so; this is for whatever this script starts itself.
if ($PSVersionTable.PSEdition -eq 'Core') { $env:POWERSHELL_TELEMETRY_OPTOUT = '1'; $env:POWERSHELL_UPDATECHECK = 'Off' }

$testing = ($Endpoint -ne '' -or $Pace -ne '' -or $Look -ne '')
# (a made-up Mac or Linux has its own home folder, so its notes have a place of their own even when none is named)
if ($testing -and $OS -eq 'Windows' -and ($State -eq '' -or $StartupDir -eq '')) {
  Say 'A test has to name its own -State and -StartupDir.'
  exit 2
}
if ($testing -and $OS -ne 'Windows' -and $State -eq '' -and $Look -eq '') {
  Say 'A test has to name its own -State, or a made-up PC with -Look.'
  exit 2
}
if ($Look -ne '') { $Look = Trim-Dir ([System.IO.Path]::GetFullPath($Look)) }

# The player's own folder on a Mac and on Linux ("home" in a test's made-up PC).
$HomeDir = ''
if ($OS -ne 'Windows') {
  if ($Look -ne '') { $HomeDir = Join $Look 'home' }
  else {
    $HomeDir = [string]$env:HOME
    if ($HomeDir -eq '') { $HomeDir = [string][Environment]::GetFolderPath('UserProfile') }
    if ($HomeDir -eq '') {
      Say 'This program cannot tell which folder is your own (HOME is not set), so it has no place for its notes. Nothing was sent.'
      exit 2
    }
  }
}

# Where this program keeps its own notes. Windows: as ever. A Mac: in the Library of the player's own folder.
# Linux: where the XDG rules put a program's own data, $XDG_DATA_HOME, which is .local/share in the player's own
# folder unless it is set to something else.
$statePath = $State
if ($statePath -eq '') {
  if ($OS -eq 'Windows') { $statePath = Join $env:LOCALAPPDATA 'JartinsLevelingGuide\uploader.txt' }
  elseif ($OS -eq 'Mac') { $statePath = Join $HomeDir 'Library/Application Support/JartinsLevelingGuide/uploader.txt' }
  else {
    $data = Own-Env 'XDG_DATA_HOME'
    if ($data -eq '') { $data = Join $HomeDir '.local/share' }
    $statePath = Join $data 'JartinsLevelingGuide/uploader.txt'
  }
  if ($OS -ne 'Windows') { $statePath = [System.IO.Path]::GetFullPath($statePath) }
}
$runsPath = Join ([System.IO.Path]::GetDirectoryName($statePath)) 'uploader-runs.txt'

# On a Mac and on Linux the folder with the notes is the player's alone: nobody else on the computer may look into it.
function Keep-Private([string]$dir) {
  if ($OnWindows) { return }   # there it lies in the player's own AppData, which Windows keeps from others
  try { [System.IO.File]::SetUnixFileMode($dir, [System.IO.UnixFileMode]'UserRead, UserWrite, UserExecute') }   # PowerShell 7.3 and later
  catch { try { & chmod 700 $dir 2>$null } catch { } }
}

trap {
  Say ('Something went wrong that this program did not expect: ' + $_.Exception.Message)
  if ($Watch) { exit 1 }
  Say 'Run it again. If it happens every time, please tell the guide''s author what this window says.'
  Finish 1 'FAILED' 'The program stopped at an error it did not expect.'
}

if ($Watch) { Run-Watch; exit 0 }

# one run at a time, so that a run by hand and an automatic one never send the same data twice
try {
  [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($statePath)) | Out-Null
  Keep-Private ([System.IO.Path]::GetDirectoryName($statePath))
  for ($try = 0; ; $try++) {
    try {
      $script:Lock = New-Object System.IO.FileStream(($statePath + '.lock'), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::None, 8, [System.IO.FileOptions]::DeleteOnClose)
      break
    } catch { if ($try -ge 20 -or -not [System.IO.File]::Exists($statePath + '.lock')) { throw }; Start-Sleep -Milliseconds 500 }   # most runs are short
  }
} catch {
  if ([System.IO.File]::Exists($statePath + '.lock')) {
    Say 'This program is already running, perhaps sending by itself just now. Wait a minute, then run it again.'
    Finish 2 '' ''
  }
  Say ('This program cannot keep its small file (' + $_.Exception.Message + '), so it cannot remember what it sends.')
  if ($Auto) { exit 2 }   # it could send the same data at every sign-in
}
$st = Read-State $statePath
$now = Get-Now
if ($Auto) { $st['autoseen'] = $now; Write-State $statePath $st }
if ($Auto -and -not $Watched -and $st['auto'] -eq '1' -and ((Read-Watch) -or (Start-Watch $PSScriptRoot))) {
  Finish 0 '' ''   # at sign-in: from here on the one that stays does the work, and it looks at once
}

if ($Setup) {
  if ($st['auto'] -eq '1' -and (Read-Watch)) { Say 'Automatic sending is on, and running in the background.' }
  Keep-Folder $st
  Ask-AutoStart $st
  Ask-Numbers $st
  # The places: asked about here whether or not there are some to send, so that the answer can be changed both ways.
  # Left out in one case: the one question for the quest data and the places was asked in this same window, and the
  # answer to the places so far was not a no. Then its words named them, and its answer is the answer to them.
  # After a no to them its words said that they are not sent and that this program asks again: so it does.
  if (-not $script:AskedFirst -or $st['walks'] -eq '0') { Ask-Walks $st }
  Write-State $statePath $st
  Finish 0 '' ''
}

$lastSent = Last-Sent $st
if ($lastSent -gt 0) { Say ('Last time data was sent from ' + $ThisPC + ': ' + (When $lastSent) + '.') }
$lastAuto = @(Read-Runs | Where-Object { $_ -like '* | by itself | *' } | Select-Object -Last 1)
if ($lastAuto.Count -gt 0 -and $lastAuto[0] -like '* | FAILED | *') {
  $p = $lastAuto[0] -split ' \| ', 4
  Say ('The last automatic run (' + $p[0] + ') did not work. ' + $p[3])
}
Repair-AutoStart $st
if (-not $Auto -and $st['auto'] -eq '1') { Write-State $statePath $st; Tell-Watch $st; Write-State $statePath $st }
Ask-OldFiles $st   # (after the shortcut was mended)

$url = $Endpoint
if ($url -eq '') { $url = $FormUrl }
$fld = $Field
if ($fld -eq '') { $fld = $FormField }
if ($url -eq '' -or $fld -eq '') {
  Say "This copy of the guide has no address to send to yet: its author has not set one up."
  Say 'You can still hand your data over yourself: type /jlg export in game and copy the code.'
  Finish 2 'FAILED' 'This copy of the program has no address to send to.'
}
$hostName = ([System.Uri]$url).Host

# ---- where the guide's saved file is
Find-Games $st['folder']
$files = @(All-Saves)
if ($files.Count -eq 0) {
  if ($script:Games.Count -eq 0) {
    $why = 'The game folder was not found.'
    Say 'Could not find the game folder. Nothing was sent yet.'
  } else {
    $why = 'The guide has not saved anything in the game folder.'
    Say 'World of Warcraft is here, but the guide has not saved anything in it:'
    foreach ($g in $script:Games) { Say ('  ' + $g.path) }
    Say 'If that is where you play: turn the addon on, log out of the game once, then run this again.'
  }
  if (-not $Auto -and $Wow -eq '') {
    Ask-Folder $st
    $files = @(All-Saves)
  }
  if ($files.Count -eq 0) {
    Say 'Nothing was sent. When you know the folder, or have played with the guide on, run this again.'
    Finish 2 'FAILED' $why
  }
}

Keep-Folder $st

# ---- the codes in it. $savedSign: the files as they are now; what changes from here on is news again.
$savedSign = Sign-Of $files
$found = @()
$walks = @()       # the places (see "the places"): a record for each install, as $found has them for the quest data
$damaged = 0
foreach ($g in $script:Games) {
  foreach ($f in @(Saves-In $g.path)) {
    Say ('Saved file of the guide: ' + $g.path + ' (' + $g.how + '), written ' +
      [System.IO.File]::GetLastWriteTime($f).ToString('d MMM yyyy, HH:mm', $English) + '.')
    if ($g.how -eq 'the game that is running' -and -not $st['folder']) { $st['folder'] = $g.path }   # it will not always be running
    $s = Read-StagedPatiently $f
    # The places in the same file. They are read for themselves, so they are found with or without an upload code.
    # Places that cannot be trusted are left alone, and nothing is asked about them; the quest data goes as ever.
    # In a file whose upload code cannot be trusted they are not looked at: what is said about it below goes for them.
    $w = $null
    if (-not ($s -and $s.ContainsKey('bad'))) { $w = Read-StagedPatiently $f 'uploadWalks' }
    if ($w -and -not $w.ContainsKey('bad') -and $s -and $w['install'] -ne $s['install']) {
      $w = @{ bad = 'they name another install than the upload code beside them' }
    }
    if ($w -and $w.ContainsKey('bad')) {
      if ($st['walks'] -ne '0') { Say ('  Skipped, the places in it: ' + $w['bad'] + '.') }
    } elseif ($w) {   # the same install twice: only its newest places count
      $twin = $null
      foreach ($o in $walks) { if ($o['install'] -eq $w['install']) { $twin = $o } }
      if (-not $twin -or $twin['made'] -lt $w['made']) {
        $walks = @($walks | Where-Object { $_['install'] -ne $w['install'] })
        $walks += $w
      }
    }
    if ($null -eq $s) { Say '  No upload code in it.'; continue }
    if ($s.ContainsKey('bad')) {
      $damaged++
      Say ('  Skipped: ' + $s['bad'] + '.')
      continue
    }
    # the same install twice (a copy of the game folder, say): only its newest data counts
    $twin = $null
    foreach ($o in $found) { if ($o['install'] -eq $s['install']) { $twin = $o } }
    if ($twin) {
      Say ('  The same install ' + $s['install'] + ' again: only the newer of the two is used.')
      if ($twin['made'] -ge $s['made']) { continue }
      $found = @($found | Where-Object { $_['install'] -ne $s['install'] })
    }
    $found += $s
  }
}
Say ''
# No upload code anywhere. With places in a saved file the run goes on for them, unless an upload code was there and
# could not be read: then it ends as it always did, and is tried again.
if ($found.Count -eq 0 -and ($damaged -gt 0 -or $walks.Count -eq 0)) {
  if ($damaged -gt 0) {
    Say 'Nothing was sent. Log out of the game once more (that writes the file again), then run this again.'
    Finish 2 'FAILED' 'The saved file could not be read whole.'
  }
  Say 'There is no upload code in the saved file yet. The guide makes it when the game saves:'
  Say 'log out of the game (or type /reload) once, then run this again.'
  Say 'If "Keep my data ready for the uploader" is off in the guide''s options (/jlg options), turn it on first.'
  if ((Do-Combat $st) -eq 'sent') { Finish 2 'FAILED' ('There was no upload code in the saved file. Combat numbers sent: ' + $script:CombatWhy + '.') }
  Finish 2 'FAILED' 'There was no upload code in the saved file.'
}

# ---- what of it is new. "sent.<install>" holds the last digest, when it went, and a few digests before it.
$todo = @()
$waiting = 0
foreach ($s in $found) {
  $parts = @(([string]$st['sent.' + $s['install']]).Split(' ') | Where-Object { $_ })
  $wasWhen = 0
  if ($parts.Count -gt 1) { [int]::TryParse($parts[1], [ref]$wasWhen) | Out-Null }
  $s['before'] = @($parts | Where-Object { $_ -match '^[0-9a-f]{6}$' })
  if ($s['before'] -contains $s['digest']) {
    Say ('Install ' + $s['install'] + ': nothing new since the last send. The guide last had news on ' + (When $s['made']) + '.')
  } elseif ($Auto -and $wasWhen -gt 0 -and $wasWhen -le $now -and ($now - $wasWhen) -lt $AutoEvery) {
    $waiting++   # just sent: it goes a little later
  } else {
    $todo += $s
  }
}
# ---- the places: what of them is new and may go. "walks.sent.<install>" is kept as "sent.<install>" is. After a no
# they are left alone. So does a run by itself leave them while there is no yes to them: then they do not count as
# waiting either, and the saved file is dealt with.
$places = @()
$held = @()   # the "walks.part" lines that stay in the notes after this run: see below
$back = 0     # installs whose new places this run may not send: for the list of runs, when nothing else was to do
foreach ($w in $walks) {
  $parts = @(([string]$st['walks.sent.' + $w['install']]).Split(' ') | Where-Object { $_ })
  $wasWhen = 0
  if ($parts.Count -gt 1) { [int]::TryParse($parts[1], [ref]$wasWhen) | Out-Null }
  $w['before'] = @($parts | Where-Object { $_ -match '^[0-9a-f]{6}$' })
  if ($w['before'] -contains $w['digest']) {
    if ($st['walks'] -eq '1') { Say ('Install ' + $w['install'] + ': no new places since the last send.') }
  } elseif ($st['walks'] -ne '0' -and (-not $Auto -or $st['walks'] -eq '1')) {
    $held += 'walks.part.' + $w['install']
    if ($Auto -and $wasWhen -gt 0 -and $wasWhen -le $now -and ($now - $wasWhen) -lt $AutoEvery) {
      $waiting++   # just sent: they go a little later
    } else {
      $places += $w
    }
  } else {
    $back++
  }
}
# The parts the form took of places that are not all sent yet are remembered only for places this run sends, or
# that wait their two minutes. Of all others they are forgotten here: places that went whole since, whose field is
# gone from the saved file or cannot be trusted, that got a no, or that a run by itself may not send. The part that
# stays takes every "walks.part" line for something that still waits: one that stayed after a run that went well
# would have it start run after run. (So a part of such places can reach the form a second time, later.)
$stale = @($st.Keys | Where-Object { $_ -like 'walks.part.*' -and $held -notcontains $_ })
if ($stale.Count -gt 0) {
  foreach ($k in $stale) { $st.Remove($k) }
  Write-State $statePath $st
}
if ($todo.Count -eq 0 -and $places.Count -eq 0) {
  if ($waiting -eq 0) { $st['saves.done'] = $savedSign }
  $combat = Do-Combat $st
  if ($null -eq $st['auto'] -and -not $Auto -and $st['consent'] -eq '1') { Ask-AutoStart $st }
  Write-State $statePath $st
  if ($combat -eq 'FAILED') { Finish 1 'FAILED' ('The combat numbers were not sent: ' + $script:CombatWhy + '.') }
  if ($combat -eq 'sent') { Finish 0 'sent' ('Combat numbers, ' + $script:CombatWhy + '.') }
  if ($waiting -gt 0) { Finish 0 'waited' 'The last send was a moment ago.' }
  Say 'Nothing to do now. Play with the guide on, log out, and run this again.'
  # Places that are new and may not be sent (after a no, or in a run by itself without their yes) were not "sent
  # before": the list of runs says what is so. The word stays "nothing new", which the part that stays does not note.
  if ($back -gt 0) { Finish 0 'nothing new' 'Nothing to send but places, and those are not sent without a yes to them.' }
  Finish 0 'nothing new' 'Everything had been sent before.'
}

if ($st['consent'] -ne '1') {
  if ($Auto) { Finish 0 'waited' 'Nobody has said yes to sending yet.' }   # never send before the player has said yes
  Tell-Sending $hostName ([string]$st['walks'])
  foreach ($s in $todo) {
    Say ('Ready: install ' + $s['install'] + ', ' + $s['quests'] + ' quests, ' + $s['size'] + ' characters in ' + $s['codes'].Count + ' part(s).')
  }
  foreach ($w in $places) { Ready-Places $w }   # (none after a no to the places)
  Say ''
  if (-not (Ask 'Send it?')) {
    Say 'Nothing was sent.'
    Write-State $statePath $st
    Finish 0 'not sent' 'The answer was no.'
  }
  $st['consent'] = '1'
  if ($st['walks'] -ne '0') { $st['walks'] = '1' }   # the one question is for both: its words named the places
  Write-State $statePath $st
}

# ---- sending. "part.<install>" names the parts the form took of a record that is not all sent yet.
if ($Auto) { Wait-ForInternet ([System.Uri]$url) }
$failed = $false
$sentParts = 0
foreach ($s in $todo) {
  $partKey = 'part.' + $s['install']
  $taken = @(([string]$st[$partKey]).Split(' ') | Where-Object { $_ })
  $ok = $true
  $n = 0
  foreach ($code in $s['codes']) {
    $n++
    $sum = $code.Split('.')[2] + '.' + $code.Split('.')[3]   # a code's own checksum and length
    if ($taken -contains $sum) { continue }
    if (-not (Send-Code $url $fld $code)) {
      $ok = $false
      Say ('Install ' + $s['install'] + ': part ' + $n + ' of ' + $s['codes'].Count + ' was not taken (' + $script:Why + ').')
      break
    }
    $sentParts++
    $taken += $sum
    $st[$partKey] = $taken -join ' '
    Write-State $statePath $st
  }
  if ($ok) {
    $st['sent.' + $s['install']] = (@($s['digest'], $now) + @($s['before'] | Select-Object -First 4)) -join ' '
    $st.Remove($partKey)
    Write-State $statePath $st
    Say ('Sent: install ' + $s['install'] + ', ' + $s['quests'] + ' quests, ' + $s['codes'].Count + ' part(s), data of ' + (When $s['made']) + '. Thank you!')
  } else {
    $failed = $true
  }
}
if ($failed) {
  Say 'Not everything was sent. Nothing is lost: run this again later, and only what is missing is sent.'
  Finish 1 'FAILED' ('Not everything was sent: ' + $script:WhyKept + '.')
}
# ---- the places, after the quest data. Who said yes before they were named is asked about them here (by hand only).
# Places that the form did not take end the run as quest data does that it did not take: before the saved file
# counts as dealt with, so that the part that stays tries again.
$went = Do-Walks $st $places
if ($went -eq 'FAILED') {
  Say 'Not everything was sent. Nothing is lost: run this again later, and only what is missing is sent.'
  if ($sentParts -gt 0) { Finish 1 'FAILED' ([string]$sentParts + ' part(s) sent, but not the places: ' + $script:WalksWhy + '.') }
  Finish 1 'FAILED' ('The places were not sent: ' + $script:WalksWhy + '.')
}
if ($waiting -eq 0) { $st['saves.done'] = $savedSign; Write-State $statePath $st }
$combat = Do-Combat $st
if ($null -eq $st['auto'] -and -not $Auto) { Ask-AutoStart $st; Write-State $statePath $st }
elseif ($st['auto'] -eq '1') { Say 'Nothing more to do: automatic sending is on, so this also happens by itself after you play.' }
else { Say 'Nothing more to do. Run this again after you have played.' }
$sentWords = [string]$sentParts + ' part(s)'   # for the list of runs: what went, without a name or a number of it
if ($went -eq 'sent') {
  if ($todo.Count -eq 0) { $sentWords = 'Places, ' + $script:WalksWhy } else { $sentWords += ', and places, ' + $script:WalksWhy }
} elseif ($todo.Count -eq 0) {
  # nothing of the guide's data went in this run: places were all there was, and they did not get their yes
  if ($combat -eq 'FAILED') { Finish 1 'FAILED' ('The combat numbers were not sent: ' + $script:CombatWhy + '.') }
  if ($combat -eq 'sent') { Finish 0 'sent' ('Combat numbers, ' + $script:CombatWhy + '.') }
  Finish 0 'not sent' 'The places did not get a yes.'
}
if ($combat -eq 'FAILED') { Finish 1 'FAILED' ($sentWords + ' sent, but not the combat numbers: ' + $script:CombatWhy + '.') }
if ($combat -eq 'sent') { Finish 0 'sent' ($sentWords + ', and combat numbers, ' + $script:CombatWhy + '.') }
Finish 0 'sent' ($sentWords + '.')
