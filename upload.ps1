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
# What this script does: it finds the game folder, looks in the guide's saved file for those codes and for
# nothing else, sends them, and remembers what it sent so the same data is not sent twice. It changes no game
# file and needs no administrator rights. Run it with "Send my data.cmd" in this folder.
#
# How it finds the game: it reads the names of folders in a few places (the folders above this one, the folder
# you typed last time, the game's entry in Windows' list of programs, Battle.net's list of its games, a game
# that is running, and the usual places on each drive). None of that is ever sent.
param(
  [switch]$Auto,            # started by the Startup shortcut: asks nothing, sends at most once in 20 hours
  [switch]$Setup,           # only ask whether to send at each Windows sign-in
  [string]$Wow = '',        # the game folder; when given, it is the only place looked in
  [string]$Endpoint = '',   # for the tests: another address to post to
  [string]$Field = '',      # for the tests: the form field's name
  [string]$State = '',      # for the tests: another place for the "what was sent" file
  [string]$StartupDir = '', # for the tests: another folder for the Startup shortcut
  [string]$Answer = '',     # for the tests: the answers to the questions, a letter each (y or n)
  [string]$Look = '',       # for the tests: a folder that plays this PC; nothing outside it is looked at
  [string]$Typed = '',      # for the tests: the folders typed when asked, with | between them
  [int]$Wait = 15           # for the tests: seconds between two looks for the internet
)

$Version = '1.1.0'

# Where the codes go: the "formResponse" address of the author's form, and the name of the field that takes
# the code (the form's one question). Players can open the same form at forms.gle/oQCDgwnpdmfdC45J9 and paste
# a code by hand. With either line empty the script says so and sends nothing.
$FormUrl = 'https://docs.google.com/forms/d/e/1FAIpQLScUpTM01bRtffhjrr9LjjsJfKjZIhzIXkP4nbNSyZgP-FG3-Q/formResponse'
$FormField = 'entry.659937563'

$MaxCode = 32000          # the guide makes codes of 30,000 characters at most: the form refuses an answer past about 32,700
$MaxParts = 100
$AutoEvery = 20 * 3600    # seconds between sends when started by the Startup shortcut
$KeepRuns = 10            # how many runs are remembered, a line each
$ShortcutName = 'Jartins Leveling Guide - send my data.lnk'
$LauncherName = 'Send my data.cmd'
$English = [System.Globalization.CultureInfo]::InvariantCulture
$script:Answers = $Answer
$script:TypedLeft = @($Typed.Split('|'))
$script:Why = ''          # why the last thing failed, for the window
$script:WhyKept = ''      # the same without details, for the list of runs
$script:Games = @()       # the game folders found: a table each, with "path" and "how"
$script:Lock = $null

function Say([string]$text) { if (-not $Auto) { Write-Host $text } }

function Ask([string]$question) {
  for ($try = 0; $try -lt 3; $try++) {
    if ($script:Answers.Length -gt 0) {
      $a = $script:Answers.Substring(0, 1)
      $script:Answers = $script:Answers.Substring(1)
    } elseif ($Answer -ne '') {
      return $false   # a test that gave too few answers: never wait at a prompt
    } else {
      $a = Read-Host ($question + ' (y/n)')
    }
    if ($a -match '^\s*[yY]') { return $true }
    if ($a -match '^\s*[nN]') { return $false }
  }
  return $false
}

# ---------------------------------------------------------------- what is kept between runs
function Read-State([string]$path) {
  $s = @{}
  if ([System.IO.File]::Exists($path)) {
    try {
      foreach ($line in [System.IO.File]::ReadAllLines($path)) {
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
    [System.IO.File]::WriteAllLines($path, [string[]]$lines)
  } catch {
    Say ('Could not remember what was sent (' + $_.Exception.Message + '). The same data may be sent again next time.')
  }
}

function Read-Runs {
  try { return @([System.IO.File]::ReadAllLines($runsPath) | Where-Object { $_ -ne '' }) } catch { return @() }
}

# One line about this run: the time, who started it, how it went. No names, no folders, no data.
function Note-Run([string]$word, [string]$text) {
  try {
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($runsPath)) | Out-Null
    $who = 'by hand'
    if ($Auto) { $who = 'by itself' }
    $line = [DateTime]::Now.ToString('yyyy-MM-dd HH:mm', $English) + ' | ' + $who + ' | ' + $word + ' | ' + $text
    $lines = @(@(Read-Runs) + $line | Select-Object -Last $KeepRuns)
    [System.IO.File]::WriteAllLines($runsPath, [string[]]$lines)
  } catch { }
}

# The end of every run: notes it, and keeps the window open when upload.ps1 was started without its launcher.
function Finish([int]$code, [string]$word, [string]$text) {
  if ($word -ne '') { Note-Run $word $text }
  if ($script:Lock) { $script:Lock.Close() }
  if (-not $Auto -and -not $env:JLG_LAUNCHER -and $Answer -eq '' -and -not [Console]::IsInputRedirected) {
    Write-Host ''
    Read-Host 'Press Enter to close this window' | Out-Null
  }
  exit $code
}

function When([double]$seconds) {
  $t = (New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)).AddSeconds($seconds).ToLocalTime()
  return $t.ToString('d MMM yyyy, HH:mm', $English)
}

# ---------------------------------------------------------------- finding the game
function Join([string]$a, [string]$b) { try { return [System.IO.Path]::Combine($a, $b) } catch { return '' } }

function Add-Game([string]$path, [string]$how) {
  if (-not [System.IO.Directory]::Exists((Join $path 'WTF\Account'))) { return }
  foreach ($g in $script:Games) { if ($g.path -ieq $path) { return } }
  $script:Games += @{ path = $path; how = $how }
}

# The game folders (those that hold WTF\Account) at a folder, in every folder above it, and in a "World of
# Warcraft" folder right beside any of these. The game keeps each of its versions in a folder of its own, such
# as _forever_, inside the World of Warcraft folder.
function Add-GamesNear([string]$path, [string]$how) {
  try { $at = [System.IO.Path]::GetFullPath($path).TrimEnd('\') } catch { return }
  if ($at -match '^[A-Za-z]:$') { $at += '\' }
  for ($i = 0; $i -lt 40 -and $at; $i++) {
    foreach ($root in @($at, (Join $at 'World of Warcraft'))) {
      Add-Game $root $how
      try { $inside = [System.IO.Directory]::GetDirectories($root, '_*_') } catch { $inside = @() }
      foreach ($d in $inside) { Add-Game $d $how }
    }
    if ($Look -ne '' -and $at -ieq $Look) { break }
    $at = [System.IO.Path]::GetDirectoryName($at)
  }
}

function Lines-Of([string]$path) { try { return @([System.IO.File]::ReadAllLines($path)) } catch { return @() } }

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
function Folders-FromBattleNet {
  $list = Join $env:ProgramData 'Battle.net\Agent\product.db'
  if ($Look -ne '') { $list = Join $Look 'product.db' }
  try {
    if (-not [System.IO.File]::Exists($list)) { return @() }
    $text = Read-Shared $list
    return @([regex]::Matches($text, '[A-Za-z]:[\\/][^\x00-\x1f"<>|?*:]+') | ForEach-Object { $_.Value } | Select-Object -Unique)
  } catch { return @() }
}

function Folders-FromRunningGame {
  if ($Look -ne '') { return Lines-Of (Join $Look 'running.txt') }
  return @(Get-Process -Name 'Wow*' -ErrorAction SilentlyContinue | ForEach-Object { try { $_.Path } catch { } } | Where-Object { $_ })
}

# The usual places on every fixed drive. Only these folders are tried; no drive is searched.
function Folders-Usual {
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

function Find-Games([string]$remembered) {
  if ($Wow -ne '') { Add-GamesNear $Wow 'the folder given'; return }
  Add-GamesNear $PSScriptRoot 'near this program'
  if ($testing -and $Look -eq '') { return }   # a test that names no PC to look at never looks at the real one
  if ($remembered) { Add-GamesNear $remembered 'the folder used before' }
  foreach ($f in (Folders-FromWindows)) { Add-GamesNear $f 'from Windows'' list of programs' }
  foreach ($f in (Folders-FromBattleNet)) { Add-GamesNear $f 'from Battle.net''s list of games' }
  foreach ($f in (Folders-FromRunningGame)) { Add-GamesNear $f 'the game that is running' }
  foreach ($f in (Folders-Usual)) { Add-GamesNear $f 'a usual place for the game' }
}

# every account's saved file of the guide in one game folder (never a .bak: that is the save before the last one)
function Saves-In([string]$game) {
  $out = @()
  try {
    foreach ($account in [System.IO.Directory]::GetDirectories((Join $game 'WTF\Account'))) {
      $f = Join $account 'SavedVariables\JartinsLevelingGuide.lua'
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

# Asks for the folder until the guide's saved file is found there; an empty answer or a third miss ends it. The
# folder is remembered when the game is in it, also when the guide has not saved anything there yet.
function Ask-Folder($state) {
  Say ''
  Say 'Where is World of Warcraft on this PC? Type or paste the folder, or drag the folder into this window,'
  Say 'then press Enter. To find it: in Battle.net click the gear beside the Play button, then Show in Explorer.'
  Say 'To stop, press Enter without typing anything.'
  for ($try = 0; $try -lt 3; $try++) {
    if ($Typed -ne '' -or $Answer -ne '') {   # a test: never wait at a prompt
      $t = ''
      if ($script:TypedLeft.Count -gt 0) { $t = $script:TypedLeft[0]; $script:TypedLeft = @($script:TypedLeft | Select-Object -Skip 1) }
    } else {
      $t = '' + (Read-Host 'Folder')   # (nothing at all when the window's input is closed)
    }
    $t = $t.Trim()
    if ($t -match '^"(.*)"$' -or $t -match "^'(.*)'$") { $t = $Matches[1].Trim() }   # a dragged folder comes in quotes
    if ($t -eq '') { return }
    if ($t -notmatch '^([A-Za-z]:|\\\\)') {
      Say 'That is not a whole folder name. It starts with a drive, such as D:\Games\World of Warcraft.'
      continue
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
      Say 'Found it. This program remembers the folder (on this PC only; it is never sent).'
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
function Read-Staged([string]$path) {
  try { $text = Read-Shared $path } catch { return @{ bad = 'it could not be read, another program is using it'; again = $true } }
  $key = '["uploadCode"] = {'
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
  $made = [double]('0' + [regex]::Match($block, '\["at"\] = (\d{1,11})').Groups[1].Value)
  if ($install -eq '' -or $digest -eq '' -or -not [regex]::IsMatch($block, '\["v"\] = 1,')) {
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
  if ($codes.Count -gt $MaxParts) { return @{ bad = 'the saved file holds too many codes' } }
  return @{ install = $install; digest = $digest; quests = $quests; codes = $codes; size = $size; made = $made }
}

# The game may be writing the file at this moment: what could not be read whole is read again a little later.
function Read-StagedPatiently([string]$path) {
  $s = Read-Staged $path
  for ($try = 0; $try -lt 2 -and $s -and $s.ContainsKey('again'); $try++) {
    Start-Sleep -Milliseconds 1500
    $s = Read-Staged $path
  }
  return $s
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
      $script:Why = 'the form could not be reached, is the internet working? Windows says: ' + $_.Exception.Message
      return $false
    }
  }
  $script:WhyKept = 'the form answered ' + $status
  if ($status -ge 300 -and $status -lt 400) { $script:WhyKept = 'the form is closed or wants a sign-in' }
  $script:Why = $script:WhyKept
  return $false
}

# ---------------------------------------------------------------- automatic sending
# Why the Startup shortcut should not lead to this folder, or '' when it may.
function Bad-Place {
  $temp = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath()).TrimEnd('\') + '\'
  if (($PSScriptRoot + '\').StartsWith($temp, [System.StringComparison]::OrdinalIgnoreCase)) {
    return 'this folder is a temporary one that Windows empties'
  }
  if (($PSScriptRoot + '\') -match '\\Interface\\AddOns\\JartinsLevelingGuide\\') {
    return 'this folder is inside the addon''s own folder, which is replaced when the addon is updated'
  }
  return ''
}

function Shortcut-Path {
  $dir = $StartupDir
  if ($dir -eq '') { $dir = [Environment]::GetFolderPath('Startup') }
  return (Join $dir $ShortcutName)
}

function Set-AutoStart([bool]$on) {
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
    $s.TargetPath = (Join $PSScriptRoot $LauncherName)
    $s.Arguments = '-Auto'
    $s.WorkingDirectory = $PSScriptRoot
    $s.WindowStyle = 7   # minimised: it shows in the taskbar for a moment, it does not hide
    $s.Description = 'Sends the quest data the leveling guide collected to its author'
    $s.Save()
    return $true
  } catch {
    $script:Why = 'Windows says: ' + $_.Exception.Message
    return $false
  }
}

# Windows marks files that came from the internet and may ask before it starts them, at every sign-in too.
function Tell-Mark {
  $mark = $null
  try { $mark = Get-Item -LiteralPath (Join $PSScriptRoot $LauncherName) -Stream Zone.Identifier -ErrorAction SilentlyContinue } catch { }
  if ($mark) {
    Say 'Windows may ask at each sign-in whether to run it, because it came from the internet. To stop that: right-click'
    Say '"Send my data" in this folder, choose Properties, tick Unblock, then OK.'
  }
}

# When automatic sending is on, its shortcut has to lead to this copy. A copy that was moved, or that went away
# with an old version of the addon, leaves one that leads nowhere, and Windows says nothing about it.
function Repair-AutoStart($state) {
  if ($Auto -or $state['auto'] -ne '1') { return }
  $lnk = Shortcut-Path
  $leads = ''
  if ([System.IO.File]::Exists($lnk)) {
    try { $leads = [string](New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath } catch { }
    if ($leads -ieq (Join $PSScriptRoot $LauncherName)) { Tell-Idle $state; return }
    $what = 'led to a folder that is gone'
    if ($leads -ne '' -and [System.IO.File]::Exists($leads)) { $what = 'led to another copy of this program' }
  } else {
    $what = 'was gone'
  }
  if (Set-AutoStart $true) {
    Say ('Automatic sending is on, but its Startup shortcut ' + $what + '. Repaired: it starts this copy now.')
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
  if ($now - $seen -lt 7 * 86400) { return }
  Say ('Automatic sending is on, but it has not run by itself since ' + (When $seen) + '. It runs when you sign in to')
  Say 'Windows; waking the PC from sleep is not enough. If you did sign in since then: open Task Manager, Startup apps, and'
  Say 'see that "Send my data" is not disabled there.'
  Tell-Mark
  Say ''
}

function Ask-AutoStart($state) {
  Say ''
  Say 'This program can run by itself each time you sign in to Windows, and send what your last play session'
  Say 'added. It does that with a shortcut in your Startup folder, which you can see and switch off under'
  Say 'Startup apps in Task Manager, or with "Automatic sending on or off" in this folder.'
  if (Ask 'Send new data each time you sign in to Windows?') {
    if (Set-AutoStart $true) {
      $state['auto'] = '1'
      $state['autoseen'] = $now
      Say 'Automatic sending is on. Leave this folder where it is; if you move it, run "Send my data" once.'
      Tell-Mark
    } else {
      Say ('Automatic sending stays off: no Startup shortcut was made (' + $script:Why + ').')
      $state.Remove('auto')
    }
  } else {
    Set-AutoStart $false | Out-Null
    $state['auto'] = '0'
    Say 'Automatic sending is off. Run "Send my data" whenever you like.'
  }
}

# ---------------------------------------------------------------- the run
Say ("Jartin's Leveling Guide: send my data, version " + $Version)
Say ''

if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
  Say 'Windows does not let this program work on this PC: a security setting (Smart App Control, or a rule set by'
  Say 'whoever looks after the PC) holds scripts back. Nothing was sent. You can hand your data over yourself:'
  Say 'type /jlg export in game, copy the code and paste it at forms.gle/oQCDgwnpdmfdC45J9'
  exit 2
}

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
  [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
  [System.Net.ServicePointManager]::Expect100Continue = $false
} catch { }

$testing = ($Endpoint -ne '' -or $Look -ne '')
if ($testing -and ($State -eq '' -or $StartupDir -eq '')) {
  Say 'A test has to name its own -State and -StartupDir.'
  exit 2
}
if ($Look -ne '') { $Look = [System.IO.Path]::GetFullPath($Look).TrimEnd('\') }
$statePath = $State
if ($statePath -eq '') { $statePath = Join $env:LOCALAPPDATA 'JartinsLevelingGuide\uploader.txt' }
$runsPath = Join ([System.IO.Path]::GetDirectoryName($statePath)) 'uploader-runs.txt'

trap {
  Say ('Something went wrong that this program did not expect: ' + $_.Exception.Message)
  Say 'Run it again. If it happens every time, please tell the guide''s author what this window says.'
  Finish 1 'FAILED' 'The program stopped at an error it did not expect.'
}

# one run at a time, so that a run by hand and one started at sign-in never send the same data twice
try {
  [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($statePath)) | Out-Null
  $script:Lock = New-Object System.IO.FileStream(($statePath + '.lock'), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite,
    [System.IO.FileShare]::None, 8, [System.IO.FileOptions]::DeleteOnClose)
} catch {
  if ([System.IO.File]::Exists($statePath + '.lock')) {
    Say 'This program is already running, perhaps by itself. Wait a minute, then run it again.'
    Finish 2 '' ''
  }
  Say ('This program cannot keep its small file (' + $_.Exception.Message + '), so it cannot remember what it sends.')
  if ($Auto) { exit 2 }   # it could send the same data at every sign-in
}
$st = Read-State $statePath
$epoch = New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)
$now = [int][Math]::Floor(([DateTime]::UtcNow - $epoch).TotalSeconds)
if ($Auto) { $st['autoseen'] = $now; Write-State $statePath $st }

if ($Setup) {
  Ask-AutoStart $st
  Write-State $statePath $st
  Finish 0 '' ''
}

$lastSent = 0
foreach ($k in $st.Keys) {
  if ($k -like 'sent.*') {
    $t = 0
    if ([int]::TryParse(($st[$k] + ' ').Split(' ')[1], [ref]$t) -and $t -gt $lastSent) { $lastSent = $t }
  }
}
if ($lastSent -gt 0) { Say ('Last time data was sent from this PC: ' + (When $lastSent) + '.') }
$lastAuto = @(Read-Runs | Where-Object { $_ -like '* | by itself | *' } | Select-Object -Last 1)
if ($lastAuto.Count -gt 0 -and $lastAuto[0] -like '* | FAILED | *') {
  $p = $lastAuto[0] -split ' \| ', 4
  Say ('The last automatic run (' + $p[0] + ') did not work. ' + $p[3])
}
Repair-AutoStart $st
if (-not $Auto -and $st['auto'] -eq '1') { Write-State $statePath $st }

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

# ---- the codes in it
$found = @()
$damaged = 0
foreach ($g in $script:Games) {
  foreach ($f in @(Saves-In $g.path)) {
    Say ('Saved file of the guide: ' + $g.path + ' (' + $g.how + '), written ' +
      [System.IO.File]::GetLastWriteTime($f).ToString('d MMM yyyy, HH:mm', $English) + '.')
    if ($g.how -eq 'the game that is running' -and -not $st['folder']) { $st['folder'] = $g.path }   # it will not always be running
    $s = Read-StagedPatiently $f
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
if ($found.Count -eq 0) {
  if ($damaged -gt 0) {
    Say 'Nothing was sent. Log out of the game once more (that writes the file again), then run this again.'
    Finish 2 'FAILED' 'The saved file could not be read whole.'
  }
  Say 'There is no upload code in the saved file yet. The guide makes it when the game saves:'
  Say 'log out of the game (or type /reload) once, then run this again.'
  Say 'If "Keep my data ready for the uploader" is off in the guide''s options (/jlg options), turn it on first.'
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
    $waiting++   # started by the shortcut: one send in 20 hours is enough
  } else {
    $todo += $s
  }
}
if ($todo.Count -eq 0) {
  if ($null -eq $st['auto'] -and -not $Auto -and $st['consent'] -eq '1') { Ask-AutoStart $st }
  Write-State $statePath $st
  if ($waiting -gt 0) { Finish 0 'waited' 'The last send was less than 20 hours ago.' }
  Say 'Nothing to do now. Play with the guide on, log out, and run this again.'
  Finish 0 'nothing new' 'Everything had been sent before.'
}

if ($st['consent'] -ne '1') {
  if ($Auto) { Finish 0 'waited' 'Nobody has said yes to sending yet.' }   # never send before the player has said yes
  Say 'This sends the data the guide collected to the guide''s author, to make the guide better for everyone:'
  Say 'quest givers, turn-in NPCs, quest levels, objective spots, flight masters and flight paths, docks, zone'
  Say 'map placement and dungeon drops. Yours, and what other copies of the guide passed to yours in game,'
  Say 'under random install ids. No character names, account names, chat, gear or passwords.'
  Say ''
  Say ('It goes to a form at ' + $hostName + ' that the author owns. The answers are kept in a sheet that can be read')
  Say 'by anyone who has its address, so count the data as public. The site sees your internet address, as any'
  Say 'web page does; the author does not.'
  Say ''
  foreach ($s in $todo) {
    Say ('Ready: install ' + $s['install'] + ', ' + $s['quests'] + ' quests, ' + $s['size'] + ' characters in ' + $s['codes'].Count + ' part(s).')
  }
  Say ''
  if (-not (Ask 'Send it?')) {
    Say 'Nothing was sent.'
    Write-State $statePath $st
    Finish 0 'not sent' 'The answer was no.'
  }
  $st['consent'] = '1'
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
if ($null -eq $st['auto'] -and -not $Auto) { Ask-AutoStart $st; Write-State $statePath $st }
elseif ($st['auto'] -eq '1') { Say 'Nothing more to do: automatic sending is on, so this also happens by itself when you sign in to Windows.' }
else { Say 'Nothing more to do. Run this again after you have played.' }
Finish 0 'sent' ([string]$sentParts + ' part(s).')
