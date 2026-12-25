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
# What this script does: it looks in the guide's saved file for those codes and for nothing else, sends them,
# and remembers what it sent so the same data is not sent twice. It changes no game file and needs no
# administrator rights. Run it with "Send my data.cmd" in this folder.
param(
  [switch]$Auto,            # started by the Startup shortcut: asks nothing, sends at most once in 20 hours
  [switch]$Setup,           # only ask whether to send at each Windows sign-in
  [string]$Wow = '',        # the game folder (the one that holds WTF); found from where this script is when empty
  [string]$Endpoint = '',   # for the tests: another address to post to
  [string]$Field = '',      # for the tests: the form field's name
  [string]$State = '',      # for the tests: another place for the "what was sent" file
  [string]$StartupDir = '', # for the tests: another folder for the Startup shortcut
  [string]$Answer = ''      # for the tests: the answers to the questions, a letter each (y or n)
)

# Where the codes go: the "formResponse" address of the author's form, and the name of the field that takes
# the code (the form's one question). Players can open the same form at forms.gle/oQCDgwnpdmfdC45J9 and paste
# a code by hand. With either line empty the script says so and sends nothing.
$FormUrl = 'https://docs.google.com/forms/d/e/1FAIpQLScUpTM01bRtffhjrr9LjjsJfKjZIhzIXkP4nbNSyZgP-FG3-Q/formResponse'
$FormField = 'entry.659937563'

$MaxCode = 32000          # the guide makes codes of 30,000 characters at most: the form refuses an answer past about 32,700
$MaxParts = 100
$AutoEvery = 20 * 3600    # seconds between sends when started by the Startup shortcut
$ShortcutName = 'Jartins Leveling Guide - send my data.lnk'
$script:Answers = $Answer
$script:Why = ''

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

function Find-Game {
  $tries = @()
  if ($Wow -ne '') {
    $tries += $Wow
  } else {
    # this folder may sit anywhere inside the game folder (beside WTF and Interface, in Interface\AddOns,
    # deeper): look in every folder above this script, then in the two places the game installs to
    $up = $PSScriptRoot
    for ($i = 0; $i -lt 40 -and $up; $i++) {
      $tries += $up
      $up = [System.IO.Path]::GetDirectoryName($up)
    }
    $tries += 'C:\Program Files (x86)\World of Warcraft\_forever_'
    $tries += 'C:\Program Files\World of Warcraft\_forever_'
  }
  foreach ($t in $tries) {
    if (Test-Path -LiteralPath (Join-Path $t 'WTF\Account')) { return (Resolve-Path -LiteralPath $t).Path }
  }
  return $null
}

# The codes the guide left in one saved file: $null when there are none, a table with "bad" set when what is
# there cannot be trusted (the file was cut short, or is not the guide's), else install id, digest and codes.
function Read-Staged([string]$path) {
  try { $text = [System.IO.File]::ReadAllText($path) } catch { return $null }
  $key = '["uploadCode"] = {'
  $at = $text.IndexOf($key)
  if ($at -lt 0) { return $null }
  # The table ends where its braces balance. The strings in it are codes, hex digits and numbers: none holds a brace.
  $rest = $text.Substring($at + $key.Length - 1)
  $depth = 0
  $end = -1
  foreach ($m in [regex]::Matches($rest, '[{}]')) {
    if ($m.Value -eq '{') { $depth++ } else { $depth-- }
    if ($depth -eq 0) { $end = $m.Index; break }
  }
  if ($end -lt 0) { return @{ bad = 'the saved file ends in the middle of the code' } }
  $block = $rest.Substring(0, $end + 1)
  $install = [regex]::Match($block, '\["pid"\] = "([0-9a-f]{6})"').Groups[1].Value
  $digest = [regex]::Match($block, '\["digest"\] = "([0-9a-f]{6})"').Groups[1].Value
  $quests = [regex]::Match($block, '\["quests"\] = (\d{1,7})').Groups[1].Value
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
  return @{ install = $install; digest = $digest; quests = $quests; codes = $codes; size = $size }
}

function Read-State([string]$path) {
  $s = @{}
  if (Test-Path -LiteralPath $path) {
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
    $dir = Split-Path -Parent $path
    if ($dir -ne '' -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $lines = @()
    foreach ($k in ($s.Keys | Sort-Object)) { $lines += ($k + '=' + $s[$k]) }
    [System.IO.File]::WriteAllLines($path, [string[]]$lines)
  } catch {
    Say ('Could not remember what was sent (' + $_.Exception.Message + '). The same data may be sent again next time.')
  }
}

# One code, as one answer to the form. True only when the form took it: a redirect (a form that asks for a
# sign-in) or an error page is a failure, and the code is sent again next time.
function Send-Code([string]$url, [string]$field, [string]$code) {
  try {
    $r = Invoke-WebRequest -Uri $url -Method Post -Body @{ $field = $code } -ContentType 'application/x-www-form-urlencoded' `
      -UseBasicParsing -TimeoutSec 90 -MaximumRedirection 0 -UserAgent 'Mozilla/5.0 (guide data uploader)' -ErrorAction Stop
    $status = [int]$r.StatusCode
    if ($status -ge 200 -and $status -lt 300) { return $true }
    $script:Why = 'the form answered ' + $status
    return $false
  } catch {
    $script:Why = $_.Exception.Message
    return $false
  }
}

function Set-AutoStart([bool]$on) {
  $dir = $StartupDir
  if ($dir -eq '') { $dir = [Environment]::GetFolderPath('Startup') }
  $lnk = Join-Path $dir $ShortcutName
  try {
    if (-not $on) {
      if (Test-Path -LiteralPath $lnk) { Remove-Item -LiteralPath $lnk -Force }
      return $true
    }
    $shell = New-Object -ComObject WScript.Shell
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = (Join-Path $PSScriptRoot 'Send my data.cmd')
    $s.Arguments = '-Auto'
    $s.WorkingDirectory = $PSScriptRoot
    $s.WindowStyle = 7   # minimised: it shows in the taskbar for a moment, it does not hide
    $s.Description = 'Sends the quest data the leveling guide collected to its author'
    $s.Save()
    return $true
  } catch {
    $script:Why = $_.Exception.Message
    return $false
  }
}

function Ask-AutoStart($state) {
  Say ''
  Say 'This program can run by itself each time you sign in to Windows, and send what your last play session'
  Say 'added. It does that with a shortcut in your Startup folder, which you can see and switch off under'
  Say 'Startup apps in Task Manager, or with "Automatic sending on or off" in this folder.'
  if (Ask 'Send new data each time you sign in to Windows?') {
    if (Set-AutoStart $true) {
      $state['auto'] = '1'
      Say 'Automatic sending is on.'
    } else {
      Say ('Could not make the Startup shortcut (' + $script:Why + '). Automatic sending stays off.')
      $state['auto'] = '0'
    }
  } else {
    Set-AutoStart $false | Out-Null
    $state['auto'] = '0'
    Say 'Automatic sending is off. Run "Send my data" whenever you like.'
  }
}

# ---------------------------------------------------------------- the run
$ProgressPreference = 'SilentlyContinue'
try {
  [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
  [System.Net.ServicePointManager]::Expect100Continue = $false
} catch { }

$statePath = $State
if ($statePath -eq '') { $statePath = Join-Path $env:LOCALAPPDATA 'JartinsLevelingGuide\uploader.txt' }
$st = Read-State $statePath

Say "Jartin's Leveling Guide: send my data"
Say ''

if ($Setup) {
  Ask-AutoStart $st
  Write-State $statePath $st
  exit 0
}

$url = $Endpoint
if ($url -eq '') { $url = $FormUrl }
$fld = $Field
if ($fld -eq '') { $fld = $FormField }
if ($url -eq '' -or $fld -eq '') {
  Say "This copy of the guide has no address to send to yet: its author has not set one up."
  Say 'You can still hand your data over yourself: type /jlg export in game and copy the code.'
  exit 2
}
$hostName = ([System.Uri]$url).Host

$game = Find-Game
if (-not $game) {
  Say 'Could not find the game folder (the one that holds WTF).'
  Say 'Put this folder anywhere inside the game folder (the one that holds WTF and Interface) and run it from there.'
  exit 2
}

# every account's saved file of the guide (never a .bak: that is the save before the last one)
$files = @(Get-ChildItem -Path (Join-Path $game 'WTF\Account\*\SavedVariables\JartinsLevelingGuide.lua') -ErrorAction SilentlyContinue)
if ($files.Count -eq 0) {
  Say 'The guide has not saved anything yet. Play with the addon on, log out of the game, then run this again.'
  exit 2
}
$found = @()
$seen = @{}
$damaged = 0
foreach ($f in $files) {
  $s = Read-Staged $f.FullName
  if ($null -eq $s) { continue }
  if ($s.ContainsKey('bad')) {
    $damaged++
    Say ('Skipped one saved file: ' + $s['bad'] + '.')
    continue
  }
  $id = $s['install'] + ' ' + $s['digest']
  if (-not $seen.ContainsKey($id)) { $seen[$id] = 1; $found += $s }
}
if ($found.Count -eq 0) {
  if ($damaged -gt 0) {
    Say 'Nothing was sent. Log out of the game once more (that writes the file again), then run this again.'
    exit 2
  }
  Say 'There is no upload code in the saved file yet. The guide makes it when the game saves:'
  Say 'log out of the game (or type /reload) once, then run this again.'
  Say 'If "Keep my data ready for the uploader" is off in the guide''s options (/jlg options), turn it on first.'
  exit 2
}

$epoch = New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)
$now = [int][Math]::Floor(([DateTime]::UtcNow - $epoch).TotalSeconds)
$todo = @()
foreach ($s in $found) {
  $was = $st['sent.' + $s['install']]
  $wasDigest = ''
  $wasWhen = 0
  if ($was) {
    $parts = $was.Split(' ')
    $wasDigest = $parts[0]
    if ($parts.Count -gt 1) { [int]::TryParse($parts[1], [ref]$wasWhen) | Out-Null }
  }
  if ($wasDigest -eq $s['digest']) {
    Say ('Install ' + $s['install'] + ': nothing new since the last send.')
  } elseif ($Auto -and $wasWhen -gt 0 -and ($now - $wasWhen) -lt $AutoEvery) {
    continue   # started by the shortcut: one send in 20 hours is enough
  } else {
    $todo += $s
  }
}
if ($todo.Count -eq 0) {
  if ($null -eq $st['auto'] -and -not $Auto -and $st['consent'] -eq '1') { Ask-AutoStart $st; Write-State $statePath $st }
  exit 0
}

if ($st['consent'] -ne '1') {
  if ($Auto) { exit 0 }   # never send before the player has said yes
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
    exit 0
  }
  $st['consent'] = '1'
  Write-State $statePath $st
}

$failed = $false
foreach ($s in $todo) {
  $ok = $true
  $n = 0
  foreach ($code in $s['codes']) {
    $n++
    if (-not (Send-Code $url $fld $code)) {
      $ok = $false
      Say ('Install ' + $s['install'] + ': part ' + $n + ' of ' + $s['codes'].Count + ' was not taken (' + $script:Why + ').')
      break
    }
  }
  if ($ok) {
    $st['sent.' + $s['install']] = $s['digest'] + ' ' + $now
    Write-State $statePath $st
    Say ('Sent: install ' + $s['install'] + ', ' + $s['quests'] + ' quests, ' + $s['codes'].Count + ' part(s). Thank you!')
  } else {
    $failed = $true
  }
}
if ($failed) {
  Say 'Not everything was sent. Nothing is lost: run this again later.'
  exit 1
}
if ($null -eq $st['auto'] -and -not $Auto) { Ask-AutoStart $st; Write-State $statePath $st }
exit 0
