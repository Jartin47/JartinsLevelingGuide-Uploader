"""The tests of the uploader. The real script is run against made-up computers (tests/harness.py) and a web server
on this computer that plays the form. Nothing reaches the internet, and nothing of this computer's own game is read.

    python tests/run.py                     everything this computer and its PowerShell can run
    python tests/run.py sending combat      only these parts

The parts: files, sending (tests 1 to 9), finding (10 to 18), combat (19 to 24), places (51 to 62: the places where
a creature that walks around was seen, and the program as it was released before, which git has to give),
background (Windows: 25 to 34 and the file the part that stays writes), systems (a Mac and Linux: where the game and
the notes are, what is asked), auto (a Mac and Linux: automatic sending, with stand-ins for the system's own tools,
tests/stand_ins.py). Test 63, the places with the part that stays, is in "background" and in "auto". So is the update
from version 1.4.1, whose start files had other names: 64 and 65 in "background", 66 in "auto" (git has to give 1.4.1).
And names (67 and 68: the question whether to delete the start files by their old names, and the list of what the
released versions held, which is worked out again from git's history).
Windows' own rules need Windows; a Mac's and Linux' rules are run on every system, on made-up computers.
"""
import datetime, hashlib, io, os, plistlib, re, shutil, socket, subprocess, tempfile, threading, time, urllib.parse, zipfile

import combat_log, combat_reader, harness, stand_ins
from harness import (FIELD, PRIVATE, REAL, RULES, SRC, WINDOWS, Form, MadeUpPC, answers, check_request, check_runs, core, edition, end_all,
                     env, made_up_blob, made_up_places, powershell, ps_command, ps_file, saved_file, scratch, serve, started_here, tool_copy,
                     walks_field)

PARTS = ("files", "sending", "finding", "combat", "places", "background", "systems", "auto", "names")
MARK = combat_reader.MARK
# the script as version 1.4.0 was released: the id git gives its text, and that text's SHA-256 fingerprint
RELEASED_140 = ("123081ca747aab431cb93c0b9dcbd14969a28abe", "758d383f13610bce0952df551866a418dbd6a040a9cf73512ab33c80b63ad683")
# the game folder on a made-up computer, and a second one
GAME = {"Windows": "drives/D/Games/World of Warcraft/_forever_", "Mac": "Applications/World of Warcraft/_forever_",
        "Linux": "home/.wine/drive_c/Program Files (x86)/World of Warcraft/_forever_"}
SECOND = {"Windows": "drives/C/World of Warcraft/_forever_", "Mac": "Users/Shared/World of Warcraft/_forever_",
          "Linux": "home/Games/wow/drive_c/World of Warcraft/_forever_"}
# ... and the one the program itself lies in, three folders down
AROUND = {"Windows": "drives/C/Program Files (x86)/World of Warcraft/_forever_", "Mac": GAME["Mac"], "Linux": GAME["Linux"]}
START_FILES = ("Mac - Send my data.command", "Linux - Send my data.sh")
SWITCH_FILES = ("Mac - Automatic sending on or off.command", "Linux - Automatic sending on or off.sh")
PATIENCE = 300  # seconds: how long a check of the part that stays waits for something to happen (it goes on at once when it has)
LONGEST = 900   # seconds: the longest such a check waits for a send that has begun
TRIES = 5       # how often a check is played again when this computer, and not the program, was too slow for it
# what a player gets: the files of a release's zip
PLAYER_FILES = ("Windows - Send my data.cmd", "Windows - Automatic sending on or off.cmd") + START_FILES + SWITCH_FILES + ("upload.ps1", "README.txt", "LICENSE")
# the two files a player starts, by system: the one that sends, and the one that switches automatic sending on or off
STARTS = {"Windows": PLAYER_FILES[:2], "Mac": (START_FILES[0], SWITCH_FILES[0]), "Linux": (START_FILES[1], SWITCH_FILES[1])}
# Windows: what the two were called up to version 1.4.1, by what they are called now
WAS = {"Windows - Send my data.cmd": "Send my data.cmd", "Windows - Automatic sending on or off.cmd": "Automatic sending on or off.cmd"}
NOW = dict((old, new) for new, old in WAS.items())
# version 1.4.1 as it was released, the last one with the old names, as a player unpacked it: of each file the id git
# gives its text, and that text's SHA-256 fingerprint
RELEASED_141 = {
    "upload.ps1": ("22e986ac5028fd1a1ca7896a34872f7ca6e68dbd", "eaccb9ef9991672368b14f07a360ca488687e7ddd73c778cb35a1a0c8488021c"),
    "Send my data.cmd": ("7f45cd0d29cbc5239dc1fceb6f2d66961f4a3a0a", "f4729aca6fce36841a807efb07d80bc0531851f67fa86c13c402c264876476dc"),
    "Automatic sending on or off.cmd": ("865c03bf96a2c650567ee8a34a63418ff1dd8fd4", "83fb70c8fb405c17b207d88647a12bb92f403bcddec357bdd03cdb8fe46aa6a5"),
    "Send my data.command": ("dd11036be45344b5881a9f92bda37ef2e348cd06", "77c72c9ea970bb528095b2741d166a3800fa13c9da5c7e3914c78aa67ddb3b09"),
    "Send my data.sh": ("dd11036be45344b5881a9f92bda37ef2e348cd06", "77c72c9ea970bb528095b2741d166a3800fa13c9da5c7e3914c78aa67ddb3b09"),
    "Automatic sending on or off.command": ("66d45f5146339d6dabbf42031033ac580a56ea91", "39c6d67ac3fcb1b43709d7cfa59f0ee4b9247bdd4551096345c16bec5ce83077"),
    "Automatic sending on or off.sh": ("66d45f5146339d6dabbf42031033ac580a56ea91", "39c6d67ac3fcb1b43709d7cfa59f0ee4b9247bdd4551096345c16bec5ce83077"),
    "README.txt": ("2de69543005d0ae9cf869d43c7ded51853f7b379", "0550421fa07753b84e1ee924f21a6d035659e31ca90c42e01f9b66de8284b938"),
    "LICENSE": ("f288702d2fa16d3cdf0035b15a9fcbc552cd88e7", "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986")}
# ... and "Automatic sending on or off.cmd" of version 1.0
SWITCH_10 = ("bc92f4ae56d89cd89443341311520fff35b176c5", "cab5c2a30deb9a7ba3e6e378d1135eba1f2f313e068e02458d09e492fcefb172")
OLD_NAMES = sorted(n for n in RELEASED_141 if n not in PLAYER_FILES)   # its six start files


class Round:
    """One round of tests: a folder for its made-up computers, the form, and the codes to send."""
    def __init__(self, tmp, url, blob, reader):
        parts = blob.split()
        assert len(parts) >= 6, "no upload codes were given"
        self.pid, self.digest, self.quests, self.codes = parts[0], parts[1], parts[3], parts[4:]
        assert len(self.codes) >= 2 and all(c.startswith("JLG1." + self.pid + ".") for c in self.codes), "the codes look wrong"
        self.one, self.tmp, self.url, self.reader, self.count = self.codes[:1], tmp, url, reader, 0
        self.sent, self.combat = [], []   # what the form got: the data codes of test 2, a record of combat numbers of test 19
        self.go = harness.GoOn()          # what failed, in a run that goes on after a failure (JLG_TESTS_GO_ON=1)

    def case(self, what):
        """A stretch of a check that stands for itself: see harness.GoOn. Without JLG_TESTS_GO_ON=1 it is run as if
        the "with" were not there."""
        return self.go.case(what)

    def pc(self, rules="Windows", url=None, **kw):
        self.count += 1
        return MadeUpPC(os.path.join(self.tmp, "%s%d" % (rules[0].lower(), self.count)), url or self.url, rules, **kw)

    def ok(self, p, what, *args, expect=None, **kw):
        code, out, reqs = p.run(*args, **kw)
        expect = self.one if expect is None else expect
        assert code == 0 and answers(reqs) == expect, "%s: ended with %d, %d requests\n%s" % (what, code, len(reqs), out)
        return out


def raw(name):
    return io.open(os.path.join(SRC, name), "rb").read()


def put_141(folder, *names):
    """Puts version 1.4.1 into a folder, as it was released (see harness.released: the form's address is taken out of
    the program): all nine files of its zip, or only those that are named."""
    os.makedirs(folder, exist_ok=True)
    for name in names or sorted(RELEASED_141):
        at = os.path.join(folder, name)
        if name == "upload.ps1":
            io.open(at, "w", encoding="ascii", newline="").write(harness.released(*RELEASED_141[name]))
        else:
            io.open(at, "wb").write(harness.released_file(*RELEASED_141[name]))
        if not WINDOWS and name.endswith((".command", ".sh")):
            os.chmod(at, 0o755)   # as the zip marks them


def unzip_over(p, new):
    """What a player does who unzips this version over the folder of the old one: every file of the new one is put
    there, and what has another name stays."""
    shutil.copytree(new, p.tool, dirs_exist_ok=True)


def old_files(folder):
    """The six start files by their old names, those that are there, with what is in them."""
    return dict((n, io.open(os.path.join(folder, n), "rb").read()) for n in OLD_NAMES if os.path.exists(os.path.join(folder, n)))


def function_text(name):
    """One function of upload.ps1, as it is written there."""
    text = io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii", newline="").read().replace("\r\n", "\n")
    at = re.search(r"\nfunction %s[ (]" % re.escape(name), text).start() + 1
    return text[at:text.index("\n}\n", at) + 2]


def check_files():
    """What the files themselves have to be, before anything is run."""
    for name in ("upload.ps1", "Windows - Send my data.cmd", "Windows - Automatic sending on or off.cmd", "README.txt"):
        data = raw(name)
        assert all(b < 128 for b in data), "%s is not plain ASCII (Windows PowerShell reads other bytes wrongly)" % name
        assert b"\n" not in data.replace(b"\r\n", b""), "%s needs CRLF line ends" % name
    for pair in (START_FILES, SWITCH_FILES):
        start = raw(pair[0])
        assert start == raw(pair[1]), "%s and %s are not the same file" % pair
        assert all(b < 128 for b in start) and b"\r" not in start, "%s is not plain ASCII with Unix line ends" % pair[0]
        assert start.startswith(b"#!/bin/sh\n"), pair[0] + " has to begin with #!/bin/sh"
    start = raw(START_FILES[0])
    sums = dict(re.findall(r"(?m)^SUM_(\w+)=([0-9a-f]{64})$", start.decode("ascii")))
    assert sorted(sums) == ["linux_arm64", "linux_x64", "osx_arm64", "osx_x64"] and len(set(sums.values())) == 4, "the four fingerprints: %s" % sorted(sums)
    # the address the shipped script posts to: both lines empty, or a form's own "formResponse" address and its field
    shipped = raw("upload.ps1").decode("ascii")
    form = re.search(r"(?m)^\$FormUrl = '([^']*)'", shipped).group(1)
    field = re.search(r"(?m)^\$FormField = '([^']*)'", shipped).group(1)
    assert (form == "" and field == "") or (
        re.fullmatch(r"https://docs\.google\.com/forms/d/e/[A-Za-z0-9_-]{40,}/formResponse", form) and re.fullmatch(r"entry\.\d+", field)), \
        "upload.ps1's address lines look wrong: %r %r" % (form, field)
    # the new start files tell upload.ps1 that they are the new ones ("Automatic sending" for a Mac and Linux starts
    # "Send my data", which tells it)
    for name in ("Windows - Send my data.cmd", "Windows - Automatic sending on or off.cmd", START_FILES[0]):
        assert re.findall(r"JLG_LAUNCHER=(\d)", raw(name).decode("ascii")) == ["2"], "%s does not set JLG_LAUNCHER to 2" % name
    version = re.search(r"(?m)^\$Version = '(\d+\.\d+\.\d+)'", shipped).group(1)
    first = raw("README.txt").decode("ascii").splitlines()[0]
    assert first.strip().endswith("version " + version), "README.txt and upload.ps1 should name the same version: %r, %s" % (first, version)
    # a Mac and Linux start a file only when it is marked as a program: the mark is in git, and a zip made by git keeps it
    if os.path.exists(os.path.join(SRC, ".git")) and shutil.which("git"):
        listed = subprocess.run(["git", "-C", SRC, "ls-files", "-s", "--"] + list(START_FILES + SWITCH_FILES), capture_output=True, text=True).stdout.splitlines()
        if listed:
            assert len(listed) == 4 and all(l.startswith("100755 ") for l in listed), "a start file is not marked as a program in git: %s" % listed
        # ... and a zip that git makes of the last commit keeps the mark, and every file's line ends, whatever this
        # computer's git is set to do with line ends (not looked at while the start files are in no commit yet)
        made = subprocess.run(["git", "-C", SRC, "archive", "--format=zip", "HEAD", "--"] + list(PLAYER_FILES), capture_output=True)
        if made.returncode == 0:
            with zipfile.ZipFile(io.BytesIO(made.stdout)) as z:
                assert sorted(z.namelist()) == sorted(PLAYER_FILES), "a zip of the last commit holds %s" % z.namelist()
                for info in z.infolist():
                    data, unix = z.read(info), info.filename in START_FILES + SWITCH_FILES
                    if unix:
                        assert b"\r" not in data, "in a zip made by git, %s has lost its Unix line ends" % info.filename
                        assert info.create_system == 3 and (info.external_attr >> 16) & 0o111 == 0o111, \
                            "in a zip made by git, %s is not marked as a program" % info.filename
                    elif info.filename != "LICENSE":
                        assert b"\n" not in data.replace(b"\r\n", b""), "in a zip made by git, %s has lost its Windows line ends" % info.filename
    if not WINDOWS:
        assert all(os.access(os.path.join(SRC, n), os.X_OK) for n in START_FILES + SWITCH_FILES), "a start file is not marked as a program here"
    # automatic sending on a Mac and on Linux: nothing is ever done as an administrator, and the only programs of the
    # system the script runs are the four it names; the line the system is told to run is the one the stand-ins know
    for word in ("sudo", "pkexec", "doas", "/Library/LaunchDaemons", "/Library/LaunchAgents/", "/etc/", "--system", "--global", "loginctl", "crontab"):
        assert word not in shipped, "upload.ps1 says %r" % word
    tools = set(re.findall(r"Run-Tool '([^']+)'", shipped))
    assert tools == {"launchctl", "systemctl", "id", "cp"}, "the programs of the system that upload.ps1 runs: %s" % sorted(tools)
    line = re.search(r"(?m)^\$EntryLine = '([^']+)'\r?$", shipped).group(1)
    assert line == stand_ins.LINE, "the line the system is told to run is not the one tests/stand_ins.py knows:\n%s" % line
    # (it stands in single quotes in a systemd user service: there a backslash begins an escape, % a specifier, and a
    #  single quote would end the word; systemd.syntax, "Quoting", and systemd.unit, "Specifiers")
    assert not set(line) & set("\\'%"), "the line the system is told to run holds a letter systemd reads in its own way: %s" % sorted(set(line) & set("\\'%"))
    assert "'%s'" % stand_ins.LABEL in shipped and "'%s'" % stand_ins.UNIT in shipped, "the names of the launch agent and of the user service are not the stand-ins' own"
    # a PowerShell that is too old (6 or older, found under the name pwsh): the window says which one it is, what is
    # needed, and how to get on. (Read in the text only: there is no such PowerShell here to run it with.)
    old = shipped[shipped.index("$PSVersionTable.PSVersion.Major -lt 7"):][:1600]
    for words in ("needs PowerShell 7 or newer", "$PSVersionTable.PSVersion + ', which is too old", "install-powershell-on-macos", "linux-overview",
                  "offers to fetch PowerShell 7 into this", "Windows - Send my data.cmd"):
        assert words in old, "what a PowerShell that is too old is told lacks %r" % words
    # the part that stays: the new text goes over the old one, and only then the file is cut to its length
    write = function_text("Write-Watch")
    assert 0 < write.index(".Write(") < write.index(".SetLength(") and "SetLength(0)" not in write, "Write-Watch empties its file before it writes"
    # GitHub's workflow (it is in the repository, not in a player's folder): it may read the repository and nothing
    # more, names no secret and nobody's action, and has its tests go on after a failure
    flow = os.path.join(SRC, ".github", "workflows", "tests.yml")
    if os.path.isfile(flow):
        text = io.open(flow, encoding="utf-8").read().replace("\r\n", "\n")
        assert "\npermissions:\n  contents: read\n" in text and text.count("permissions:") == 1, "the workflow's rights are not \"contents: read\" alone"
        for word in ("uses:", "secrets.", "GITHUB_TOKEN", "pull_request_target", "write-all", ": write"):
            assert word not in text, "the workflow says %r" % word
        assert "\nenv:\n  JLG_TESTS_GO_ON: \"1\"\n" in text, "the workflow does not have the tests go on after a failure"
    check_reach()
    return version


def check_reach():
    """Read in the text, before anything is run: nothing a test starts can reach this computer's own uploader or its
    own game. That matters where the tests run on a PC whose player uses the uploader: there its notes and its copy
    of itself lie in %LOCALAPPDATA%\\JartinsLevelingGuide, its shortcut lies in the Startup folder, and its part
    that stays is running.
    The program: it takes those real places only where -State or -StartupDir is empty, and a run that carries a
    word of the tests (-Endpoint, -Pace, -Look) ends before that unless it names both. The copy it deletes lies
    beside the notes and nowhere else. The game is looked for inside -Look alone. It ends no process but one it
    started itself. The part that stays is told to end by a signal of Windows that has a name; the name is made from
    the notes' place, so a test's signal is not a player's, and the program shares no other named thing with the
    programs around it.
    The tests: they name none of this computer's own places, they look for what runs only in their own folders, and
    they end a process only by its number. (check_own_places runs the first of these.)
    It also reads the program as it was before a no deleted the copy on Windows (1.4.0 up to commit a647c73, which
    has no $CopyMark): the kit for a second PC runs the new tests against that one too, and reads it first."""
    t = raw("upload.ps1").decode("ascii").replace("\r\n", "\n")

    def once(words, what):
        assert t.count(words) == 1, "upload.ps1, %s: these words stand in it %d times, and the tests count on once:\n%s" % (what, t.count(words), words)
        return t.index(words)

    # the notes (and with them the lock, the files of the part that stays, and the copy on the PC)
    notes = once("$statePath = $State\nif ($statePath -eq '') {\n  if ($OS -eq 'Windows') { $statePath = Join $env:LOCALAPPDATA 'JartinsLevelingGuide\\uploader.txt' }\n",
                 "the notes are in %LOCALAPPDATA% only when -State names no place")
    once("$env:LOCALAPPDATA", "%LOCALAPPDATA% is read in one place")
    # the Startup folder
    once("  $dir = $StartupDir\n  if ($dir -eq '') { $dir = [Environment]::GetFolderPath('Startup') }\n", "the real Startup folder only when -StartupDir names none")
    once("GetFolderPath('Startup')", "the real Startup folder is asked for in one place")
    # a run with a word of the tests ends before either, unless it names its own
    words = once("$testing = ($Endpoint -ne '' -or $Pace -ne '' -or $Look -ne '')\n", "what makes a run a test's")
    once("$testing =", "what makes a run a test's is said in one place")
    held = once("if ($testing -and $OS -eq 'Windows' -and ($State -eq '' -or $StartupDir -eq '')) {\n  Say 'A test has to name its own -State and -StartupDir.'\n  exit 2\n}\n",
                "a test's run on Windows ends unless it names its own notes and Startup folder")
    held_too = once("if ($testing -and $OS -ne 'Windows' -and $State -eq '' -and $Look -eq '') {\n  Say 'A test has to name its own -State, or a made-up PC with -Look.'\n  exit 2\n}\n",
                    "a test's run on a Mac or Linux ends unless it names its own notes or a made-up PC")
    assert words < held < held_too < notes, "upload.ps1: a test's run is not held back before the place of the notes is chosen"

    # the copy on the PC: the folder "Uploader" beside the notes, and nothing but that folder
    once("\nfunction Local-Dir { return [System.IO.Path]::GetFullPath((Join ([System.IO.Path]::GetDirectoryName($statePath)) 'Uploader')) }\n",
         "the copy's folder is the folder Uploader beside the notes")
    copy = function_text("Remove-Copy")
    deletes = re.findall(r"\]::Delete\(([^)]*)\)", copy)
    before = "$CopyMark" not in t   # the program of before: a no deleted no copy on Windows
    assert "\n  $dir = Local-Dir\n" in copy, "upload.ps1, Remove-Copy: what it deletes is not the copy's folder"
    if before:
        assert deletes == ["$dir, $true"] and 0 < copy.index("if ($OS -ne 'Mac' -or ") < copy.index("Delete($dir, $true)"), \
            "upload.ps1 (the program of before), Remove-Copy deletes something on another system than a Mac: %s" % deletes
    else:
        assert "$f = Join $dir $n\n" in copy and "\n  $mark = Join $dir $CopyMark\n" in copy, "upload.ps1, Remove-Copy: what it deletes is not named from the copy's folder"
        assert deletes == ["$dir, $true", "$f", "$mark", "$dir"], "upload.ps1, Remove-Copy deletes something else than the copy's named files, its mark and its folder: %s" % deletes
        assert 0 < copy.index("if ($OS -eq 'Mac') {") < copy.index("Delete($dir, $true)") < copy.index("if (-not $asked -and -not (Copy-Marked)) { return }"), \
            "upload.ps1, Remove-Copy: a whole folder is deleted outside a Mac's rules"
    # a whole folder with all that is in it goes in two places only: a Mac's copy, and the PowerShell inside a copy
    # (a folder in the copy's own folder; Windows' copy holds none, and the new program ends before that on Windows)
    assert len(re.findall(r"Directory\]::Delete\([^\n]*?, \$true\)", t)) == 2 and "Remove-Item" not in t, "upload.ps1 deletes a whole folder in more places than the two it has"
    again = function_text("Copy-Program")
    assert "[System.IO.Directory]::Delete((Join $dir $top), $true)" in again and \
        (before or 0 < again.index("if ($OS -eq 'Windows') { return }") < again.index("Directory]::Delete(")), "upload.ps1, Copy-Program: a whole folder is deleted by Windows' rules, or outside the copy's folder"

    # the game is looked for inside -Look: Windows' own record, Battle.net's list, the game that runs, the drives
    f = function_text("Folders-FromWindows")
    assert f.split("\n")[1] == "  if ($Look -ne '') { return Lines-Of (Join $Look 'windows.txt') }" and t.count("HKLM:") == f.count("HKLM:") > 0 and t.count("HKCU:") == f.count("HKCU:") > 0, \
        "upload.ps1: Windows' own record of the game is read although -Look names a made-up PC"
    f = function_text("Folders-FromBattleNet")
    assert "    $list = Join $env:ProgramData 'Battle.net\\Agent\\product.db'\n    if ($Look -ne '') { $list = Join $Look 'product.db' }\n" in f and t.count("$env:ProgramData") == 1, \
        "upload.ps1: Battle.net's own list is read although -Look names a made-up PC"
    f = function_text("Folders-FromRunningGame")
    assert t.count("Get-Process") == 1 and 0 < f.index("if ($Look -ne '') {") < f.index("return $lines") < f.index("Get-Process"), \
        "upload.ps1: the game that runs is looked for although -Look names a made-up PC"
    f = function_text("Folders-Usual")
    assert t.count("::GetDrives()") == 1 and 0 < f.index("if ($Look -ne '') {") < f.index("} else {") < f.index("::GetDrives()"), \
        "upload.ps1: this PC's drives are looked at although -Look names a made-up PC"

    # no process is ended but one the program started itself, and none is looked for but the game that runs
    for word in ("Stop-Process", "taskkill", "GetProcessById", "GetProcessesByName", "GetProcesses()", "Get-CimInstance", "Get-WmiObject", "kill -"):
        assert word not in t, "upload.ps1 says %r" % word
    ends = [l.strip() for l in t.split("\n") if ".Kill()" in l]
    assert len(ends) == 2 and all("$run.Kill()" in l for l in ends) and t.count("$run = [System.Diagnostics.Process]::Start($start)") == 2, \
        "upload.ps1 ends a process that it did not start itself:\n%s" % "\n".join(ends)

    # the part that stays is told to end by a signal of Windows with a name, which every program of the same user
    # could give. Its name is made from the notes' place: a test's notes are made-up, so its signal has another
    # name than the one a player's part that stays waits for. (Every version since 1.2.0 names it this way.)
    once("function Watch-Bell {   # Windows: what \"end now\" is said with\n"
         "  return 'Local\\JartinsLevelingGuide-' + (Short-Hash ([System.Text.Encoding]::UTF8.GetBytes($statePath.ToLowerInvariant())))\n}\n",
         "the signal that ends the part that stays is named after the notes' place")
    assert t.count("EventWaitHandle") == 2 and t.count("EventWaitHandle]::OpenExisting((Watch-Bell))") == 1 and \
        t.count("EventWaitHandle($false, [System.Threading.EventResetMode]::ManualReset, (Watch-Bell))") == 1 and t.count("'Local\\") == 1 and "Global\\" not in t, \
        "upload.ps1 gives or waits for a signal of Windows under another name than the one made from the notes' place"
    # and nothing else is shared by a name, or kept by Windows for this user, that a test's run could leave behind
    for word in ("Threading.Mutex", "Semaphore", "NamedPipe", "MemoryMappedFile", "SetEnvironmentVariable", "Set-ItemProperty", "New-ItemProperty", "Remove-ItemProperty",
                 "Register-", "ScheduledTask", "schtasks", "reg add", "reg.exe"):
        assert word not in t, "upload.ps1 says %r" % word

    # the tests: none of this computer's own places is named, and a process is ended by its number alone
    here = os.path.dirname(os.path.abspath(__file__))
    for name in sorted(n for n in os.listdir(here) if n.endswith(".py")):
        text = io.open(os.path.join(here, name), encoding="utf-8").read().replace("\r\n", "\n")
        if name == "uploader_tests.py":
            # (without this function, which has to say the words it looks for, and without the one that gives its
            #  runs made-up folders under two of those names)
            for own in ("check_reach", "check_own_places"):
                a = text.index("\ndef %s(" % own)
                if own == "check_own_places":
                    assert 'e.update(LOCALAPPDATA=p.at("own/Local"), APPDATA=p.at("own/Roaming"))' in text[a:text.index("\ndef ", a + 1)], \
                        "check_own_places does not give its runs made-up folders"
                text = text[:a] + text[text.index("\ndef ", a + 1):]
        allowed = {"start_file_tests.py": {"LOCALAPPDATA": 1}, "real_auto.py": {"expanduser": 1}}.get(name, {})
        for word in ("LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOMEPATH", "HOMEDRIVE", "expanduser", "winreg", "GetFolderPath", "shell:startup", "Start Menu",
                     "/IM", "Stop-Process", "Get-Process", "pkill", "killall"):
            n = (text.replace("LOCALAPPDATA", "") if word == "APPDATA" else text).count(word)
            assert n == allowed.get(word, 0), "tests/%s says %r %d time(s), and %d is what the tests' proof that they reach no real place counts on" % (name, word, n, allowed.get(word, 0))
        for m in re.finditer(r'"(taskkill|kill|tasklist)"([^\n]{0,24})', text):
            want = {"taskkill": ', "/F", "/PID", ', "kill": ', "-9", ', "tasklist": ', "/FI", "PID eq '}[m.group(1)]
            assert m.group(2).startswith(want), "tests/%s: %s is not asked by a process's number: %s" % (name, m.group(1), m.group(0))
        if name == "start_file_tests.py":   # (read only: where Git keeps its own sh on Windows)
            assert '"Git") for v in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA")]' in text, "tests/start_file_tests.py reads %LOCALAPPDATA% for something else than Git's own tools"
        if name in ("real_auto.py", "real_fetch.py"):   # they work in the real user's folder, or fetch a program: never on Windows, and real-auto on GitHub's machines only
            body = text[text.index("\ndef check("):]
            assert body.index('assert os.name != "nt"') < body.index("mkdtemp" if name == "real_fetch.py" else "Real("), "tests/%s does not end at once on Windows" % name
            if name == "real_auto.py":
                assert body.index('if os.environ.get("GITHUB_ACTIONS") != "true":\n        return (') < body.index("Real("), "tests/real_auto.py can run outside GitHub's machines"
    # what runs is looked for in the tests' own folders only
    for bad in ("", "jlg-12345678", os.path.join("relative", "jlg-12345678"), tempfile.gettempdir(), os.path.join(tempfile.gettempdir(), "another", "jlg-12345678"),
                os.path.dirname(os.path.realpath(tempfile.gettempdir())), os.path.join(tempfile.gettempdir(), "jlg-")):
        try:
            harness.own_folder(bad)
        except AssertionError:
            continue
        raise AssertionError("the tests would look for what runs in %r, which is no folder of their own" % bad)
    harness.own_folder(os.path.join(tempfile.gettempdir(), "jlg-abc12345", "w1"))
    harness.own_folder(os.path.join(os.path.realpath(tempfile.gettempdir()), "jlg-listed-123"))


def check_reads():
    """The PowerShell in use reads the script without a complaint (Windows PowerShell knows less than PowerShell 7)."""
    found = ps_command("$t = $null; $e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$t, [ref]$e); "
                       "'errors: ' + @($e).Count; $e | ForEach-Object { [string]$_.Extent.StartLineNumber + ': ' + $_.Message }"
                       % os.path.join(SRC, "upload.ps1").replace("'", "''"))
    assert found.splitlines()[:1] == ["errors: 0"], "%s %s cannot read upload.ps1:\n%s" % (edition() + (found,))


def check_sending(r, rules):
    """By hand: what is sent, in which order, what is remembered, what is never sent twice (tests 1 to 9)."""
    pid, digest, codes, windows = r.pid, r.digest, r.codes, rules == "Windows"
    game = AROUND[rules]
    # the program three folders under the game folder: it looks in every folder above its own
    p = r.pc(rules, tool=game + "/Interface/AddOns/JartinsLevelingGuide-Uploader")
    save, wow = p.game(game, pid, digest, codes), p.at(game)

    def put(digest_, codes_, **kw):
        io.open(save, "w", encoding="utf-8", newline="").write(saved_file(pid, digest_, codes_, **kw))

    def run(*args, **kw):
        code, out, reqs = p.run(*args, **kw)
        check_runs(p.runs, p.top, pid)
        return code, out, reqs

    def sent_digest():
        return p.remembered()["sent." + pid].split()[0]

    # the save before the last one, and an account that has no code: neither is ever sent
    io.open(save + ".bak", "w", encoding="utf-8", newline="").write(saved_file(pid, "bbbbbb", ["JLG1.%s.cccccc.9.BAKBAKBAK" % pid]))
    other = p.game(game, "0f0f0f", None, None, account="OTHERACCT")
    io.open(other, "w", encoding="utf-8", newline="").write(saved_file("0f0f0f", "", None))

    # 1. the first run says what it would send and asks; "no" sends nothing and is not remembered as a yes
    code, out, reqs = run("-Wow", wow, "-Answer", "n")
    assert code == 0 and not reqs and "Nothing was sent" in out and "install " + pid in out, "declined run: %d %s" % (code, out)
    assert "consent" not in p.remembered() and not os.path.exists(p.lnk), "a no was remembered as a yes"

    # 2. "yes": every part goes as one answer, in order, and nothing but the code goes with it
    code, out, reqs = run("-Wow", wow, "-Answer", "yy")
    assert code == 0 and answers(reqs) == codes, "first send: %d, %d requests\n%s" % (code, len(reqs), out)
    for q in reqs:
        check_request(q, p.top)
    r.sent = r.sent or answers(reqs)
    mem = p.remembered()
    assert mem.get("consent") == "1" and mem.get("sent." + pid, "").split()[0] == digest, "state after a send: %s" % mem
    if windows:
        assert mem.get("auto") == "1" and os.path.exists(p.lnk), "automatic sending was accepted but no Startup shortcut was made: %s" % mem
        # the shortcut starts the launcher in this very folder, with -Auto, in a minimised (not a hidden) window
        ask = "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s'); $s.TargetPath + '|' + $s.Arguments + '|' + $s.WindowStyle" % p.lnk.replace("'", "''")
        target, arguments, style = (ps_command(ask).split("|") + ["", "", ""])[:3]
        assert os.path.normcase(target) == os.path.normcase(os.path.join(p.tool, "Windows - Send my data.cmd")) and arguments == "-Auto" and style == "7", \
            "the Startup shortcut is wrong: %r" % ((target, arguments, style),)
    else:   # the one file that starts it at sign-in is made, for this very folder; nothing is started in a test that did not ask for it
        assert mem.get("auto") == "1" and "Automatic sending is on." in out, "automatic sending was accepted and is not on: %s\n%s" % (mem, out)
        check_entry(p, p.tool)
        assert not os.path.exists(p.startup) and not os.path.exists(p.state + ".watch") and not os.path.exists(p.copy), "more was made than the one file"

    # 3. the same data is not sent twice, and nothing is asked again
    code, out, reqs = run("-Wow", wow)
    assert code == 0 and not reqs and "nothing new" in out, "second run: %d %s" % (code, out)

    put("111111", codes[:1], quests=901)
    if windows:
        # 4. started by the Startup shortcut (the .cmd, from its own place under Program Files (x86), with no
        #    game folder given): new data, but the last send was a moment ago, so it waits; and it does not pause
        code, out, reqs = run("-Auto", launcher=True)
        assert code == 0 and not reqs, "automatic run right after a send: %d, %d requests\n%s" % (code, len(reqs), out)
        assert "Press any key" not in out and out.strip() == "", "the automatic run should say nothing and not wait: %r" % out
        mem = p.remembered()
        mem["sent." + pid] = "%s %d" % (digest, int(time.time()) - 21 * 3600)
        io.open(p.state, "w", encoding="ascii", newline="\r\n").write("".join("%s=%s\n" % kv for kv in sorted(mem.items())))
        code, out, reqs = run("-Auto", launcher=True)
    else:   # as the player starts it: the start file, from its own place inside the game folder, with no game folder given
        code, out, reqs = run(launcher=True)
    assert code == 0 and answers(reqs) == codes[:1], "a run from the start file, with new data: %d, %d requests\n%s" % (code, len(reqs), out)
    assert sent_digest() == "111111", "the send was not remembered"

    # 5. a part the form refuses: the run fails, the record is not marked sent, and the next run sends the parts
    #    that are missing and no other
    put("222222", codes, quests=902)
    Form.plan[:] = [200, 500]
    code, out, reqs = run("-Wow", wow)
    assert code == 1 and len(reqs) == 2 and "was not taken" in out, "refused part: %d, %d requests\n%s" % (code, len(reqs), out)
    assert sent_digest() == "111111", "a failed send was remembered as sent"
    code, out, reqs = run("-Wow", wow)
    assert code == 0 and answers(reqs) == codes[1:] and sent_digest() == "222222", "the send after a failure: %d\n%s" % (code, out)

    # 6. a form that sends you elsewhere (to a sign-in page, say) has not taken the code, and is not followed
    put("333333", codes[:1], quests=903)
    Form.plan[:] = [302]
    code, out, reqs = run("-Wow", wow)
    assert code == 1 and len(reqs) == 1 and reqs[0]["method"] == "POST", "redirect: %d, %s\n%s" % (code, [(q["method"], q["path"]) for q in reqs], out)
    assert sent_digest() == "222222", "a redirected send was remembered as sent"

    # 7. a saved file that was cut short, or holds something else under the name: nothing goes
    put("444444", [codes[0][:-40]], quests=904)
    code, out, reqs = run("-Wow", wow)
    assert code == 2 and not reqs and "cut short" in out, "cut code: %d %s" % (code, out)
    io.open(save, "w", encoding="utf-8", newline="").write('\r\nJLGDB = {\r\n["uploadCode"] = {\r\n["codes"] = {\r\n"' + codes[0][:300])
    code, out, reqs = run("-Wow", wow)
    assert code == 2 and not reqs, "file ending inside the code: %d %s" % (code, out)
    put("666666", ["JLG1.abcdef.123456.5.AAAAA"], quests=905)   # another install's code under this one's name
    code, out, reqs = run("-Wow", wow)
    assert code == 2 and not reqs and "another install" in out, "foreign code: %d %s" % (code, out)
    put("", None)                                               # the option is off: no code at all
    code, out, reqs = run("-Wow", wow)
    assert code == 2 and not reqs and "no upload code" in out, "no code: %d %s" % (code, out)

    # 8. switching the automatic sending off takes away what starts it: the shortcut, or the one file on a Mac and on Linux
    made = p.lnk if windows else p.entry
    code, out, reqs = run("-Setup", "-Answer", "n")
    assert code == 0 and not reqs and not os.path.exists(made) and p.remembered().get("auto") == "0", "setup off: %d %s" % (code, out)
    assert windows or not os.path.lexists(p.link), "the link that switched it on is still there"
    code, out, reqs = run("-Setup", "-Answer", "y")
    assert code == 0 and os.path.exists(made) and p.remembered().get("auto") == "1", "setup on: %d %s" % (code, out)

    # 9. a copy with no address set sends nothing and says how to hand the data over by hand
    put("777777", codes[:1])
    code, out, reqs = run("-Wow", wow, address=False)
    assert code == 2 and not reqs and "/jlg export" in out, "no address: %d %s" % (code, out)
    assert not [k for k in p.remembered() if k.startswith("part.")], "parts of a record that is all sent are still kept: %s" % p.remembered()


def check_finding(r):
    """Windows: the game is found wherever it is, automatic sending mends itself, and every run says what it did (tests 10 to 18)."""
    pid, digest, codes, one, pc, ok = r.pid, r.digest, r.codes, r.one, r.pc, r.ok
    odd = "drives/D/My Things/WoW [new] & 'old'/_forever_"   # a place nobody could guess, with letters that trip scripts
    # 10. the program on the desktop, the game on another drive: found by each thing that can name it, one at a time
    p = pc()
    p.game("drives/D/Games/World of Warcraft/_forever_", pid, digest, one)
    out = ok(p, "a usual place on another drive", "-Answer", "yn")
    assert re.search(r"version \d+\.\d+\.\d+$", out.splitlines()[0]), "the first line should name the version: %r" % out.splitlines()[0]
    assert "a usual place" in out and os.path.join("Games", "World of Warcraft", "_forever_") in out, "the window does not say what was found where:\n" + out
    for name, data in (("windows.txt", None), ("running.txt", None), ("product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28%s\x12\x02us\x18\x02 \xff\xfe")):
        p = pc()
        p.game(odd, pid, digest, one)
        root = os.path.dirname(p.at(odd))
        named = os.path.join(p.at(odd), "Wow.exe") if name == "running.txt" else root
        p.write(name, named + "\r\n" if data is None else data % root.replace("\\", "/").encode("ascii"))
        ok(p, "the folder named by " + name, "-Answer", "yn")
        if name == "running.txt":   # a game that runs now will not run at the next sign-in: its folder is remembered
            os.remove(p.at(name))
            p.game(odd, pid, "121212", one)
            ok(p, "the running game's folder at the next run")
    # ... and in the World of Warcraft folder itself, one above the game folder (1.0 needed the game folder)
    p = pc(tool="drives/D/Stuff/World of Warcraft/JartinsLevelingGuide-Uploader")
    p.game("drives/D/Stuff/World of Warcraft/_forever_", pid, digest, one)
    p.game("drives/D/Stuff/World of Warcraft/_retail_", pid, None, None)   # another version of the game, without the guide
    ok(p, "the program one folder above the game folder", "-Answer", "yn")

    # 11. found nowhere: the player is asked, in the real window's way (the launcher, the answers typed)
    p = pc()
    p.game(odd, pid, digest, one)
    key = "Press any key" if p.real_launcher() else ""   # what the .cmd file says at its end
    code, out, reqs = p.run()   # nobody can answer: the input is closed
    assert code == 2 and not reqs and "Nothing was sent" in out and "went wrong" not in out, "no folder and no input: %d %s" % (code, out)
    code, out, reqs = p.run(launcher=True, said="\n")
    assert not reqs and "Could not find the game folder" in out and "Nothing was sent" in out and key in out, "no folder: %s" % out
    assert "FAILED | The game folder was not found." in io.open(p.runs).read(), "the run was not noted: " + io.open(p.runs).read()
    code, out, reqs = p.run(launcher=True, said='Games\n"%s"\ny\nn\n\n' % os.path.dirname(p.at(odd)))
    assert answers(reqs) == one and "not a whole folder name" in out and "Found it" in out and key in out, "typed folder: %d requests\n%s" % (len(reqs), out)
    assert p.remembered().get("folder") == os.path.dirname(p.at(odd)), "the typed folder was not remembered: %s" % p.remembered()
    p.game(odd, pid, "131313", one)
    out = ok(p, "the remembered folder", "-Answer", "n")
    assert "Where is World of Warcraft" not in out, "the folder was asked for again:\n" + out
    for q in reqs + Form.seen:
        everything = q["path"] + q["body"] + "".join(q["headers"].values())
        assert "My+Things" not in everything and "My%20Things" not in everything and "My Things" not in everything, "the folder was sent"
    # whatever is typed inside the game will do, and so will the folder the World of Warcraft folder is in
    for typed in (odd, odd + "/WTF", odd + "/WTF/Account/SECRETACCT/SavedVariables/JartinsLevelingGuide.lua"):
        p = pc()
        p.game(odd, pid, digest, one)
        ok(p, "typed: " + typed, "-Answer", "yn", "-Typed", p.at(typed))
    p = pc()
    p.game("drives/D/x/World of Warcraft/_forever_", pid, digest, one)
    p.write("drives/D/empty/note.txt", "no game here")
    out = ok(p, "typed: first a folder without the game, then the one above it", "-Answer", "yn", "-Typed", p.at("drives/D/empty") + "|" + p.at("drives/D/x"))
    assert "World of Warcraft is not in that folder" in out, out
    # the game is found, the guide has saved nothing there: that is said, with the folder, and another one can be typed
    p = pc()
    p.game("drives/C/Program Files (x86)/World of Warcraft/_forever_", pid, None, None)
    p.game(odd, pid, digest, one)
    out = ok(p, "the guide is in another game folder", "-Answer", "yn", "-Typed", p.at(odd))
    assert "the guide has not saved anything in it" in out and p.at("drives/C/Program Files (x86)/World of Warcraft/_forever_") in out, out

    # 12. an automatic run that finds nothing stays silent, keeps a line about it, and the next run by hand tells it
    p = pc()
    p.remember(auto="1", consent="1")
    code, out, reqs = p.run("-Auto", launcher=True)
    assert code == 2 and not reqs and out.strip() == "", "automatic run without a game: %d %r" % (code, out)
    code, out, reqs = p.run("-Answer", "n")
    assert "last automatic run" in out and "The game folder was not found." in out, "the failure of the automatic run was not told:\n" + out
    p.game("drives/D/Games/World of Warcraft/_forever_", pid, digest, one)
    code, out, reqs = p.run("-Auto", launcher=True)
    assert code == 0 and answers(reqs) == one and out.strip() == "", "automatic run: %d %r" % (code, out)
    for i in range(10):
        code, out, reqs = p.run()
        assert code == 0 and not reqs and "nothing new" in out and "last automatic run" not in out, "a failure long mended was told: " + out
    kept = io.open(p.runs, encoding="utf-8").read()
    assert len(kept.splitlines()) == 10 and "nothing new" in kept, "the list of runs should keep ten lines:\n" + kept
    assert pid not in kept, "the list of runs holds the install id"
    # an automatic run never sends before somebody has said yes: no request, nothing marked as sent, noted as waiting
    p = pc()
    p.game("drives/D/Games/World of Warcraft/_forever_", pid, digest, one)
    code, out, reqs = p.run("-Auto", launcher=True)
    assert code == 0 and not reqs and out.strip() == "", "an automatic run before any yes: %d, %d requests %r" % (code, len(reqs), out)
    assert not [k for k in p.remembered() if k == "consent" or k.startswith(("sent.", "part."))], "an automatic run took a yes for granted: %s" % p.remembered()
    kept = io.open(p.runs, encoding="utf-8").read()
    assert "| by itself | waited | Nobody has said yes" in kept, "the waiting run was not noted: " + kept
    # sends that fail, each in its own way, with the outcome kept
    p.remember(auto="0", consent="1")
    for status, why in ((500, "the form answered 500"), (302, "the form is closed or wants a sign-in")):
        Form.plan[:] = [status]
        code, out, reqs = p.run()
        assert code == 1 and len(reqs) == 1 and why in io.open(p.runs, encoding="utf-8").read().splitlines()[-1], "a send answered %d: %d %s" % (status, code, out)

    # 13. automatic sending is on and its shortcut is gone, or leads to a copy that is (the addon's folder before
    #     2.20.0 held the program, and an update took it away): mended and said. Off stays off.
    p = pc()
    p.game("drives/D/Games/World of Warcraft/_forever_", pid, digest, one)
    p.remember(auto="1", consent="1", **{"sent__" + pid: "%s %d" % (digest, int(time.time()) - 7 * 86400)})
    mine = os.path.join(p.tool, "Windows - Send my data.cmd")
    p.make_shortcut(p.at("drives/D/Games/World of Warcraft/_forever_/Interface/AddOns/JartinsLevelingGuide/Uploader/Send my data.cmd"))
    out = ok(p, "a shortcut that leads nowhere", expect=[])
    assert "led to a folder that is gone. Repaired" in out and os.path.normcase(p.shortcut()) == os.path.normcase(mine), "the shortcut was not mended: %s\n%s" % (p.shortcut(), out)
    assert "Last time data was sent from this PC" in out, out
    out = ok(p, "a shortcut that is right", expect=[])
    assert "Repaired" not in out, "a good shortcut was called broken:\n" + out
    # nothing has run by itself for a week although the shortcut is right: said, with what can hold it back
    seen = {"consent": "1", "auto": "1", "sent__" + pid: "%s 1" % digest}
    p.remember(autoseen=int(time.time()) - 8 * 86400, **seen)
    out = ok(p, "automatic sending idle for a week", expect=[])
    assert "has not run by itself since" in out and "Task Manager" in out and "Unblock" not in out, "an idle automatic sending was not told:\n" + out
    p.run("-Auto", launcher=True)
    out = ok(p, "by hand after an automatic run", expect=[])
    assert "has not run by itself" not in out, out
    os.remove(p.lnk)
    p.write("drives/C/Users/someone/Desktop/JartinsLevelingGuide-Uploader/Windows - Send my data.cmd:Zone.Identifier", "[ZoneTransfer]\r\nZoneId=3\r\n")
    out = ok(p, "a shortcut that is gone", expect=[])
    assert "tick Unblock" in out, "nothing was said about the mark Windows puts on downloaded files:\n" + out
    assert "was gone. Repaired" in out and p.shortcut(), "the missing shortcut was not made again:\n" + out
    second = tool_copy(SRC, p.at("drives/D/Uploader two"))
    out = ok(p, "a shortcut that leads to another copy", expect=[], tool=second)
    assert "another copy" in out and os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(second, "Windows - Send my data.cmd")), out
    p.remember(auto="0", consent="1", **{"sent__" + pid: "%s 1" % digest})
    os.remove(p.lnk)
    ok(p, "automatic sending off", expect=[])
    assert not os.path.exists(p.lnk), "a shortcut was made although automatic sending is off"
    for place in ("drives/D/Games/World of Warcraft/_forever_/Interface/AddOns/JartinsLevelingGuide/Uploader", "temp/Uploader"):
        bad = tool_copy(SRC, p.at(place))   # places that are emptied: no shortcut may lead there
        out = p.run("-Setup", "-Answer", "y", tool=bad)[1]
        assert "stays off" in out and not os.path.exists(p.lnk) and p.remembered().get("auto") != "1", "a shortcut to %s:\n%s" % (place, out)

    # 14. two game folders: both are read and named. A copy of the game folder holds the same install: only its newest
    #     data goes, and not again at the next run
    p = pc()
    p.game("drives/C/World of Warcraft/_forever_", pid, "aaaaaa", codes[1:2], at=1765700000)
    p.game("drives/D/World of Warcraft/_forever_", pid, digest, one, at=1765800000)
    out = ok(p, "a copy of the game folder", "-Answer", "yn")
    assert p.at("drives/C/World of Warcraft/_forever_") in out and p.at("drives/D/World of Warcraft/_forever_") in out, out
    ok(p, "a copy of the game folder, second run", expect=[])
    os.rename(p.at("drives/D"), p.at("unplugged"))   # the drive with the newer one is away once, then back
    ok(p, "the older copy alone", expect=codes[1:2])
    os.rename(p.at("unplugged"), p.at("drives/D"))
    ok(p, "the newer one again: it went before", expect=[])
    p = pc()
    other = "0a0b0c"
    assert other != pid
    theirs = one[0].replace("JLG1." + pid, "JLG1." + other)
    p.game("drives/C/World of Warcraft/_forever_", other, "abcdef", [theirs])
    p.game("drives/D/World of Warcraft/_forever_", pid, digest, one)
    ok(p, "two installs in two game folders", "-Answer", "yn", expect=[theirs] + one)

    # 15. the saved file open in another program: read all the same when that program lets others read, and else said
    p = pc()
    save = p.game("drives/D/World of Warcraft/_forever_", pid, digest, one)
    hold = "$f = New-Object System.IO.FileStream('%s', 'Open', 'ReadWrite', '%s'); 'held'; [Console]::In.ReadLine() | Out-Null; $f.Close()"
    for share, want in (("ReadWrite", 0), ("None", 2)):
        h = subprocess.Popen([powershell(), "-NoProfile", "-Command", hold % (save.replace("'", "''"), share)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env())
        try:
            assert h.stdout.readline().strip() == "held", "the test could not open the saved file"
            code, out, reqs = p.run("-Answer", "yn")
        finally:
            h.communicate("\n", timeout=120)
        assert code == want and answers(reqs) == ([] if want else one), "saved file open elsewhere (%s): %d %s" % (share, code, out)
        os.path.exists(p.state) and os.remove(p.state)
    assert "another program is using it" in out and "no upload code" not in out, "a file that cannot be read was taken for one without a code:\n" + out

    # 16. a second run while the first is still sending sends nothing (the form waits with its answer meanwhile)
    Form.seen[:] = []
    p.remember(auto="0", consent="1")
    Form.hold.clear()
    try:
        a = subprocess.Popen(p.command(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, env=p.env())
        until = time.time() + 110
        while not Form.seen and time.time() < until:
            time.sleep(0.05)
        assert Form.seen, "the first of two runs did not get as far as the form"
        b = subprocess.run(p.command(), capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=p.env())
    finally:
        Form.hold.set()
    out = a.communicate(timeout=300)[0]
    assert a.returncode == 0 and len(Form.seen) == 1 and b.returncode == 2 and "already running" in b.stdout, "two runs at once: %d requests\n%s\n%s" % (len(Form.seen), out, b.stdout)

    # 17. right after sign-in the internet is not there yet: the automatic run waits for it
    late = socket.socket()
    late.bind(("127.0.0.1", 0))   # a port nobody answers on until the server below takes it
    port = late.getsockname()[1]
    p.remember(auto="1", consent="1")
    cmd = p.command("-Auto", "-Wait", "1")
    cmd[cmd.index("-Endpoint") + 1] = "http://127.0.0.1:%d/forms/d/e/TESTFORM/formResponse" % port
    Form.seen[:] = []
    a = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=p.env())
    time.sleep(5)
    late.close()
    server = serve(port)[0]
    try:
        out = a.communicate(timeout=300)[0]
    finally:
        server.shutdown()
        server.server_close()
    assert a.returncode == 0 and answers(Form.seen) == one, "the internet came late: %d, %d requests %s\n%s" % (a.returncode, len(Form.seen), out, io.open(p.runs).read())
    # ... and one that never comes is told by the next run by hand
    p.remember(auto="1", consent="1")
    cmd[cmd.index("-Wait") + 1] = "0"
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL, env=p.env())
    assert done.returncode == 1 and "sent." + pid not in p.remembered(), "no internet: %d, %s" % (done.returncode, p.remembered())
    out = ok(p, "by hand after that")
    assert "last automatic run" in out and "the form could not be reached" in out, out

    # 18. the launcher alone, as when it is started inside the zip; and a PC that lets scripts do next to nothing
    if p.real_launcher():
        os.makedirs(p.at("inside the zip"))
        shutil.copy(mine if os.path.exists(mine) else os.path.join(SRC, "Windows - Send my data.cmd"), p.at("inside the zip"))
        code, out, reqs = p.run(launcher=True, tool=p.at("inside the zip"))
        assert code == 2 and not reqs and "Extract All" in out and "Press any key" in out, "the launcher alone: %d %s" % (code, out)
    held_back(p, "does not let this program work on this PC")


def held_back(p, words):
    """A computer that lets scripts do next to nothing: the program says so and how to hand the data over by hand."""
    where = "-State '%s' -StartupDir '%s'" % (p.state.replace("'", "''"), p.startup.replace("'", "''")) if p.windows else "-System " + p.rules
    out = ps_command("$ExecutionContext.SessionState.LanguageMode = 'ConstrainedLanguage'; & '%s' -Look '%s' %s"
                     % (os.path.join(p.tool, "upload.ps1").replace("'", "''"), p.top.replace("'", "''"), where))
    assert words in out and "Nothing was sent" in out and "/jlg export" in out, "a computer that holds scripts back:\n" + out


def holds(text, word):
    """Is the word in the text? A word that is all digits (a made-up realm's number) counts only where no other digit
    stands directly before or after it: the program's notes hold times in seconds, and for two seconds every 27.8
    hours such a time ends in one of those numbers (1798873918)."""
    if word.isdigit():
        return re.search("(?<![0-9])%s(?![0-9])" % word, text) is not None
    return word in text


def no_secrets(where, text, words=None):
    for w in words or combat_log.SECRET:
        assert not holds(text, w), "%s holds %r" % (where, w)


def check_no_secrets():
    """What no_secrets finds and what it leaves alone: a realm's number wherever it stands for itself, but not the
    same digits inside a longer number, such as a time."""
    for realm in ("73918", "73919"):
        assert realm in combat_log.SECRET, "the tests no longer look for the realm %s" % realm
        for fine in ("autoseen=17988%s\r\nconsent=1\r\n" % realm, "17988" + realm, realm + "00000", "1%s2" % realm):
            no_secrets("a text with a longer number in it", fine)
        for bad in ("Player-%s-0ABCDEF1" % realm, "(%s,1,2)" % realm, realm, realm + " at the start", "at the end " + realm,
                    "a=17988%s b=%s" % (realm, realm)):
            # (asked for the number alone, and then as the checks ask, for every word)
            for words in ((realm,), None):
                try:
                    no_secrets("", bad, words)
                except AssertionError:
                    continue
                raise AssertionError("the tests do not find the realm %s in %r" % (realm, bad))


def check_combat(r, rules):
    """Numbers from the combat log, only with a yes of their own, right to the last figure, without a name (tests 19 to 24)."""
    check_no_secrets()
    reader, pid, digest, one, windows = r.reader, r.pid, r.digest, r.one, rules == "Windows"
    Log, same, totals = combat_log.Log, combat_log.same, combat_log.totals
    game = GAME[rules]

    def pc(consent=True, combat="1", log=None, **state):
        p = r.pc(rules)
        p.game(game, pid, digest, one)
        if consent:   # the quest data went before: whatever is sent now is combat numbers
            p.remember(consent="1", auto="0", **dict({"sent__" + pid: "%s %d" % (digest, time.time() - 86400)}, **({"combat": combat} if combat else {}), **state))
        if log:
            put(p, log)
        return p

    def put(p, log, name="WoWCombatLog-123026_190000.txt", cut=0, more=""):
        text = (log if isinstance(log, str) else log.text()) + more
        data = text.encode("utf-8")
        p.write(game + "/Logs/" + name, data[:len(data) - cut] if cut else data)
        return p.at(game + "/Logs/" + name)

    def run(p, what, *args, code=0, **kw):
        """One run; everything it sent and left behind is looked at for names. Gives the output and the combat records."""
        got, out, reqs = p.run(*args, **kw)
        assert got == code, "%s: ended with %d\n%s\n%s" % (what, got, out, io.open(p.runs).read() if os.path.exists(p.runs) else "")
        sent_ = answers(reqs)
        for q in reqs:
            no_secrets(what + ": a request", q["path"] + "".join("%s: %s" % kv for kv in q["headers"].items()) + urllib.parse.unquote_plus(q["body"]).replace(one[0], ""))
        # (the folder of the made-up computer is the test's own, and may be named in the window)
        no_secrets(what + ": the window", out.replace(p.top, ""), [w for w in combat_log.SECRET if w not in ("name", "WTF")])
        for f in (p.state, p.runs):
            if os.path.exists(f):
                no_secrets(what + ": " + os.path.basename(f), io.open(f, encoding="utf-8").read())
        shown = os.path.join(p.tool, "combat-numbers-last-sent.txt")
        mine = [a for a in sent_ if a.startswith(MARK)]
        if os.path.exists(shown):
            text = io.open(shown, encoding="utf-8").read()
            no_secrets(what + ": the readable file", text)
            for a in mine:
                assert a in text, what + ": the readable file does not hold what was sent"
        else:   # (a record the form refused is not "sent": the run ends with 1 then, and the record waits)
            assert not mine or got != 0, what + ": combat numbers were sent, and no file beside the program shows them"
        assert all(len(a) <= 32000 for a in mine), what + ": a record too long for the form"
        assert [a for a in sent_ if a not in mine] in ([], one), what + ": something else was sent"
        return out, mine

    # 19. a log is there: asked once, apart from the quest data and after it; no is the default and is kept
    log = Log(); log.zone(2970); log.noise(); log.fight(); log.noise(); log.wait(9); log.fight(2)
    p = pc(consent=False, log=log)
    out, sent = run(p, "combat numbers declined", "-Answer", "ynn")
    assert "Numbers from your combat log: damage, hits, misses, by spell and creature. No names." in out and not sent and p.remembered().get("combat") == "0", out
    out, sent = run(p, "declined, second run")
    assert "combat log" not in out and not sent, "asked again after a no:\n" + out
    p = pc(consent=False, log=log)
    out = run(p, "Enter alone", said="y\n\nn\n\n", launcher=True)
    assert not out[1] and p.remembered().get("combat") == "0", "Enter alone was taken for a yes:\n" + out[0]
    p = pc(consent=False, log=log)   # nobody can answer: no yes, and no "no" either
    p.remember(consent="1", auto="0")
    out, sent = run(p, "no input")
    assert not sent and "combat" not in p.remembered(), "a question nobody could answer: %s" % p.remembered()
    p = pc(consent=False, log=log)
    out, sent = run(p, "combat numbers wanted", "-Answer", "yyn")
    fights, self_, days = same(reader, sent, log)
    assert days == {(int(log.day), 2970, "SHAMAN")}, days
    assert fights == [0, 0, 2, 2, 1, 1, 17, 2], "fights: %s" % fights
    assert self_[1] == 300 * self_[0] > 0 and self_[3] == 700 * self_[0] and self_[4:6] == [1500, 34], "one's own numbers: %s" % self_
    # the program's own version goes with the numbers (it says how they were counted), and nothing about the system does
    version = re.search(r"(?m)^\$Version = '(\d+)\.(\d+)\.(\d+)'", io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii").read()).groups()
    assert sent[0].split(".", 4)[4].split("_")[0].split(".")[3] == "".join(version), "the record does not name this version: %s" % sent[0][:60]
    r.combat = r.combat or sent
    assert '"Automatic sending on or off" stops that again.' in out and "-Setup" not in out, "how to change the answer:\n" + out
    # nothing new, so nothing goes; then the log grows and ends in half a line, then in the other half
    out, sent2 = run(p, "nothing new in the log")
    assert not sent2 and "nothing new" in out, out
    more = Log(start=log.t + datetime.timedelta(seconds=30), first=False); more.fight(3)
    tail = more.text()
    half = len('"%s",0xa48,0x80000000,0\r\n' % combat_log.NAMES[combat_log.NAMED])
    put(p, log, more=tail[:-half])
    out, first = run(p, "half a line at the end")
    put(p, log, more=tail)
    out, second = run(p, "the other half")
    assert first and not second and not [k for k in p.remembered() if k.startswith("combat.todo")], "a line alone holds no fight: %s" % second
    more.killed[(3914, 21)] -= 1                     # that last death came with no fight of its own around it
    same(reader, first, more)
    # a blow cut in two is counted once, when it is whole: cut early, in the middle and just before its line's end
    for cut in (150, 20, 1):
        x = Log(); x.zone(2970); x.fight(); x.wait(1)
        x.hit(combat_log.ME, combat_log.WOLF, 777, 8042)
        assert x.text().endswith("\r\n") and len(x.text().encode("utf-8").splitlines()[-1]) > 160
        p = pc(log=None)
        put(p, x, cut=cut)
        a = run(p, "a blow cut in two, %d" % cut)[1]
        put(p, x)
        b = run(p, "and whole, %d" % cut)[1]
        rows = totals(reader, a + b)[0]
        for what, codes_, blows in (("first", a, 0), ("both", a + b, 1)):
            got = [v[:2] + v[11:12] for k, v in totals(reader, codes_)[0].items() if k[0] == "M" and k[2] == 8042]
            assert len(got) == blows, "a blow cut in two (%d), %s: %s" % (cut, what, got)
        for i in (0, 1, 11, 14):
            assert sum(v[i] for k, v in rows.items() if k[0] == "M") == sum(v[i] for k, v in x.rows.items() if k[0] == "M"), "a log read in two goes was not counted once"

    # 20. another log under the same name is a new one, shorter or longer; a copy of a log in a second game folder is not
    p = pc(log=log)
    same(reader, run(p, "the first log")[1], log)
    short = Log(start=log.t + datetime.timedelta(hours=1)); short.zone(0); short.fight()
    put(p, short)
    same(reader, run(p, "a shorter log under the same name")[1], short)
    longer = Log(start=log.t + datetime.timedelta(hours=2)); longer.zone(0); longer.fight(); longer.wait(8); longer.fight(); longer.wait(400); longer.fight()
    put(p, longer)
    fights = same(reader, run(p, "a longer log under the same name")[1], longer)[0]
    assert fights[2] == 3 and fights[5] == 1, "a pause of minutes was taken for a rest: %s" % fights
    p.write(SECOND[rules] + "/WTF/Account/x.txt", "")
    p.write(SECOND[rules] + "/Logs/WoWCombatLog-1.txt", longer.text())
    assert not run(p, "a copy of the log elsewhere")[1], "a copy of a log was counted again"

    # 21. what cannot be used: no log at all (one line says how to get one), a kind of log this program doesn't know,
    #     another version of the game, a log without the player; and one without the "advanced" numbers can be
    p = pc(log=None)
    out, sent = run(p, "no log")
    assert not sent and "/combatlog" in out and "2.27.3" in out and len([l for l in out.splitlines() if "combatlog" in l]) == 1, "no log:\n" + out
    for what, x in (("a newer kind of log", Log(version=23)), ("another version of the game", Log(project=1)), ("no first line", Log(first=False))):
        x.zone(0); x.fight()
        p = pc(log=x)
        out, sent = run(p, what)
        assert not sent and (what != "a newer kind of log" or "newer kind" in out), "%s: %s" % (what, out)
    x = Log(); x.zone(0)
    x.hit(combat_log.MATE, combat_log.BOSS, 100); x.wait(1); x.hit(combat_log.BOSS, combat_log.TANK, 100)
    assert not run(pc(log=x), "nobody is me")[1], "numbers of others were sent although no line says who the player is"
    x = Log(advanced=False); x.zone(0); x.fight()
    out, sent = run(pc(log=x), "a log without the advanced numbers")
    same(reader, sent, x)
    assert "Advanced Combat Logging" in out, out
    # ... and a fight that midnight falls into: nothing of it is lost, and it counts for the day it began on. Midnight
    # comes between its blows and its healing, then between its blows; the next fight belongs to the new day.
    for begun, advanced in ((55, True), (55, False), (58, True), (58, False)):
        what = "a fight over midnight, begun at 23:59:%d" % begun
        x = Log(start=datetime.datetime(2026, 12, 30, 23, 59, begun), advanced=advanced); x.zone(0); x.fight()
        fights, _, days = same(reader, run(pc(log=x), what)[1], x)
        assert {d[0] for d in days} == {20261230} and fights[2] == 1, "%s: %s %s" % (what, days, fights)
        x.wait(9); x.fight(2)
        fights, _, days = same(reader, run(pc(log=x), what + ", and another")[1], x)
        assert {d[0] for d in days} == {20261230, 20261231} and fights[2] == 2, "%s, and another: %s %s" % (what, days, fights)

    # 22. the form refuses: kept, and sent later letter for letter; what the log got meanwhile goes as well, once
    p = pc(log=log)
    Form.plan[:] = [500]
    out, sent = run(p, "refused", code=1)
    waiting = [v for k, v in p.remembered().items() if k.startswith("combat.todo.")]
    assert waiting == sent and "Combat numbers: a part was not taken" in out, "a refused record was not kept: %s" % out
    more = Log(start=log.t + datetime.timedelta(seconds=30), first=False); more.place = "2970"; more.fight(4)
    put(p, log, more=more.text())
    out, both = run(p, "after the refusal")
    assert both[:1] == sent and len(both) == 2, "%d records" % len(both)
    same(reader, both, log, more)
    # a record in the state file that is not made of numbers is thrown away, not sent
    bad = "JLG1.c0bba7.000000.9.P.1.1.120.22_D.20261230.0.SHAMAN_X." + "Some.One"
    p.write(p.notes + "/uploader.txt", io.open(p.state, encoding="utf-8").read().rstrip() + "\r\ncombat.todo.0009=" + bad + "\r\n")
    assert not run(p, "a damaged record in the state file")[1] and bad not in io.open(p.state, encoding="utf-8").read(), "it was kept or sent"

    # 23. automatic runs never ask and never send them without the yes; with it they do; and it can be taken back
    if windows:
        for combat, want in ((None, 0), ("0", 0), ("1", 1)):
            p = pc(combat=combat, log=log)
            out, sent = run(p, "automatic, combat=%s" % combat, "-Auto", launcher=True)
            assert len(sent) == want and out.strip() == "", "automatic run with combat=%s: %d records %r" % (combat, len(sent), out)
    p = pc(log=log)
    p.remember(consent="1", auto="0", combat="1", **{"combat.todo.0001": both[0]})
    out, sent = run(p, "taken back", "-Setup", "-Answer", "nn")
    assert not sent and p.remembered().get("combat") == "0" and "combat.todo.0001" not in p.remembered(), "the yes was not taken back: %s" % p.remembered()
    out, sent = run(p, "given again", "-Setup", "-Answer", "ny")
    assert p.remembered().get("combat") == "1", p.remembered()

    # 24. a long day: several parts, each whole by itself, together what the log says; and a log that grows while it is
    #     read, held open by the program that writes it
    x = Log(); x.zone(2970)
    for i in range(420):
        x.hit(combat_log.ME, combat_log.WOLF, 100000 + i, 100000 + i); x.cast(combat_log.ME, combat_log.WOLF, 100000 + i)
        if i < 3: x.cast(combat_log.ME, combat_log.WOLF, combat_log.SHAMAN)
        x.wait(0.2)
    out, sent = run(pc(log=x), "several parts")
    assert len(sent) >= 2 and "part(s) sent" in out, "%d parts" % len(sent)
    same(reader, sent, x)
    x = Log(); x.zone(2970)
    for i in range(60):
        x.fight(); x.wait(8)
    lines = x.text().encode("utf-8")
    p = pc(log=None)
    path = put(p, "")
    f = open(path, "wb", buffering=0)
    f.write(lines[:len(lines) // 2 + 7])

    def grow():
        at = len(lines) // 2 + 7
        while at < len(lines):
            f.write(lines[at:at + 3001]); at += 3001
            time.sleep(0.004)
    t = threading.Thread(target=grow); t.start()
    all_ = run(p, "a log that grows while it is read")[1]
    t.join()
    all_ += run(p, "the rest of it")[1]
    f.close()
    assert not run(p, "nothing more of it")[1]
    got, want = totals(reader, all_), x.rows
    for i in (0, 1, 4, 11, 14):
        assert sum(v[i] for v in got[0].values()) == sum(v[i] for v in want.values()), "a growing log: field %d" % i


def check_places(r, rules):
    """The places where the player stood when a creature that walks around was in sight: the guide notes them from
    its version 2.28.8 on and keeps them in a field of their own in its saved file ("uploadWalks"). They are sent only
    after a yes that named them, apart from the quest data, and never by the program as it was released before
    (tests 51 to 62).

    Who is asked for the first time gets the one question, whose words name the quest data and the places. Who said
    yes before the places were named is asked about them once: by hand only, and only when there are some. A run by
    itself never asks. "Automatic sending on or off" changes the answer both ways."""
    pid, digest, one = r.pid, r.digest, r.one
    game = GAME[rules]
    spots = made_up_places(pid)                                # two codes: as many as the guide ever makes of them
    more = made_up_places(pid, sizes=(1500,), seed=20270102)   # other places, in one code
    first = "a1b2c3"                                           # the digest the first of them come with
    alone = "New with version 2.28.8 of the guide"             # how the words before the question about the places alone begin
    # what the window says after that question: after a yes, and after a no (nothing after a question nobody answered)
    said_yes, said_no = "Yes: these places are sent too.", 'These places are not sent, and "Send my data" does not ask again.'
    assert not set(spots + more) & set(r.codes), "the made-up places are the made-up quest data"
    # a yes to sending that 1.4.0 or older got, which knew nothing of the places; and the quest data went since
    before = {"consent": "1", "auto": "0", "sent__" + pid: "%s %d" % (digest, time.time() - 86400)}

    def field(digest_=first, codes_=None, **kw):
        return walks_field(pid, digest_, spots if codes_ is None else codes_, **kw)

    def pc(places=True, codes=one, **state):
        """A made-up computer whose saved file has one code of quest data (codes None: no upload code) and the
        places (places None: none). state: what its notes say."""
        p = r.pc(rules)
        save = p.game(game, pid, digest, codes, walks=field() if places is True else places)
        if state:
            p.remember(**state)
        return p, save

    def put(save, digest_=digest, codes_=one, **kw):
        io.open(save, "w", encoding="utf-8", newline="").write(saved_file(pid, digest_, codes_, **kw))

    def run(p, what, *args, code=0, **kw):
        """One run. Gives what the window said, as one line, and the codes the form was sent, in their order."""
        got, out, reqs = p.run(*args, **kw)
        assert got == code, "%s: ended with %d and not with %d\n%s" % (what, got, code, out)
        check_runs(p.runs, p.top, pid)
        for q in reqs:
            check_request(q, p.top)
        return " ".join(out.split()), answers(reqs)

    def placed(p):
        return p.remembered().get("walks.sent." + pid, "").split(" ")[0]

    def runs(p):
        return io.open(p.runs, encoding="utf-8").read() if os.path.exists(p.runs) else ""

    with r.case("tests 51 to 55"):
        # 51. asked for the first time, with quest data and places in the saved file: the one question. What is said
        #     before it names both, and says how the rest is sent without the places. A no sends nothing and keeps nothing.
        p, save = pc()
        out, sent = run(p, "test 51, the one question answered with no", "-Answer", "n")
        for words in ("This sends the data the guide collected", "places too: where you stood when you saw a creature one of your quests wants",
                      "up to 24 spots for each, without the time or the order", "These are places you have been.",
                      "They go to the same form as the quest data, so count them as public.", "A yes below is a yes to them too.",
                      'start "%s", answer n to sending by itself and n to the places, and start "%s" again.' % (STARTS[rules][1], STARTS[rules][0]),
                      "Ready: install %s, places for 3 creature(s), %d characters in 2 part(s)." % (pid, sum(len(c) for c in spots)), "Nothing was sent."):
            assert words in out, "test 51: the window does not say %r:\n%s" % (words, out)
        assert not sent and alone not in out and not [k for k in p.remembered() if k in ("consent", "walks")], "test 51, a no: %d request(s), %s" % (len(sent), p.remembered())

        # 52. a yes: the quest data first, then the places, each code one answer to the form with nothing beside it.
        #     Both answers are kept, and what went of the two is remembered apart.
        out, sent = run(p, "test 52, the one question answered with yes", "-Answer", "yn")
        mem = p.remembered()
        assert sent == one + spots, "test 52: what went, and in which order: %d request(s)\n%s" % (len(sent), out)
        assert mem.get("consent") == "1" and mem.get("walks") == "1" and mem.get("sent." + pid, "").split(" ")[0] == digest and placed(p) == first, "test 52, the notes: %s" % mem
        assert not [k for k in mem if k.startswith(("part.", "walks.part."))] and alone not in out, \
            "test 52: parts are kept of what is all sent, or the places were asked about a second time: %s\n%s" % (mem, out)
        assert "Sent: install %s, places for 3 creature(s), 2 part(s). Thank you!" % pid in out and "| sent | 1 part(s), and places, 2 part(s)." in runs(p), \
            "test 52, what is said: %s\n%s" % (runs(p), out)

        # 53. nothing new: nothing goes, and nothing is asked
        out, sent = run(p, "test 53, nothing new")
        assert not sent and "Install %s: no new places since the last send." % pid in out and "Nothing to do now." in out, "test 53: %d request(s)\n%s" % (len(sent), out)
        assert "| by hand | nothing new | Everything had been sent before." in runs(p), "test 53, the list of runs: %s" % runs(p)

        # 54. only the places are new: they go alone. Places that went before do not go a second time.
        put(save, walks=field("b2c3d4", more, creatures=5))
        out, sent = run(p, "test 54, only the places are new")
        kept = p.remembered().get("walks.sent." + pid, "").split(" ")
        assert sent == more and kept[:1] + kept[2:] == ["b2c3d4", first], "test 54: %d request(s), remembered %s\n%s" % (len(sent), kept, out)
        assert "nothing new since the last send" in out and "places for 5 creature(s), 1 part(s)" in out and "| sent | Places, 1 part(s)." in runs(p), \
            "test 54, what is said: %s\n%s" % (runs(p), out)
        put(save, walks=field())
        out, sent = run(p, "test 54, places that went before")
        assert not sent and placed(p) == "b2c3d4", "test 54: places went a second time: %d request(s)\n%s" % (len(sent), out)

        # 55. the form takes the first part of the places and refuses the second: the run fails, the places do not
        #     count as sent, and the next run sends the part that is missing and no other
        put(save, walks=field("c3d4e5"))
        Form.plan[:] = [200, 500]
        out, sent = run(p, "test 55, a part of the places refused", code=1)
        mem = p.remembered()
        assert sent == spots and "places: part 2 of 2 was not taken" in out and placed(p) == "b2c3d4" and len(mem.get("walks.part." + pid, "").split()) == 1, \
            "test 55, a refused part: %s\n%s" % (mem, out)
        assert "| FAILED | The places were not sent: the form answered 500." in runs(p), "test 55, the list of runs: %s" % runs(p)
        out, sent = run(p, "test 55, the run after a refused part")
        mem = p.remembered()
        assert sent == spots[1:] and placed(p) == "c3d4e5" and not [k for k in mem if k.startswith("walks.part.")], \
            "test 55, the run after a refused part: %d request(s), %s\n%s" % (len(sent), mem, out)

        # (52 once more) the one question with no places in the saved file, an older guide's say: its words name
        # them all the same, so the yes is one to them too, and places of a later day go without a second question
        q, save = pc(places=None)
        out, sent = run(q, "test 52, a first yes without places in the saved file", "-Answer", "yn")
        assert sent == one and "A yes below is a yes to them too." in out and q.remembered().get("walks") == "1", \
            "test 52, a first yes without places in the saved file: %d request(s), %s\n%s" % (len(sent), q.remembered(), out)
        put(save, walks=field())
        out, sent = run(q, "test 52, places of a later day")
        assert sent == spots and alone not in out, "test 52, places of a later day: %d request(s)\n%s" % (len(sent), out)

    with r.case("tests 56 and 57"):
        # 56. a yes that 1.4.0 or older got never named the places. Its player is asked about them once: by hand
        #     only, and only when there are some to send. Enter alone is a no, and a no is not asked about again.
        p, save = pc(places=None, **before)
        out, sent = run(p, "test 56, no places in the saved file")
        assert not sent and alone not in out and "walks" not in p.remembered(), "test 56, no places in the saved file: %s\n%s" % (p.remembered(), out)
        p, save = pc(**before)
        out, sent = run(p, "test 56, a run by itself", "-Auto")
        assert not sent and out == "" and not [k for k in p.remembered() if k.startswith("walks")], "test 56, a run by itself: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        out, sent = run(p, "test 56, by hand, and nobody can answer")
        assert not sent and alone in out and "places for 3 creature(s)" in out and "walks" not in p.remembered(), \
            "test 56, a question nobody could answer: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        assert "| not sent | The places did not get a yes." in runs(p), "test 56, the list of runs: %s" % runs(p)
        out, sent = run(p, "test 56, Enter alone", said="\n\n", launcher=True)
        assert not sent and p.remembered().get("walks") == "0" and 'These places are not sent, and "Send my data" does not ask again.' in out, \
            "test 56: Enter alone was not taken for a no: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        put(save, "111111", one, quests=901, walks=field("d4e5f6", more))
        out, sent = run(p, "test 56, the run after a no")
        assert sent == one and alone not in out and "no new places" not in out and not placed(p), "test 56, after a no: %d request(s)\n%s" % (len(sent), out)
        p, save = pc(**before)
        out, sent = run(p, "test 56, a yes to the places", "-Answer", "y")
        assert sent == spots and alone in out and p.remembered().get("walks") == "1" and placed(p) == first, "test 56, a yes: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        assert 'Yes: these places are sent too. "Automatic sending on or off" stops that again.' in out and "| sent | Places, 2 part(s)." in runs(p), \
            "test 56, what is said after a yes: %s\n%s" % (runs(p), out)
        put(save, walks=field("b2c3d4", more))
        out, sent = run(p, "test 56, the run after a yes")
        assert sent == more and alone not in out, "test 56, after a yes: %d request(s)\n%s" % (len(sent), out)

        # 57. a run by itself: with the yes to the places it sends them without a word, and not again within two
        #     minutes of the last send. After a no it sends none.
        p, save = pc(walks="1", **before)
        out, sent = run(p, "test 57, by itself, with the yes", "-Auto")
        assert sent == spots and out == "" and placed(p) == first and "| by itself | sent | Places, 2 part(s)." in runs(p), \
            "test 57, by itself with the yes: %d request(s), %s\n%s" % (len(sent), runs(p), out)
        put(save, walks=field("b2c3d4", more))
        out, sent = run(p, "test 57, by itself, a moment after a send", "-Auto")
        assert not sent and placed(p) == first, "test 57: places went by themselves a moment after a send: %d request(s)" % len(sent)
        mem = p.remembered()
        mem["walks.sent." + pid] = "%s %d" % (first, int(time.time()) - 600)
        io.open(p.state, "w", encoding="ascii", newline="\r\n").write("".join("%s=%s\n" % kv for kv in sorted(mem.items())))
        out, sent = run(p, "test 57, by itself, ten minutes after a send", "-Auto")
        assert sent == more and placed(p) == "b2c3d4", "test 57, by itself ten minutes after a send: %d request(s), %s" % (len(sent), p.remembered())
        p, save = pc(walks="0", **before)
        out, sent = run(p, "test 57, by itself, after a no", "-Auto")
        assert not sent and out == "" and p.remembered().get("walks") == "0" and not placed(p), "test 57, by itself after a no: %d request(s), %s" % (len(sent), p.remembered())

    with r.case("test 58"):
        # 58. "Automatic sending on or off" asks about the places as its third question, whether or not there are
        #     some to send: a yes, a no (which also forgets parts that still waited), Enter alone, and no answer.
        p, save = pc(**before)
        out, sent = run(p, "test 58, a yes to the third question", "-Setup", "-Answer", "nny")
        assert not sent and alone in out and "They go with the next send." in out and "So far your answer" not in out and p.remembered().get("walks") == "1", \
            "test 58, a yes to the third question: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        out, sent = run(p, "test 58, the send after that yes")
        assert sent == spots and alone not in out, "test 58, the send after a yes to the third question: %d request(s)\n%s" % (len(sent), out)
        put(save, walks=field("c3d4e5"))
        Form.plan[:] = [200, 500]
        run(p, "test 58, a part of the places refused", code=1)
        assert p.remembered().get("walks.part." + pid), "test 58: the part the form took is not kept: %s" % p.remembered()
        out, sent = run(p, "test 58, a no to the third question", "-Setup", "-Answer", "nnn")
        mem = p.remembered()
        assert not sent and "So far your answer is yes." in out and mem.get("walks") == "0" and not [k for k in mem if k.startswith("walks.part.")], \
            "test 58, a no to the third question: %s\n%s" % (mem, out)
        out, sent = run(p, "test 58, the run after that no")
        assert not sent and alone not in out, "test 58, the run after a no to the third question: %d request(s)\n%s" % (len(sent), out)
        out, sent = run(p, "test 58, a yes after a no", "-Setup", "-Answer", "nny")
        assert "So far your answer is no." in out and p.remembered().get("walks") == "1", "test 58, a yes after a no: %s\n%s" % (p.remembered(), out)
        out, sent = run(p, "test 58, nobody answers the third question", "-Setup", "-Answer", "nn")
        assert alone in out and said_yes not in out and said_no not in out and p.remembered().get("walks") == "1", \
            "test 58: a third question nobody answered changed the answer, or was taken for answered: %s\n%s" % (p.remembered(), out)
        out, sent = run(p, "test 58, Enter alone at the third question", "-Setup", said="n\n\n\n")
        assert not sent and p.remembered().get("walks") == "0", "test 58: Enter alone at the third question was not taken for a no: %s\n%s" % (p.remembered(), out)
        # the one question is asked in this very window (nobody has said yes to sending yet): its words name the
        # places, so the third question is left out
        p, save = pc()
        out, sent = run(p, "test 58, the one question in this window, a no", "-Setup", "-Answer", "ynn")
        mem = p.remembered()
        assert not sent and "A yes below is a yes to them too." in out and alone not in out and "consent" not in mem and "walks" not in mem, \
            "test 58, the one question in this window, a no: %s\n%s" % (mem, out)
        out, sent = run(p, "test 58, the one question in this window, a yes", "-Setup", "-Answer", "yy")
        mem = p.remembered()
        assert not sent and alone not in out and mem.get("consent") == "1" and mem.get("walks") == "1", "test 58, the one question in this window, a yes: %s\n%s" % (mem, out)
        run(p, "test 58, switched off again", "-Setup", "-Answer", "n")
        # ... but not after a no to the places: then the words before the one question say that they are not sent
        # and that this program asks again. So it does, in this same window, whatever the one question is answered.
        # The answers, in the order of the questions: sending by itself, the one question, on a Mac after a yes to
        # that one whether to keep a copy of the program in the Library (the made-up Mac's program lies in its
        # Downloads, where a Mac keeps programs that run in the background out; it gets a no, which leaves automatic
        # sending off; Windows and Linux ask nothing there), the combat numbers, the places.
        # The notes alone cannot tell a no to the places from a question nobody answered, since they said no before.
        # So each case also looks at what the window says after that question, and at the answer the combat numbers
        # got: an answer that went to another question than it was meant for does not pass.
        kept_out = "n" if rules == "Mac" else ""
        for what, said, consent, walks in (("a no to the one question", "ynnn", None, "0"), ("a yes to the one question, then a no", "yy" + kept_out + "nn", "1", "0"),
                                           ("a yes to the one question, then a yes", "yy" + kept_out + "ny", "1", "1")):
            p, save = pc(walks="0")
            out, sent = run(p, "test 58, the one question in this window after a no to the places, %s" % what, "-Setup", "-Answer", said)
            mem = p.remembered()
            assert not sent and 'that walks around. "Automatic sending on or off" asks again.' in out and "A yes below is a yes to them too." not in out and \
                alone in out and "So far your answer is no." in out and out.index("Not sent, because you said no to them") < out.index(alone), \
                "test 58, the one question in this window after a no to the places, %s: what is said and asked:\n%s" % (what, out)
            assert ("So automatic sending needs a copy of this program in your Library." in out) == (rules == "Mac" and consent == "1"), \
                "test 58, the one question in this window after a no to the places, %s: the question about a copy is asked where the test does not count on it, or not where it does:\n%s" % (what, out)
            after = out[out.index("So far your answer is no."):]
            assert (said_yes in after) == (walks == "1") and (said_no in after) == (walks == "0") and ("They go with the next send." in after) == (walks == "1"), \
                "test 58, the one question in this window after a no to the places, %s: the places' question did not get the answer the test gave it:\n%s" % (what, out)
            assert mem.get("consent") == consent and mem.get("walks") == walks and mem.get("combat") == "0", \
                "test 58, the one question in this window after a no to the places, %s: the notes say %s\n%s" % (what, mem, out)
            if consent:
                run(p, "test 58, switched off again", "-Setup", "-Answer", "n")
        # the way that the words before the one question name, to send the rest without the places
        p, save = pc()
        out, sent = run(p, "test 58, a no to the places before anything was sent", "-Setup", "-Answer", "nnn")
        mem = p.remembered()
        assert not sent and alone in out and mem.get("walks") == "0" and "consent" not in mem, "test 58, a no to the places before anything was sent: %s\n%s" % (mem, out)
        out, sent = run(p, "test 58, the one question after a no to the places", "-Answer", "yn")
        mem = p.remembered()
        assert sent == one and mem.get("consent") == "1" and mem.get("walks") == "0" and not placed(p), \
            "test 58, the one question after a no to the places: %d request(s), %s\n%s" % (len(sent), mem, out)
        assert "Not sent, because you said no to them: the places where you stood when you saw a creature that walks around." in out and \
            "A yes below is a yes to them too." not in out and "places for 3 creature(s)" not in out and alone not in out, \
            "test 58, what the one question says after a no to the places (and the places are not asked about again):\n" + out

    with r.case("tests 59 to 61"):
        # 59. the places alone in the saved file (the guide had nothing else to send, and left no upload code): with
        #     their yes they go, and the run does not end at "no upload code"
        p, save = pc(codes=None, walks="1", **before)
        out, sent = run(p, "test 59, the places alone")
        assert sent == spots and "No upload code in it." in out and "There is no upload code in the saved file yet" not in out and "| sent | Places, 2 part(s)." in runs(p), \
            "test 59, the places alone: %d request(s), %s\n%s" % (len(sent), runs(p), out)
        p, save = pc(codes=None)   # ... asked for the first time: the one question, and a yes sends them
        out, sent = run(p, "test 59, the places alone and the one question, a no", "-Answer", "n")
        assert not sent and "A yes below is a yes to them too." in out and "places for 3 creature(s)" in out and "consent" not in p.remembered(), \
            "test 59, the places alone and a no: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        out, sent = run(p, "test 59, the places alone and the one question, a yes", "-Answer", "yn")
        assert sent == spots and p.remembered().get("walks") == "1", "test 59, the places alone and a yes: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)
        p, save = pc(codes=None, **before)   # ... a yes that 1.4.0 or older got, and a no to the places: nothing goes, and nothing has failed
        out, sent = run(p, "test 59, the places alone and a no to them", "-Answer", "n")
        assert not sent and p.remembered().get("walks") == "0" and "| not sent | The places did not get a yes." in runs(p), \
            "test 59, the places alone and a no to them: %d request(s), %s, %s\n%s" % (len(sent), p.remembered(), runs(p), out)
        # ... and the runs after that no: nothing is asked and nothing goes. The list of runs does not say of places
        # that may not be sent that everything had been sent before: it has words of its own, which name no data.
        held = "nothing new | Nothing to send but places, and those are not sent without a yes to them."
        out, sent = run(p, "test 59, the places alone, the run after a no to them")
        assert not sent and "Nothing to do now." in out and alone not in out and "| by hand | " + held in runs(p) and "Everything had been sent before." not in runs(p), \
            "test 59, the places alone, the run after a no to them: %d request(s), %s\n%s" % (len(sent), runs(p), out)
        p, save = pc(codes=None, **before)   # ... and by itself without their yes: nothing goes, nothing is kept, nothing has failed
        out, sent = run(p, "test 59, the places alone, by itself, without their yes", "-Auto")
        assert not sent and out == "" and "walks" not in p.remembered() and "FAILED" not in runs(p), \
            "test 59, the places alone, by itself: %d request(s), %s, %s" % (len(sent), p.remembered(), runs(p))
        assert "| by itself | " + held in runs(p) and "Everything had been sent before." not in runs(p), "test 59, the places alone, by itself: the list of runs says %s" % runs(p)
        # ... a no to the places and no yes to sending yet: there is nothing that may go, so nothing is asked, and
        # nothing is kept but what was there
        p, save = pc(codes=None, walks="0")
        out, sent = run(p, "test 59, the places alone, a no to them and no yes to sending yet")
        mem = p.remembered()
        assert not sent and "Nothing to do now." in out and "This sends the data the guide collected" not in out and alone not in out and \
            "places for" not in out and "consent" not in mem and mem.get("walks") == "0" and not [k for k in mem if k.startswith("walks.")], \
            "test 59, the places alone, a no to them and no yes to sending yet: %d request(s), %s\n%s" % (len(sent), mem, out)
        assert "| by hand | " + held in runs(p) and "Everything had been sent before." not in runs(p), \
            "test 59, the places alone, a no to them and no yes to sending yet: the list of runs says %s" % runs(p)
        put(save, "", None)   # neither an upload code nor places: as it always was
        out, sent = run(p, "test 59, neither an upload code nor places", code=2)
        assert not sent and "There is no upload code in the saved file yet" in out, "test 59, neither an upload code nor places:\n" + out

        # 60. places that cannot be trusted: nothing of them goes, nothing is asked, and the quest data goes as
        #     ever. Each with the places after the upload code and before it.
        p, save = pc(walks="1", **before)
        shapes = [("a code that was cut short", field(codes_=[spots[0][:-40]]), "a code in the saved file is cut short"),
                  ("a code of another install", field(codes_=["JLG1.abcdef.123456.5.AAAAA"]), "a code in the saved file names another install"),
                  ("more codes than the guide makes of them", field(codes_=made_up_places(pid, sizes=(500, 500, 500))), "the saved file holds too many codes"),
                  ("a code too long for the form", field(codes_=made_up_places(pid, sizes=(32001,))), "a code in the saved file is too long for the form"),
                  ("no code at all", field(codes_=[]), "the saved file holds no whole code"),
                  ("a kind this program does not know", field(v=2), "they are of a kind this program does not know"),
                  ("another install than the upload code's", walks_field("0f0f0f", first, made_up_places("0f0f0f", sizes=(700,))),
                   "they name another install than the upload code beside them")]
        for i, (what, lines, why) in enumerate(shapes):
            for ahead in (False, True):
                d = "%06x" % (0x600000 + 2 * i + ahead)
                put(save, d, one, quests=950 + i, walks=lines, walks_first=ahead)
                out, sent = run(p, "test 60, %s" % what)
                assert sent == one and "Skipped, the places in it: " + why in out and alone not in out and not placed(p) and \
                    p.remembered().get("sent." + pid, "").split(" ")[0] == d and not [k for k in p.remembered() if k.startswith("walks.part.")], \
                    "test 60, %s (the places %s the upload code): %d request(s), %s\n%s" % (what, "before" if ahead else "after", len(sent), p.remembered(), out)
        # the field is no table (a word stands where it should be): as if it were not there, and nothing is said of it
        put(save, "6f0000", one, quests=989, walks=['["uploadWalks"] = false,'])
        out, sent = run(p, "test 60, the field is no table")
        assert sent == one and "Skipped" not in out and "places for" not in out and alone not in out and not placed(p), \
            "test 60, the field is no table: %d request(s)\n%s" % (len(sent), out)
        # the file ends inside the places (the game is still writing it): they are left alone, the quest data goes
        whole = saved_file(pid, "6f0001", one, quests=990, walks=field())
        io.open(save, "w", encoding="utf-8", newline="").write(whole[:whole.index('["uploadWalks"]') + 200])
        out, sent = run(p, "test 60, a file that ends inside the places")
        assert sent == one and "Skipped, the places in it: the saved file ends in the middle of the code" in out and not placed(p), \
            "test 60, a file that ends inside the places: %d request(s)\n%s" % (len(sent), out)
        # an upload code that cannot be trusted: the places beside it are not looked at either, and nothing goes
        put(save, "6f0002", [one[0][:-40]], walks=field())
        out, sent = run(p, "test 60, an upload code that was cut short, with places beside it", code=2)
        assert not sent and "cut short" in out and not placed(p), "test 60, an upload code that was cut short, with places beside it: %d request(s)\n%s" % (len(sent), out)

        # 61. the same install in two game folders: only its newer places count, as with the quest data
        #     (the second folder is one the checks of each system show to be found: a usual place)
        second = {"Windows": "drives/C/World of Warcraft/_forever_", "Mac": "Users/Shared/World of Warcraft/_forever_",
                  "Linux": "home/Games/world-of-warcraft/drive_c/Program Files (x86)/World of Warcraft/_forever_"}[rules]
        p, save = pc(walks="1", **before)
        p.game(second, pid, digest, one, walks=field("e5f6a7", more, at=1765700000 + 500))
        out, sent = run(p, "test 61, the same install in two game folders")
        assert sent == more and placed(p) == "e5f6a7" and out.count("Saved file of the guide:") == 2, "test 61, two game folders: %d request(s), %s\n%s" % (len(sent), p.remembered(), out)

    with r.case("test 62"):
        # 62. the program as it was released before (1.4.0), which knows nothing of the places: taken from this
        #     repository's own history, and run on saved files of the guide's 2.28.8. It sends the upload code and
        #     nothing of the places, wherever they stand in the file, and ends at "no upload code" when they stand
        #     alone. Lines about the places that a newer version left in the notes are kept by it as they are.
        #     (Where git cannot give that program, this fails and says so: it is never passed by.)
        old = harness.released(*RELEASED_140)
        assert re.search(r"(?m)^\$Version = '1\.4\.0'\r?$", old) and "uploadWalks" not in old, "test 62: what git gave is not version 1.4.0 of the program"
        left = {"walks": "1", "walks__sent__" + pid: "000000 1", "walks__part__" + pid: "abcdef.100"}
        for what, text, want, code in (("the places after the upload code", saved_file(pid, digest, one, walks=field()), one, 0),
                                       ("the places before the upload code", saved_file(pid, digest, one, walks=field(), walks_first=True), one, 0),
                                       ("the places alone", saved_file(pid, digest, None, walks=field()), [], 2)):
            p = r.pc(rules)
            io.open(os.path.join(p.tool, "upload.ps1"), "w", encoding="ascii", newline="").write(old)
            save = p.game(game, pid, digest, one)
            io.open(save, "w", encoding="utf-8", newline="").write(text)
            p.remember(consent="1", auto="0", **left)
            for how, args, wanted in (("by hand", (), want), ("by itself", ("-Auto",), [])):
                got, out, reqs = p.run(*args)
                for q in reqs:
                    check_request(q, p.top)
                assert got == code and answers(reqs) == wanted, "test 62, version 1.4.0, %s, %s: ended with %d, %d request(s)\n%s" % (what, how, got, len(reqs), out)
            mem = p.remembered()
            assert mem.get("walks") == "1" and mem.get("walks.sent." + pid) == "000000 1" and mem.get("walks.part." + pid) == "abcdef.100", \
                "test 62, version 1.4.0, %s: the lines of the notes it does not know were not kept: %s" % (what, mem)
    return "version 1.4.0, as git has it, sends nothing of them"


def check_background(r):
    """Windows: with automatic sending on, one process stays, watches the saved file and sends when the game wrote it
    (tests 25 to 34, and 47 and 48: nothing is sent, and no run is started, before the yes to sending itself; and 50:
    the copy of itself that the program keeps on the PC goes with automatic sending, and nothing else does; and 64 and
    65: the update from version 1.4.1, whose start files had other names).

    The times in here are the program's own, shortened (-Pace): it looks every second, a saved file has to stand still
    for 2 seconds, 6 seconds pass between two sends, and a failed send is tried again after 3. No check rests on this
    computer being quick. Where a check needs something to happen in time (a file written in steps, three saves in a
    row) it measures whether that was so, and tries again when it was not. Where it needs something NOT to happen, it
    waits for the program's own next looks instead of for a number of seconds. Where it waits for a send, the wait is
    long, ends as soon as the send is there, and goes on while the program's own file says that it is sending: the
    part that stays runs at below-normal priority, and so does each send it starts."""
    reader, pid, digest, codes, one = r.reader, r.pid, r.digest, r.codes, r.one
    game, pcs = GAME["Windows"], []

    def pc(pace="1,1,2,6,3", at=None, tool=None, **state):
        p = r.pc("Windows", url=at, **({"tool": tool} if tool else {}))
        plain = p.command
        p.command = lambda *a, **kw: plain(*a, **kw) + ["-Pace", pace, "-Wait", "0"]
        p.save = lambda d, **kw: p.game(game, pid, d, one, **kw)
        if state:
            p.remember(**state)
        pcs.append(p)
        Form.seen[:] = []
        return p

    def watch_text(p):
        try:
            return io.open(p.state + ".watch", encoding="utf-8").read()
        except OSError:
            return ""

    def stays(p):
        """What the one that stays wrote about itself, or None. Of a word that stands in the file twice the first
        counts. A file that is there and says nothing yet is looked at again for a moment: whoever holds it has only
        just begun."""
        for i in range(40):
            if not os.path.exists(p.state + ".watch"):
                return None
            w = {}
            for line in watch_text(p).splitlines():
                k, eq, v = line.partition("=")
                if eq and k not in w:
                    w[k] = v.strip()
            if "pid" in w:
                return w if alive(w["pid"]) else None
            time.sleep(0.15)
        return None

    def sending():
        return "says=sending now" in watch_text(p)

    def until(what, true, seconds=PATIENCE):
        """Waits until it is so, and goes on at once when it is. The wait is long, and it goes on for as long as the
        file of the part that stays says "sending now" (15 minutes at most): then the send has begun. The part that
        stays and the sends it starts run at below-normal priority, so on a computer whose every core is busy a send
        takes as long as the other programs leave it. That is how the program is meant to be, and no fault."""
        began = time.time()
        while True:
            if true():
                return
            waited = time.time() - began
            if waited > seconds and not (sending() and waited < LONGEST):
                break
            time.sleep(0.2)
        raise AssertionError("%s: not within %d s; %s\n%s" % (what, waited, p.remembered(), watch_text(p) or "nothing stays"))

    def looks(n=2):
        """Waits until the one that stays has looked n more times. (It writes the second of each look into its file,
        and not while a send it started is still going.)"""
        seen, began = [(stays(p) or {}).get("looked")], time.time()
        while len(seen) <= n:
            waited = time.time() - began   # (as in "until": a send that has begun is waited for)
            assert waited < PATIENCE or (sending() and waited < LONGEST), "the part that stays did not look %d more times within %d s:\n%s" % (
                n, waited, watch_text(p) or "nothing stays")
            v = (stays(p) or {}).get("looked")
            if v and v != seen[-1]:
                seen.append(v)
            time.sleep(0.1)

    def idle():
        until("it is idle", lambda: "nothing new" in watch_text(p))

    def alive(n):
        out = subprocess.run(["tasklist", "/FI", "PID eq %s" % n, "/NH"], capture_output=True, text=True).stdout.lower()
        return "powershell" in out or "pwsh" in out

    def sent_digest():
        return p.remembered().get("sent." + pid, "").split(" ")[0]

    def numbers():
        return [a for a in answers(Form.seen) if a.startswith(MARK)]

    sends = lambda: len(Form.seen)
    try:
        # 25. switched on: it runs at once, sends at once what the saved file has that was not sent, says so; one line tells how it goes
        p = pc(consent="1")
        p.save(digest)
        code, out, reqs = p.run("-Setup", "-Answer", "yn")
        assert code == 0 and "running now, in the background" in out and stays(p) and p.shortcut(), "switched on: %s" % out
        first = stays(p)["pid"]
        until("what was there when it started", lambda: sends() == 1 and sent_digest() == digest)
        looks(1)
        code, out, reqs = p.run()   # (this empties the form's list)
        assert "Automatic sending is running in the background, since" in out and "It last looked at" in out and not reqs, out
        assert stays(p)["pid"] == first, "a run by hand started another one"
        # its file says who holds it at every moment: read as fast as this computer can, for three of its looks
        reads, stop = [0, 0], threading.Event()

        def read():
            while not stop.is_set():
                text = watch_text(p)
                reads[0] += 1
                reads[1] += ("pid=%s\n" % first) not in text or not text.startswith("version=")   # (read as text: its line ends are "\n" here)
        reader_ = threading.Thread(target=read); reader_.start()
        try:
            looks(3)
        finally:
            stop.set(); reader_.join()
        assert reads[0] > 100 and not reads[1], "the file of the part that stays said nothing, or not who holds it, in %d of %d reads" % (reads[1], reads[0])
        # a second one ends itself, and so does the sign-in's
        done = subprocess.run(p.command("-Watch"), capture_output=True, text=True, timeout=600, env=p.env(), stdin=subprocess.DEVNULL)
        assert done.returncode == 0 and stays(p)["pid"] == first, "a second one: %s" % done.stdout
        code, out, reqs = p.run("-Auto", launcher=True)
        assert code == 0 and out.strip() == "" and stays(p)["pid"] == first, "the sign-in while one runs: %r" % out
        looks(2)
        assert not Form.seen, "nothing changed and something was sent"

        # 26. the saved file changes while it is being written: sent once, whole. No record of names in what it leaves.
        save = p.at(game + "/WTF/Account/SECRETACCT/SavedVariables/JartinsLevelingGuide.lua")
        for n in range(TRIES):
            time.sleep(6)
            Form.seen[:] = []
            d = "aaaa%d1" % n
            whole = saved_file(pid, d, codes, quests=901).encode("utf-8")
            early, gap, last = "", 0.0, time.monotonic()
            with open(save, "wb", buffering=0) as f:
                for i in range(8):
                    f.write(whole[i * len(whole) // 8:(i + 1) * len(whole) // 8]); time.sleep(0.6)
                    gap, last = max(gap, time.monotonic() - last), time.monotonic()
                    if "sending now" in watch_text(p):
                        early = early or "a run was started while the game was still writing"
                if Form.seen:
                    early = early or "sent while the game was still writing"
            if not early:
                break
            # The program reads a file that has stood still for two seconds, by a clock of whole seconds. When this test
            # itself was held up for a second between two of its writes, the program was right to read: the test did
            # not write as the game does, and says nothing about the program.
            assert gap >= 0.95, "%s (this test's longest pause between two writes was %.2f s)" % (early, gap)
            until("what was written too slowly is sent all the same", lambda: sent_digest() == d)
            idle()
        else:
            raise AssertionError("this computer held the test up for a second or more between two writes, %d times over: " % TRIES +
                                 "nothing can be said about a save that is written slowly (last pause %.2f s)" % gap)
        until("a save written slowly", lambda: sent_digest() == d)
        assert answers(Form.seen) == codes, "a save written slowly: %d requests" % sends()

        # 27. three saves within a moment: at most two sends, and the last one is among them
        for n in range(TRIES):
            Form.seen[:] = []
            time.sleep(6)
            began, ds = time.monotonic(), ["aaaa%d%d" % (n, i) for i in (2, 3, 4)]
            for d in ds:
                p.save(d); time.sleep(1)
            took = time.monotonic() - began
            until("the last of three saves", lambda: sent_digest() == ds[-1])
            if sends() <= 2:
                break
            # A send follows a save that stood still, and the next one six seconds later at the earliest. Three saves
            # that took this test longer than that to write are no "three saves within a moment".
            assert took > 4.5, "%d sends for three saves in a row (written within %.1f s)" % (sends(), took)
        else:
            raise AssertionError("this computer took longer than 4.5 s to write three saves, %d times over (last time %.1f s)" % (TRIES, took))
        Form.seen[:] = []
        p.save("aaaaa5")   # and one that falls into the pause after a send: later, not never
        until("a save in the pause after a send", lambda: sent_digest() == "aaaaa5")
        # 28. the form refuses three times, then takes it: tried again by itself, with growing pauses
        time.sleep(6)
        Form.seen[:] = []
        Form.plan[:] = [500, 500, 500]
        p.save("aaaaa6")
        until("a form that refuses", lambda: sends() >= 2)
        p.run()   # (by hand meanwhile: takes the third refusal, unless the part that stays was quicker)
        until("and then takes it", lambda: sent_digest() == "aaaaa6")
        kept = [l for l in io.open(p.runs, encoding="utf-8").read().splitlines() if "| by itself | FAILED" in l]
        assert 1 <= len(kept) <= 2, "the same failure fills the list of runs: %s" % kept
        # 29. the PC sleeps for eight hours, then its clock is put back: it goes on
        for jump, d in (("28800", "aaaaa7"), ("-3600", "aaaaa8")):
            time.sleep(1)
            p.write("clock.txt", jump); p.save(d)
            until("the clock jumps by " + jump, lambda: sent_digest() == d)
        # 30. switched off: it ends at once, and nothing more is sent
        n = stays(p)["pid"]
        code, out, reqs = p.run("-Setup", "-Answer", "nn")
        assert code == 0 and "nothing of it is running" in out and not stays(p) and not p.shortcut(), out
        until("its process", lambda: not alive(n))
        until("everything it started", lambda: not started_here(p.top))
        Form.seen[:] = []
        p.save("aaaaa9"); time.sleep(4)
        assert not Form.seen and not started_here(p.top), "sent although it was switched off"

        # 31. no internet, then internet; a combat log that grows is no reason to send, but goes along with a save;
        #     and without the yes for it nothing of it goes
        late = socket.socket(); late.bind(("127.0.0.1", 0)); port = late.getsockname()[1]
        p = pc(at="http://127.0.0.1:%d/forms/d/e/TESTFORM/formResponse" % port, consent="1", auto="1", combat="1")
        log = combat_log.Log(); log.zone(2970); log.fight()
        logfile = game + "/Logs/WoWCombatLog-123026_190000.txt"
        p.write(logfile, log.text()); p.save("bbbbb1")
        code, out, reqs = p.run("-Auto", launcher=True)   # as at sign-in
        assert code == 0 and stays(p), "sign-in: %d %r" % (code, out)
        until("a try without internet", lambda: "FAILED" in (io.open(p.runs).read() if os.path.exists(p.runs) else ""))
        assert sent_digest() == "", "marked as sent without internet"
        late.close()
        server = serve(port)[0]
        try:
            until("the internet is back", lambda: sent_digest() == "bbbbb1" and "combat.sent" in p.remembered())
            combat_log.same(reader, numbers(), log)
            idle()
            Form.seen[:] = []
            time.sleep(6)
            more = combat_log.Log(start=log.t + datetime.timedelta(seconds=20), first=False); more.fight(2)
            p.write(logfile, log.text() + more.text())
            looks(3)
            assert not Form.seen, "the growing combat log alone set off a send"
            p.save("bbbbb2")
            until("a save, and the log with it", lambda: sent_digest() == "bbbbb2" and sends() >= 2)
            idle()
            got = answers(Form.seen)
            assert got[0] == one[0] and len(got) == 2, "%d answers" % len(got)
            combat_log.same(reader, got[1:], more)
            no_secrets("the state file", io.open(p.state, encoding="utf-8").read())
            # The game goes on writing the log all the while, as it does after a /reload: what is there goes, the rest
            # next time. The log is written, fight after fight and in pieces, until the send has been seen and for two
            # pieces more: however long this computer takes, the log is being written while the program reads it.
            time.sleep(6)
            Form.seen[:] = []
            x = combat_log.Log(start=more.t + datetime.timedelta(minutes=5), first=False)
            seen, stop, after = threading.Event(), threading.Event(), [0]

            def play():
                with open(p.at(logfile), "ab", buffering=0) as f:
                    while not stop.is_set():
                        at = len(x.lines)
                        x.fight(); x.wait(8)
                        data = "".join(x.lines[at:]).encode("utf-8")
                        for i in range(4):
                            f.write(data[i * len(data) // 4:(i + 1) * len(data) // 4])
                            after[0] += seen.is_set()
                            time.sleep(0.1)
            player = threading.Thread(target=play); player.start()
            try:
                time.sleep(3)
                p.save("bbbbb4")
                until("a save while the log is being written", numbers)
                seen.set()
                until("the log goes on after the send", lambda: after[0] >= 2 or not player.is_alive())
                assert player.is_alive() and after[0] >= 2, "the log was not being written any more when the send was seen"
            finally:
                stop.set(); player.join()
            idle()
            time.sleep(6)
            p.save("bbbbb5")
            until("the rest of the log", lambda: sent_digest() == "bbbbb5" and "nothing new" in watch_text(p))
            got = combat_log.totals(reader, numbers())[0]
            for i in (0, 1, 4, 11, 14):
                assert sum(v[i] for v in got.values()) == sum(v[i] for v in x.rows.values()), "a log written all the while: field %d" % i
            # the yes taken back while it runs
            p.run("-Setup", "-Answer", "yn")
            Form.seen[:] = []
            time.sleep(6)
            p.write(logfile, log.text() + more.text() + x.text() + more.text()); p.save("bbbbb3")
            until("a save without the yes for combat numbers", lambda: sent_digest() == "bbbbb3")
            looks(2)   # (the send that took the save is over: the numbers would have gone with it)
            assert answers(Form.seen) == one, "combat numbers were sent without the yes"
        finally:
            server.shutdown(); server.server_close()

        # 32. a new version in its place: it starts that and ends; the program gone: it ends
        p = pc(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
        p.save(digest)
        p.run("-Auto", launcher=True)
        n = stays(p)["pid"]
        ps1 = os.path.join(p.tool, "upload.ps1")
        text = io.open(ps1, encoding="ascii", newline="").read()
        io.open(ps1, "w", encoding="ascii", newline="").write(re.sub(r"(?m)^\$Version = '[\d.]+'", "$Version = '9.9.9'", text))
        until("another version in its place", lambda: (stays(p) or {}).get("version") == "9.9.9")
        until("the old one has ended", lambda: not alive(n))
        assert stays(p)["pid"] != n, "the old one still runs"
        n = stays(p)["pid"]
        os.rename(p.tool, p.tool + " gone")
        until("the program is gone", lambda: not stays(p) and not alive(n))
        assert os.path.exists(p.lnk) is False

        # 33. taken over from 1.1.0: automatic sending on, the shortcut leads to the old copy, nothing runs; the newest save is of today,
        #     the last send of this morning. Then ended by force (as in Task Manager): the next run by hand says so and starts it
        p = pc(consent="1", auto="1", autoseen=int(time.time()) - 13 * 3600, **{"sent__" + pid: "cccccc %d" % (time.time() - 13 * 3600)})
        p.save(digest)
        old = p.at("drives/D/Old/Send my data.cmd"); p.write("drives/D/Old/Send my data.cmd", "@echo off\r\n"); p.make_shortcut(old)
        code, out, reqs = p.run()
        assert code == 0 and answers(reqs) == one and "Repaired" in out and "Before version 1.2.0 it ran only once at each sign-in" in out and "It is running now" in out, out
        assert os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(p.tool, "Windows - Send my data.cmd"))
        n = stays(p)["pid"]
        subprocess.run(["taskkill", "/F", "/PID", n], capture_output=True)
        until("ended by force", lambda: not alive(n))
        code, out, reqs = p.run()
        assert "Automatic sending is on, but was not running. It was ended in Task Manager" in out and stays(p) and stays(p)["pid"] != n, out
        # a run from another copy takes it over (the one that runs is told to end, and is idle when it is told)
        idle()
        second = tool_copy(SRC, p.at("drives/D/Uploader two"))
        code, out, reqs = p.run(tool=second)
        assert "ran from another copy" in out and os.path.normcase(watch_text(p)).find(os.path.normcase(second)) > 0, out

        # 47. "Automatic sending on or off" started before the first "Send my data": nobody has been asked yet whether
        #     this may send at all. So a yes to automatic sending brings that question, with what is sent and where it
        #     goes. A no to it leaves automatic sending off and says why; a yes is kept, and the part that stays sends.
        #     (1.2.1 and 1.4.0 before this mend set it up without that yes: then every look of the part that stays
        #     started a run that ended at once, a new PowerShell each time, and nothing was ever sent or said.)
        p = pc()
        p.save(digest)
        code, out, reqs = p.run("-Setup", "-Answer", "ynn")
        flat = " ".join(out.split())   # (the window's lines break where they like)
        assert code == 0 and "This sends the data the guide collected" in flat and "count the data as public" in flat, "test 47, what is said before the question:\n" + out
        assert "Automatic sending stays off: nothing is sent without your yes to that." in flat, "test 47, a no to sending:\n" + out
        mem = p.remembered()
        assert "consent" not in mem and "auto" not in mem and not os.path.exists(p.lnk) and not stays(p) and not reqs, "test 47, a no to sending: %s\n%s" % (mem, out)
        code, out, reqs = p.run("-Setup", "-Answer", "yyn")
        flat = " ".join(out.split())
        assert code == 0 and "This sends the data the guide collected" in flat and "Automatic sending is on." in flat and "running now, in the background" in flat, \
            "test 47, a yes to sending:\n" + out
        mem = p.remembered()
        assert mem.get("consent") == "1" and mem.get("auto") == "1" and p.shortcut() and stays(p), "test 47, a yes to sending: %s" % mem
        until("test 47: what the saved file has is sent by itself", lambda: sends() == 1 and sent_digest() == digest)
        assert answers(Form.seen) == one, "test 47: something else was sent"
        idle()
        code, out, reqs = p.run("-Setup", "-Answer", "yn")   # who has said that yes is not asked again
        assert "This sends the data" not in out and "running now, in the background" in out, "test 47, asked a second time:\n" + out

        # 48. switched on by 1.2.1 or older before anybody was asked: automatic sending is on in the notes, the yes to
        #     sending is not. The part that stays starts no run at all, and its file says what it waits for. "Send my
        #     data" asks; after the yes the part that stays sends by itself.
        waits = 'it waits for your yes to sending, which "Send my data" asks for when it has something to send'
        p = pc(auto="1")
        p.save(digest)
        p.run("-Auto", launcher=True)   # as at sign-in
        until("test 48: it stays", lambda: stays(p))
        n = stays(p)["pid"]
        seen_at = p.remembered().get("autoseen")   # (every run that is started by itself writes the second it ran in)
        said, looked, began = set(), [], time.time()
        while len(looked) < 5:   # for four more of its looks: what its file says, read as often as this computer can
            assert time.time() - began < PATIENCE, "test 48: the part that stays did not look five times within %d s:\n%s" % (PATIENCE, watch_text(p) or "nothing stays")
            w = stays(p) or {}
            if w.get("says"):
                said.add(w["says"])
            if w.get("looked") and w["looked"] not in looked:
                looked.append(w["looked"])
            time.sleep(0.05)
        assert said <= {"it has just started", waits} and waits in said, "test 48: without the yes to sending the part that stays said: %s" % sorted(said)
        assert p.remembered().get("autoseen") == seen_at, "test 48: a run was started by itself although nobody has said yes to sending"
        assert not [l for l in started_here(p.top, lines=True) if "-Watched" in l], "test 48: a run of the part that stays is going: %s" % started_here(p.top, lines=True)
        assert not Form.seen and stays(p)["pid"] == n, "test 48: something was sent without the yes, or the part that stays is another one"
        code, out, reqs = p.run("-Answer", "n")
        flat = " ".join(out.split())
        assert waits in flat and "This sends the data the guide collected" in flat and "Nothing was sent" in flat and not reqs, "test 48, by hand, a no:\n" + out
        assert "consent" not in p.remembered() and stays(p)["pid"] == n, "test 48, by hand, a no: %s" % p.remembered()
        code, out, reqs = p.run("-Answer", "y")
        assert code == 0 and answers(reqs) == one and p.remembered().get("consent") == "1", "test 48, by hand, a yes: %d\n%s" % (code, out)
        p.save("bbbb48")
        until("test 48: after the yes the part that stays sends by itself", lambda: sent_digest() == "bbbb48")
        assert stays(p)["pid"] == n, "test 48: the part that stays is another one"

        # 50. (1.4.0) The copy of itself that the program keeps on the PC, for a folder on the network, goes with
        #     automatic sending: a no deletes what the program put there and then the folder, and nothing else. Not the
        #     program's notes beside it, not the folder that was unpacked, nothing that lies deeper in it, and nothing
        #     a link leads to. A folder of that name the program did not mark as its own (an older version's copy,
        #     or the player's) goes only after a typed yes to a question of its own. Until 1.2.1 the copy stayed.
        mark = re.search(r"(?m)^\$CopyMark = '([^']+)'", raw("upload.ps1").decode("ascii"))
        assert mark, "test 50: upload.ps1 names no file that it marks its copy with ($CopyMark)"
        mark = mark.group(1)
        whole = sorted(["Windows - Automatic sending on or off.cmd", "LICENSE", "README.txt", "Windows - Send my data.cmd", "upload.ps1", mark])
        made = set()
        start = lambda: dict(consent="1", **{"sent__" + pid: "%s 1" % digest})   # the notes of a PC that sent its saved file before

        def copy_here(p):
            """Automatic sending on this made-up PC is switched on so that it runs from a copy beside the notes. Where
            Windows shows this PC's own disk as a network folder, the program makes the copy itself, asked from there.
            Else the test puts the same files there, with the file the program marks its copy with, and starts the
            program in them. Gives the folder the player unpacked (where the program is started by hand) and the copy."""
            far = "\\\\localhost\\%s$%s" % (p.tool[0], p.tool[2:])
            local = p.at("state/Uploader")
            if os.path.exists(os.path.join(far, "upload.ps1")):
                code, out, reqs = p.run("-Setup", "-Answer", "yyn", tool=far)
                assert code == 0 and "Copied" in out and '"Automatic sending on or off" takes the copy away again.' in out and "It is running now" in out, \
                    "test 50, the program makes its copy: %d\n%s" % (code, out)
                made.add("the program made the copy itself, from a network folder")
            else:
                far = p.tool
                os.makedirs(local)
                for name in whole:
                    if name != mark:
                        shutil.copy(os.path.join(p.tool, name), local)
                io.open(os.path.join(local, mark), "w", encoding="ascii", newline="").write("the test put this here, as the program does\r\n")
                p.make_shortcut(os.path.join(local, "Windows - Send my data.cmd"))
                p.remember(auto="1", **start())
                code, out, reqs = p.run("-Auto", launcher=True, tool=local)
                assert code == 0 and out.strip() == "", "test 50, automatic sending starts from the copy: %d %r" % (code, out)
                made.add("the test made the copy (Windows shows no network folder here)")
            assert sorted(os.listdir(local)) == whole, "test 50: the copy holds %s" % sorted(os.listdir(local))
            assert stays(p) and os.path.normcase("dir=" + local) in os.path.normcase(watch_text(p)), "test 50: the copy is not the one that runs: " + watch_text(p)
            assert os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(local, "Windows - Send my data.cmd")), "test 50: the shortcut leads to %s" % p.shortcut()
            return far, local

        def apart(p):
            """Every file and folder of the made-up PC but its temporary ones, by name."""
            return set(k for k in listing(p.top) if not os.path.normcase(k).startswith(os.path.normcase(p.at("temp"))))

        # a no, in the folder that was unpacked: the copy goes, with what an automatic send wrote into it. All else stays
        p = pc(**start())
        p.save(digest)
        far, local = copy_here(p)
        idle()
        n = stays(p)["pid"]
        io.open(os.path.join(local, "combat-numbers-last-sent.txt"), "w", encoding="ascii").write("as an automatic send writes it\n")
        p.write("state/keep me.txt", "beside the copy\r\n")
        p.write("state/Uploader two/upload.ps1", "another folder\r\n")
        before = apart(p)
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=far)
        flat = " ".join(out.split())
        assert code == 0 and "Automatic sending is off, and nothing of it is running." in flat and "The copy of this program on this PC was deleted too:" in flat \
            and os.path.normcase(local) in os.path.normcase(out), "test 50, a no: %d\n%s" % (code, out)
        assert not os.path.exists(local), "test 50: after a no the copy is still there: %s" % sorted(os.listdir(local))
        until("test 50: its process", lambda: not alive(n))
        gone, new = before - apart(p), apart(p) - before
        ours = set(os.path.join(local, name) for name in whole + ["combat-numbers-last-sent.txt", ""]) | {p.lnk, p.state + ".watch"}
        assert gone == ours and not new - {p.runs}, "test 50: a no took away, or made, more than it may.\nGone that should be there: %s\nStill there: %s\nNew: %s" % (
            sorted(gone - ours), sorted(ours - gone), sorted(new))
        kept = p.remembered()
        assert kept.get("auto") == "0" and kept.get("consent") == "1" and kept.get("sent." + pid, "").startswith(digest), "test 50: the program's notes did not stay: %s" % kept
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=far)   # once more: nothing is there, and nothing is said about a copy
        assert code == 0 and "copy of this program" not in out and apart(p) - {p.runs} == before - ours - {p.runs}, "test 50, a no once more: %d\n%s" % (code, out)

        # the copy is the program that is running, 1: the part that stays. The notes say off and no window is there to
        # take the copy away (as when it was still busy at the no): it does that itself, at its own end
        p = pc(**start())
        p.save(digest)
        far, local = copy_here(p)
        idle()
        n = stays(p)["pid"]
        p.remember(auto="0", **start())
        until("test 50: the part that stays ends when the notes say off", lambda: not stays(p) and not alive(n))
        assert not os.path.exists(local), "test 50: the part that stays ran from the copy, and left it at its own end: %s" % sorted(os.listdir(local))
        assert p.remembered() == dict(p.remembered(), auto="0", consent="1") and os.path.isdir(p.tool), "test 50: the notes after it: %s" % p.remembered()
        # ... but notes that are gone are no "no": it ends, and leaves the copy
        p = pc(**start())
        p.save(digest)
        far, local = copy_here(p)
        idle()
        n = stays(p)["pid"]
        for i in range(100):
            try:
                os.remove(p.state)
                break
            except PermissionError:   # the program is reading it at this moment
                time.sleep(0.05)
        until("test 50: the part that stays ends when the notes are gone", lambda: not stays(p) and not alive(n))
        assert sorted(os.listdir(local)) == whole, "test 50: the notes were gone, which is no \"no\", and the copy was touched: %s" % sorted(os.listdir(local))

        # the copy is the program that is running, 2: the window itself, started in the copy's folder by its start file,
        # as a double-click there does. It cannot delete the folder it runs from, says so, and comes to its end; the
        # part that stays, which ended while that window was open, left the copy too. A no in the unpacked folder takes it
        p = pc(**start())
        p.save(digest)
        far, local = copy_here(p)
        idle()
        n = stays(p)["pid"]
        key = "Press any key" if p.real_launcher() else ""   # what the .cmd file says at its end
        own = subprocess.run(p.command("-Setup", launcher=True, tool=local), capture_output=True, encoding="utf-8", errors="replace", timeout=600,
                             env=p.env(True), input="n\nn\n\n", cwd=local)
        said = (own.stdout or "") + (own.stderr or "")
        flat = " ".join(said.split())
        assert "Automatic sending is off, and nothing of it is running." in flat and key in said and "cannot be found" not in said and \
            "This window was started in the copy of this program on this PC, and a window cannot delete the folder it runs from." in flat, \
            "test 50, a no in a window that was started in the copy: %d\n%s" % (own.returncode, said)
        until("test 50: its process", lambda: not alive(n))
        assert sorted(os.listdir(local)) == whole and not p.shortcut() and p.remembered().get("auto") == "0", \
            "test 50: a window started in the copy: the copy holds %s, the shortcut leads to %s, the notes say %s" % (sorted(os.listdir(local)), p.shortcut(), p.remembered())
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=far)
        assert code == 0 and "The copy of this program on this PC was deleted too:" in out and not os.path.exists(local), "test 50, a no in the unpacked folder afterwards: %d\n%s" % (code, out)

        # a send is still going when the no comes. There is one run at a time: the window says to wait, and changes
        # nothing, the copy least of all. Once the send is done, a no works and takes the copy
        for n_try in range(TRIES):
            p = pc(**start())
            p.save(digest)
            far, local = copy_here(p)
            idle()
            n = stays(p)["pid"]
            Form.seen[:] = []
            Form.hold.clear()   # the form keeps the next request waiting
            try:
                p.save("dddd50")
                until("test 50: a send has begun", lambda: Form.seen)
                began = time.time()
                off = subprocess.run(p.command("-Setup", "-Answer", "nn", tool=far), capture_output=True, encoding="utf-8", errors="replace", timeout=600,
                                     env=p.env(), stdin=subprocess.DEVNULL)
                took = time.time() - began
                there = sorted(os.listdir(local)), p.remembered().get("auto"), (stays(p) or {}).get("pid"), bool(p.shortcut())
            finally:
                Form.hold.set()
            if took < 100:
                break
            # the form holds a send for 120 seconds at most; a switching-off that took this computer nearly as long
            # says nothing about a send that is still going
            until("test 50, played again: the send that was going is finished", lambda: sent_digest() == "dddd50")
        else:
            raise AssertionError("this computer took longer than 100 s for one run that switches automatic sending off, %d times over (last time %d s): nothing can be said about a send that is still going" % (TRIES, took))
        assert off.returncode == 2 and "This program is already running, perhaps sending by itself just now. Wait a minute, then run it again." in off.stdout, \
            "test 50, a no while a send is going (%d s): %d\n%s" % (took, off.returncode, off.stdout)
        assert there == (whole, "1", n, True), "test 50: a run that was told to wait changed something (the copy, automatic sending in the notes, the part that stays, the shortcut): %s" % (there,)
        until("test 50: the send that was going is finished", lambda: sent_digest() == "dddd50")
        idle()
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=far)
        assert code == 0 and "nothing of it is running" in out and "The copy of this program on this PC was deleted too:" in out and not os.path.exists(local), \
            "test 50, a no after the send: %d\n%s" % (code, out)
        until("test 50: its process", lambda: not alive(n))

        # something lies in the copy that the program did not put there: that stays, and the folder with it
        p = pc(**start())
        p.save(digest)
        far, local = copy_here(p)
        idle()
        n = stays(p)["pid"]
        io.open(os.path.join(local, "my own notes.txt"), "w", encoding="ascii").write("the player's\n")
        os.makedirs(os.path.join(local, "deeper"))
        shutil.copy(os.path.join(p.tool, "upload.ps1"), os.path.join(local, "deeper"))   # by its name the program's; where it lies, not
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=far)
        flat = " ".join(out.split())
        assert code == 0 and "The copy of this program on this PC was deleted too. Its folder stays, because something lies in it that this program did not put there:" in flat, \
            "test 50, a no with the player's own files in the copy: %d\n%s" % (code, out)
        assert sorted(os.listdir(local)) == ["deeper", "my own notes.txt"] and os.listdir(os.path.join(local, "deeper")) == ["upload.ps1"], \
            "test 50: with the player's own files in the copy, a no left %s" % sorted(listing(local))
        until("test 50: its process", lambda: not alive(n))

        # a folder of that name which the program did not mark as its copy: version 1.2.1 and older left theirs so, and
        # a player may put one there. This version cannot tell which. So a window asks about it after the no to
        # automatic sending, "Delete it too?", and only a typed yes deletes it. Nothing else ever touches such a
        # folder: not a typed no, not Enter alone, not a window that is closed at the question, not a window that
        # was started in that folder (it does not ask), not the start at sign-in, not the part that stays
        old_copy = sorted(WAS.get(name, name) for name in whole if name != mark)   # what the copy of 1.2.1 held, by the names of then
        asks = ("An older copy of this program lies in", "An older version of this program put it there, or you did: this version cannot tell which.")
        it_stays = "The older copy stays where it is. The next no to automatic sending asks about it again."

        def older(p):
            """A copy beside the notes as version 1.2.1 left it, without the mark, and automatic sending running from it.
            (Started as at sign-in: that start asks nothing and leaves the folder as it is.)"""
            local = p.at("state/Uploader")
            os.makedirs(local)
            for name in old_copy:
                shutil.copy(os.path.join(p.tool, NOW.get(name, name)), os.path.join(local, name))
            p.make_shortcut(os.path.join(local, "Send my data.cmd"))
            p.remember(auto="1", **start())
            code, out, reqs = p.run("-Auto", launcher=True, tool=local)
            assert code == 0 and out.strip() == "" and stays(p) and sorted(os.listdir(local)) == old_copy, \
                "test 50, automatic sending from an older copy: %d %r, the folder holds %s" % (code, out, sorted(os.listdir(local)))
            return local

        def asked(out, local, what):
            flat = " ".join(out.split())
            assert all(a in flat for a in asks) and os.path.normcase(local) in os.path.normcase(out), "test 50, %s: the window did not ask about the older copy, or not where it lies:\n%s" % (what, out)
            return flat

        p = pc(**start())
        p.save(digest)
        local = older(p)
        idle()
        n = stays(p)["pid"]
        code, out, reqs = p.run("-Setup", "-Answer", "nnn")   # a no to automatic sending, and a typed no to the question
        flat = asked(out, local, "a typed no")
        assert code == 0 and "nothing of it is running" in flat and it_stays in flat, "test 50, an older copy and a typed no: %d\n%s" % (code, out)
        until("test 50: its process", lambda: not alive(n))
        assert sorted(os.listdir(local)) == old_copy, "test 50: an older copy was touched after a typed no: %s" % sorted(os.listdir(local))
        code, out, reqs = p.run("-Setup", launcher=True, said="n\n\nn\n\n")   # asked again; Enter alone, in the real window's way
        flat = asked(out, local, "Enter alone")
        assert it_stays in flat and sorted(os.listdir(local)) == old_copy, "test 50, an older copy and Enter alone: the folder holds %s\n%s" % (sorted(os.listdir(local)), out)
        code, out, reqs = p.run("-Setup", launcher=True, said="n\n")   # asked again; the window's input ends at the question, as when it is closed
        flat = asked(out, local, "a window that is closed at the question")
        assert it_stays in flat and sorted(os.listdir(local)) == old_copy, "test 50, an older copy and a window that is closed at the question: the folder holds %s\n%s" % (sorted(os.listdir(local)), out)
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=local)   # a window started in that very folder does not ask
        assert code == 0 and asks[0] not in out and sorted(os.listdir(local)) == old_copy, "test 50, a no in a window started in the older copy: %d\n%s" % (code, out)
        p.remember(auto="1", **start())   # the part that stays, running from it, when the notes say off and no window is there
        p.make_shortcut(os.path.join(local, "Send my data.cmd"))
        code, out, reqs = p.run("-Auto", launcher=True, tool=local)
        assert code == 0 and out.strip() == "" and stays(p), "test 50, automatic sending from the older copy once more: %d %r" % (code, out)
        idle()
        n = stays(p)["pid"]
        p.remember(auto="0", **start())
        until("test 50: the part that stays ends when the notes say off", lambda: not stays(p) and not alive(n))
        assert sorted(os.listdir(local)) == old_copy, "test 50: the part that stays ran from an older copy, and touched it at its end: %s" % sorted(os.listdir(local))
        # ... and a typed yes deletes it: what the program puts into a copy, and the folder. All else stays
        p.write("state/keep me.txt", "beside the copy\r\n")
        before = apart(p)
        code, out, reqs = p.run("-Setup", "-Answer", "nyn")
        flat = asked(out, local, "a typed yes")
        assert code == 0 and "It was deleted." in flat and it_stays not in flat, "test 50, an older copy and a typed yes: %d\n%s" % (code, out)
        gone, new = before - apart(p), apart(p) - before
        ours = set(os.path.join(local, name) for name in old_copy + [""]) | {p.lnk}
        assert gone == ours and not new - {p.runs}, "test 50: a yes to deleting an older copy took away, or made, more than it may.\nGone that should be there: %s\nStill there: %s\nNew: %s" % (
            sorted(gone - ours), sorted(ours - gone), sorted(new))
        assert p.remembered().get("consent") == "1" and p.remembered().get("sent." + pid, "").startswith(digest), "test 50: the program's notes did not stay: %s" % p.remembered()
        code, out, reqs = p.run("-Setup", "-Answer", "nn")
        assert code == 0 and asks[0] not in out, "test 50, a no when the older copy is gone: %d\n%s" % (code, out)

        # a yes, and the folder holds more than the program puts into a copy (a whole unpacked folder, with a folder
        # deeper in it): what the program puts there goes, the rest stays and the folder with it, and the window says so
        p = pc(auto="0", **start())
        p.save(digest)
        local = tool_copy(SRC, p.at("state/Uploader"))
        os.makedirs(os.path.join(local, "deeper"))
        shutil.copy(os.path.join(p.tool, "upload.ps1"), os.path.join(local, "deeper"))
        rest = sorted(set(os.listdir(local)) - set(old_copy) - set(whole))
        assert len(rest) > 1 and mark not in rest, "test 50: the unpacked folder holds nothing but what a copy holds: %s" % rest
        code, out, reqs = p.run("-Setup", "-Answer", "nyn")
        flat = asked(out, local, "a typed yes, with more in the folder")
        assert code == 0 and "It was deleted. Its folder stays, because something lies in it that this program does not put there." in flat, "test 50, a yes with more in the folder: %d\n%s" % (code, out)
        assert sorted(os.listdir(local)) == rest and os.listdir(os.path.join(local, "deeper")) == ["upload.ps1"], "test 50: a yes with more in the folder left %s" % sorted(listing(local))

        # a folder of that name that only leads to another folder (a link), which looks like a copy to the last file,
        # with the mark and without it (and then a typed yes): nothing in the folder it leads to is touched
        linked = "a link in the copy's place was NOT tested (Windows made none here)"
        for held, typed, sentence in ((whole, "nn", "The copy of this program on this PC could not be deleted (it is a link to another folder)."),
                                      (old_copy, "nyn", "It could not be deleted (it is a link to another folder).")):
            p = pc(auto="0", **start())
            p.save(digest)
            link, elsewhere = p.at("state/Uploader"), p.at("drives/D/Elsewhere")
            os.makedirs(elsewhere)
            for name in held:
                shutil.copy(os.path.join(p.tool, NOW.get(name, name) if name != mark else "LICENSE"), os.path.join(elsewhere, name))
            if subprocess.run(["cmd", "/c", "mklink", "/J", link, elsewhere], capture_output=True).returncode != 0 or not os.path.exists(os.path.join(link, "upload.ps1")):
                break
            try:
                code, out, reqs = p.run("-Setup", "-Answer", typed)
                flat = " ".join(out.split())
                assert code == 0 and sentence in flat, "test 50, a no with a link in the copy's place (%s the mark): %d\n%s" % ("with" if mark in held else "without", code, out)
                assert sorted(os.listdir(elsewhere)) == held and os.path.exists(link), "test 50: what a link in the copy's place leads to was touched: %s" % sorted(os.listdir(elsewhere))
            finally:
                os.rmdir(link)   # the link itself; what it leads to stays
        else:
            linked = "a link in the copy's place too"
        copied = "; ".join(sorted(made)) + "; " + linked

        # 63. the places where a creature that walks around was seen (the guide's 2.28.8), with the part that stays.
        #     With the yes to them they go by themselves after a save, after the quest data, and alone when only they
        #     are new. After a no none goes. Without a line about them in the notes (the yes that 1.4.0 or older got)
        #     none goes either, nothing is asked, and no run is started again and again for what may not be sent.
        spots, more = made_up_places(pid), made_up_places(pid, sizes=(1500,), seed=20270102)
        placed = lambda: p.remembered().get("walks.sent." + pid, "").split(" ")[0]
        about = lambda: sorted(k for k in p.remembered() if k.startswith("walks"))

        def off(what):
            n = stays(p)["pid"]
            code, out, reqs = p.run("-Setup", "-Answer", "nn")
            assert code == 0 and "nothing of it is running" in out and not stays(p), "test 63, %s, switched off: %d\n%s" % (what, code, out)
            until("test 63, %s: its process ends" % what, lambda: not alive(n))

        p = pc(consent="1", auto="1", walks="1", **{"sent__" + pid: "%s 1" % digest})
        p.save(digest)
        code, out, reqs = p.run("-Auto", launcher=True)   # as at sign-in
        assert code == 0 and out.strip() == "", "test 63, sign-in: %d %r" % (code, out)
        until("test 63: it stays", lambda: stays(p))
        idle()
        Form.seen[:] = []
        p.save("eeee01", quests=901, walks=walks_field(pid, "f0f0f1", spots))
        until("test 63: the quest data and the places of a save are sent by themselves", lambda: sent_digest() == "eeee01" and placed() == "f0f0f1")
        idle()
        assert answers(Form.seen) == one + spots, "test 63: what went for a save with places, and in which order: %d request(s)" % sends()
        time.sleep(6)
        Form.seen[:] = []
        p.save("eeee01", quests=901, walks=walks_field(pid, "f0f0f2", more))
        until("test 63: places that are new by themselves are sent", lambda: placed() == "f0f0f2")
        idle()
        assert answers(Form.seen) == more and sent_digest() == "eeee01", "test 63: what went when only the places were new: %d request(s)" % sends()
        off("with the yes to the places")

        p = pc(consent="1", auto="1", walks="0", **{"sent__" + pid: "%s 1" % digest})   # after a no to the places
        p.save(digest, walks=walks_field(pid, "f0f0f3", spots))
        p.run("-Auto", launcher=True)
        until("test 63, after a no: it stays", lambda: stays(p))
        idle()
        p.save("eeee02", quests=902, walks=walks_field(pid, "f0f0f4", more))
        until("test 63, after a no: the quest data of a save is sent", lambda: sent_digest() == "eeee02")
        idle()
        looks(2)
        assert answers(Form.seen) == one and about() == ["walks"] and p.remembered().get("walks") == "0", \
            "test 63, after a no to the places: %d request(s), the notes say %s" % (sends(), p.remembered())
        off("after a no to the places")

        p = pc(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})   # the yes that 1.4.0 or older got: no line about the places
        p.save(digest, walks=walks_field(pid, "f0f0f5", spots))
        p.run("-Auto", launcher=True)
        until("test 63, without a line about the places: it stays", lambda: stays(p))
        idle()
        seen_at = p.remembered().get("autoseen")   # (every run that is started by itself writes the second it ran in)
        looks(4)
        assert not Form.seen and not about() and p.remembered().get("autoseen") == seen_at, \
            "test 63, without a line about the places: %d request(s), the notes say %s, and a run by itself was started at %s and at %s" % (
                sends(), p.remembered(), seen_at, p.remembered().get("autoseen"))
        p.save("eeee03", quests=903, walks=walks_field(pid, "f0f0f5", spots))
        until("test 63, without a line about the places: the quest data of a save is sent", lambda: sent_digest() == "eeee03")
        idle()
        looks(2)
        assert answers(Form.seen) == one and not about(), "test 63, without a line about the places: %d request(s), the notes say %s" % (sends(), p.remembered())
        off("without a line about the places")

        # 64. (1.4.2) The six start files have new names. Version 1.4.1 sends by itself from the folder it was unpacked
        #     into, its shortcut leads to "Send my data.cmd" there, and this version is unzipped over that folder: old and
        #     new names lie side by side. The part that stays sees the new program and starts it. The old shortcut still
        #     works, through the old start file. The first run by hand leads the shortcut to the new name and says what
        #     it was. The old files are not touched: whether to delete them is asked only in a window that a new start
        #     file opened (test 67), and the runs by hand here are made without one. The same once more when the player
        #     has deleted the old files before that run: the shortcut leads nowhere then, and is mended in the same way.
        version = re.search(r"(?m)^\$Version = '([\d.]+)'", raw("upload.ps1").decode("ascii")).group(1)
        old_name = "Automatic sending is on, but its Startup shortcut led to the old name of its start file. Repaired: it starts "

        def old_one(new):
            """A made-up PC where version 1.4.1 sends by itself from the folder the player unpacked, started as at
            sign-in. The program of this version lies in another folder (new). Gives the PC and that folder."""
            q = pc(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
            os.makedirs(os.path.dirname(q.at(new)), exist_ok=True)
            os.rename(q.tool, q.at(new))
            put_141(q.tool)
            q.make_shortcut(os.path.join(q.tool, "Send my data.cmd"))
            q.save(digest)
            code, out, reqs = q.run("-Auto", launcher=True)
            assert code == 0 and out.strip() == "" and (stays(q) or {}).get("version") == "1.4.1", "test 64, version 1.4.1 at sign-in: %d %r\n%s" % (code, out, watch_text(q))
            return q, q.at(new)

        for deleted in (False, True):
            what = "test 64, unzipped over version 1.4.1, the old files %s" % ("deleted" if deleted else "still there")
            p, new = old_one("unzipped")
            idle()
            n = stays(p)["pid"]
            unzip_over(p, new)
            before = old_files(p.tool)
            assert sorted(before) == OLD_NAMES and all(os.path.exists(os.path.join(p.tool, x)) for x in PLAYER_FILES), "%s: the folder holds %s" % (what, sorted(os.listdir(p.tool)))
            until(what + ": the part that stays starts the new version", lambda: (stays(p) or {}).get("version") == version)
            until(what + ": the old one has ended", lambda: not alive(n))
            assert os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(p.tool, "Send my data.cmd")), "%s: nobody started it by hand, and the shortcut leads to %s" % (what, p.shortcut())
            p.save("eeee64")
            until(what + ": the new version sends by itself", lambda: sent_digest() == "eeee64")
            idle()
            if deleted:
                for x in before:
                    os.remove(os.path.join(p.tool, x))
                before = {}
            else:   # a sign-in: the old shortcut starts the old file, and that starts the program beside it
                n = stays(p)["pid"]
                end_by_force(n)
                until(what + ": ended, as at the end of a day", lambda: not alive(n))
                code, out, reqs = p.run("-Auto", launcher="old")
                assert code == 0 and out.strip() == "" and (stays(p) or {}).get("version") == version, "%s, a sign-in by the old shortcut: %d %r\n%s" % (what, code, out, watch_text(p))
                idle()
            n = stays(p)["pid"]
            code, out, reqs = p.run()
            assert code == 0 and old_name + "this copy now." in out and "another copy" not in out and "a folder that is gone" not in out and \
                "Automatic sending is running in the background, since" in out, "%s, by hand: %d\n%s" % (what, code, out)
            assert os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(p.tool, "Windows - Send my data.cmd")) and stays(p)["pid"] == n, \
                "%s, by hand: the shortcut leads to %s" % (what, p.shortcut())
            out = p.run()[1]
            assert "Repaired" not in out and "Automatic sending is running" in out, "%s: a good shortcut was called broken:\n%s" % (what, out)
            there = listing(p.tool)
            code, out, reqs = p.run("-Setup", "-Answer", "nn")
            assert code == 0 and "nothing of it is running" in out and not p.shortcut(), "%s, switched off: %d\n%s" % (what, code, out)
            until(what + ": its process", lambda: not alive(n))
            assert listing(p.tool) == there and old_files(p.tool) == before, "%s: switched off, and the unpacked folder holds %s" % (what, sorted(os.listdir(p.tool)))

        # ... and unpacked into a folder of its own, and started there once: it takes over from the older version as
        #     every version does, and the old folder is left as it is
        p, new = old_one("drives/D/Uploader 1.4.2")
        idle()
        n, there = stays(p)["pid"], listing(p.tool)
        code, out, reqs = p.run(tool=new)
        assert code == 0 and "its Startup shortcut led to another copy of this program. Repaired: it starts this copy now." in out and \
            "Until now it ran from another copy, or an older version, of this program." in out and "It is running now" in out, "test 64, a folder of its own: %d\n%s" % (code, out)
        until("test 64, a folder of its own: the old one has ended", lambda: not alive(n))
        w = stays(p) or {}
        assert w.get("version") == version and os.path.normcase(w.get("dir", "")) == os.path.normcase(new) and \
            os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(new, "Windows - Send my data.cmd")), "test 64, a folder of its own: the shortcut leads to %s\n%s" % (p.shortcut(), watch_text(p))
        assert listing(p.tool) == there, "test 64, a folder of its own: the old folder holds %s" % sorted(os.listdir(p.tool))
        code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=new)
        assert code == 0 and "nothing of it is running" in out and not p.shortcut() and listing(p.tool) == there, "test 64, a folder of its own, switched off: %d\n%s" % (code, out)

        # 65. (1.4.2) A copy on the PC that version 1.4.1 made, for a folder on the network, holds the old names. This
        #     version puts its own files beside them (after its question) and leads the shortcut to the new name. A no
        #     deletes what the two versions put there, file by file, and the folder, and nothing else. (As in test 50
        #     the program copies itself where Windows shows this PC's own disk as a network folder; else the test does.)
        then = sorted(WAS.get(name, name) for name in whole)   # what a copy of version 1.4.1 holds

        def copy_141(q, local):
            """A copy as version 1.4.1 makes it, put there by the test, and automatic sending running from it."""
            put_141(local, *[name for name in then if name != mark])
            io.open(os.path.join(local, mark), "w", encoding="ascii", newline="").write("the test put this here, as the program does\r\n")
            q.make_shortcut(os.path.join(local, "Send my data.cmd"))
            q.remember(auto="1", **start())
            code, out, reqs = q.run("-Auto", launcher=True, tool=local)
            assert code == 0 and out.strip() == "", "test 65, version 1.4.1 starts from its copy: %d %r" % (code, out)

        p = pc(**start())
        p.save(digest)
        new, local = p.at("unzipped"), p.at("state/Uploader")
        os.rename(p.tool, new)
        put_141(p.tool)
        far = "\\\\localhost\\%s$%s" % (p.tool[0], p.tool[2:])
        network = os.path.exists(os.path.join(far, "upload.ps1"))
        if network:
            code, out, reqs = p.run("-Setup", "-Answer", "yyn", tool=far)
            assert code == 0 and "Copied" in out and "It is running now" in out, "test 65, version 1.4.1 makes its copy: %d\n%s" % (code, out)
        else:
            far = p.tool
            copy_141(p, local)
        assert sorted(os.listdir(local)) == then and (stays(p) or {}).get("version") == "1.4.1" and \
            os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(local, "Send my data.cmd")), \
            "test 65, the copy of version 1.4.1: it holds %s, the shortcut leads to %s\n%s" % (sorted(os.listdir(local)), p.shortcut(), watch_text(p))
        idle()
        n = stays(p)["pid"]
        unzip_over(p, new)
        if network:
            code, out, reqs = p.run("-Answer", "y", tool=far)
            assert code == 0 and "where version 1.4.1 is now" in out and "Copied." in out and old_name + "the copy on this PC now." in out and "It is running now" in out, \
                "test 65, the copy is made anew: %d\n%s" % (code, out)
        else:
            for name in whole:
                if name != mark:
                    shutil.copy(os.path.join(new, name), local)
            until("test 65: the part that stays starts the new version", lambda: (stays(p) or {}).get("version") == version)
            code, out, reqs = p.run(tool=local)
            assert code == 0 and old_name + "this copy now." in out, "test 65, by hand in the copy: %d\n%s" % (code, out)
        until("test 65: the old one has ended", lambda: not alive(n))
        both = sorted(set(whole) | set(then))
        w = stays(p) or {}
        assert sorted(os.listdir(local)) == both and w.get("version") == version and os.path.normcase(w.get("dir", "")) == os.path.normcase(local) and \
            os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(local, "Windows - Send my data.cmd")), \
            "test 65, the new copy: it holds %s, the shortcut leads to %s\n%s" % (sorted(os.listdir(local)), p.shortcut(), watch_text(p))

        def taken(what, names, tool):
            """A no to automatic sending, and what it took away: these files of the copy, its folder, the shortcut and
            the file of the part that stays; nothing else, and nothing new but the list of runs."""
            n = stays(p)["pid"]
            p.write("state/keep me.txt", "beside the copy\r\n")
            before = apart(p)
            code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=tool)
            assert code == 0 and "nothing of it is running" in out and "The copy of this program on this PC was deleted too:" in out and not os.path.exists(local), \
                "test 65, %s, a no: %d\n%s" % (what, code, out)
            until("test 65, %s: its process" % what, lambda: not alive(n))
            gone, more = before - apart(p), apart(p) - before
            ours = set(os.path.join(local, name) for name in names + [""]) | {p.lnk, p.state + ".watch"}
            assert gone == ours and not more - {p.runs}, "test 65, %s: a no took away, or made, more than it may.\nGone that should be there: %s\nStill there: %s\nNew: %s" % (
                what, sorted(gone - ours), sorted(ours - gone), sorted(more))

        idle()
        taken("old and new names in the copy", both, far)
        # ... and a copy that is still version 1.4.1's own when this version switches automatic sending off
        p = pc(**start())
        p.save(digest)
        local = p.at("state/Uploader")
        copy_141(p, local)
        idle()
        assert sorted(os.listdir(local)) == then and stays(p)["version"] == "1.4.1", "test 65, the copy of version 1.4.1 alone: it holds %s\n%s" % (sorted(os.listdir(local)), watch_text(p))
        taken("the old names alone in the copy", then, p.tool)

        # 34. the program on a network folder (this PC's own, by its network name, where Windows allows that)
        p = pc(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
        p.save(digest)
        far = "\\\\localhost\\%s$%s" % (p.tool[0], p.tool[2:])
        if not os.path.exists(os.path.join(far, "upload.ps1")):
            return copied + "; automatic sending from a network folder was NOT tested (Windows shows none here)"
        p.make_shortcut(os.path.join(far, "Windows - Send my data.cmd"))
        code, out, reqs = p.run("-Auto", launcher=True, tool=far)   # at sign-in, never asked anything: it works from there as before
        assert code == 0 and out.strip() == "" and stays(p), "automatic from a network folder: %d %r" % (code, out)
        idle()
        p.run("-Setup", "-Answer", "nn")
        assert not stays(p)
        p.remember(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
        p.make_shortcut(os.path.join(far, "Windows - Send my data.cmd"))
        code, out, reqs = p.run("-Answer", "n", tool=far)
        assert code == 0 and "lies on a network folder" in out and "better copy the folder onto this PC" in out and not os.path.exists(p.at("state/Uploader")), out
        code, out, reqs = p.run(tool=far)
        assert "Keep a copy" not in out and "only while the network folder" in out, "asked again after a no:\n" + out
        idle()
        code, out, reqs = p.run("-Setup", "-Answer", "yyn", tool=far)
        local = p.at("state/Uploader")
        assert "Copied" in out and os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(local, "Windows - Send my data.cmd")), "%s\n%s" % (p.shortcut(), out)
        w = watch_text(p)
        assert os.path.normcase("dir=" + local) in os.path.normcase(w), "the copy is not the one that runs: " + w
        assert p.remembered().get("consent") == "1", "the yes was lost"
        n = stays(p)["pid"]
        out = p.run(tool=far)[1]
        assert "Automatic sending is running" in out and stays(p)["pid"] == n and "network" not in out, out
        # the current folder is somewhere else, the program's files are found by its own path (and not by the current one)
        here = subprocess.run(p.command(launcher=True, tool=far), capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL,
                              env=p.env(True), cwd=os.environ["SystemRoot"])
        assert here.returncode == 0 and "Automatic sending is running" in here.stdout, here.stdout
        return copied + "; automatic sending from a network folder too"
    finally:
        for p in pcs:   # nothing that a test started stays
            end_all(p.top)


def entry_words(p):
    """What the one file tells the system to run, read as the system reads it."""
    if p.rules == "Mac":
        with open(p.entry, "rb") as f:
            agent = plistlib.load(f)
        assert sorted(agent) == ["Label", "ProcessType", "ProgramArguments", "RunAtLoad"], "the launch agent says more than it has to: %s" % sorted(agent)
        assert agent["Label"] == stand_ins.LABEL and agent["RunAtLoad"] is True and agent["ProcessType"] == "Background", "the launch agent: %s" % agent
        return agent["ProgramArguments"]
    text = io.open(p.entry, encoding="utf-8", newline="").read()
    lines = [l for l in text.split("\n") if l and not l.startswith("#")]
    assert "\r" not in text and lines[0] == "[Unit]" and lines[1].startswith("Description=") and lines[2] == "[Service]" and \
        lines[3].startswith("ExecStart=/bin/sh -c '") and lines[4:] == ["[Install]", "WantedBy=default.target"], "the user service:\n" + text
    # (systemd.unit: the description is a short title, which systemd puts into "Started ...": no sentence, no full stop)
    assert len(lines[1]) <= len("Description=") + 60 and not lines[1].endswith(".") and ": " not in lines[1], "the user service's description is no title: " + lines[1]
    return stand_ins.unit_words(text)


def same_file(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def check_entry(p, folder, pace=None):
    """A Mac and Linux: the one file that starts automatic sending at sign-in. It lies in the player's own folder, it
    starts the program in this folder with the PowerShell that set it up, it tells the part that stays where the
    notes are, and it names nothing of an administrator's."""
    assert os.path.isfile(p.entry), "%s: the file that starts automatic sending is not there: %s" % (p.rules, p.entry)
    text = io.open(p.entry, encoding="utf-8", newline="").read()
    words = entry_words(p)
    assert words[:4] == ["/bin/sh", "-c", stand_ins.LINE, "sh"] and len(words) >= 10, "%s: what the file tells the system to run: %s" % (p.rules, words[:4])
    script, shell, first, second = words[4:8]
    assert same_file(script, os.path.join(folder, "upload.ps1")), "%s: the file leads to %s, not to the program in %s" % (p.rules, script, folder)
    assert same_file(shell, powershell()), "%s: the file names the PowerShell %s, and this run was made with %s" % (p.rules, shell, powershell())
    assert same_file(first, p.entry) and same_file(second, p.entry if p.rules == "Mac" else p.link), "%s: what the line takes away when the program is gone: %s, %s" % (p.rules, first, second)
    rest = words[8:]
    assert rest[0] == "-State" and same_file(rest[1], p.state), "%s: the part that stays is not told where the notes are: %s" % (p.rules, rest[:2])
    assert "-Watch" not in rest and "-Auto" not in rest and same_file(rest[rest.index("-Look") + 1], p.top), "%s: what the part that stays is told: %s" % (p.rules, rest)
    assert (rest[rest.index("-Pace") + 1] if "-Pace" in rest else None) == pace, "%s: the times of the test did not go along: %s" % (p.rules, rest)
    for word in ("sudo", "KeepAlive", "Restart=", "User=", "/etc/", "LaunchDaemons"):
        assert word not in text.replace(p.top, ""), "%s: the file says %r:\n%s" % (p.rules, word, text)
    if p.rules == "Linux":   # switched on by the link systemctl makes beside it
        assert os.path.lexists(p.link), "the user service is not switched on: no link in default.target.wants"
    if not WINDOWS:
        mode = os.stat(p.entry).st_mode & 0o777
        assert mode == 0o600 and os.stat(p.entry).st_uid == os.getuid(), "the file's mode is %o, not 600 (Apple's guide to launch agents: the player's own, mode 600 or 400)" % mode


def allowed_calls(p):
    """Everything that was asked of the system's tools: this user's own launch agent or user service, and nothing else."""
    label, unit, domain = stand_ins.LABEL, stand_ins.UNIT, "gui/" + stand_ins.UID
    for c in p.calls():
        if p.rules == "Mac":
            good = c in (["id", "-u"], ["launchctl", "bootout", domain + "/" + label], ["launchctl", "kickstart", "-k", domain + "/" + label]) or \
                (c[:3] == ["launchctl", "bootstrap", domain] and len(c) == 4 and same_file(c[3], p.entry))
        else:
            good = c[:2] == ["systemctl", "--user"] and c[2:] in (["show-environment"], ["daemon-reload"], ["enable", unit], ["disable", unit],
                                                                   ["restart", unit], ["restart", "--no-block", unit])
        assert good, "%s: the system was asked for something this program has no business with: %s" % (p.rules, " ".join(c))
    return len(p.calls())


def end_by_force(n):
    subprocess.run(["taskkill", "/F", "/PID", str(n)] if WINDOWS else ["kill", "-9", str(n)], capture_output=True)


class Staying:
    """What the checks of automatic sending on a Mac and on Linux ask about the part that stays on one made-up
    computer, and what they say when something is not as it should be: which system, which step, and everything the
    program and the system's stand-ins wrote."""
    def __init__(self, p):
        self.p = p

    def text(self):
        try:
            return io.open(self.p.state + ".watch", encoding="utf-8").read()
        except OSError:
            return ""

    def now(self):
        """What the one that stays wrote about itself, or None. Of a word that stands in the file twice the first
        counts. A file that is there and says nothing yet is looked at again for a moment."""
        for i in range(40):
            if not os.path.exists(self.p.state + ".watch"):
                return None
            w = {}
            for line in self.text().splitlines():
                k, eq, v = line.partition("=")
                if eq and k not in w:
                    w[k] = v.strip()
            if "pid" in w:
                return w if stand_ins.alive(w["pid"]) else None
            time.sleep(0.15)
        return None

    def pid(self):
        return (self.now() or {}).get("pid")

    def sending(self):
        return "says=sending now" in self.text()

    def told(self, what):
        """One text for a failure: the system, the step, and what there is to read."""
        p = self.p

        def read(path):
            try:
                return io.open(path, encoding="utf-8", errors="replace").read().strip()
            except OSError:
                return ""
        try:
            running = p.system("state")
        except Exception as e:
            running = "not told (%s)" % e
        return "\n".join([
            "%s's rules, on %s with %s %s: %s" % ((p.rules, REAL) + edition() + (what,)),
            "  the program's notes: %s" % p.remembered(),
            "  the file of the part that stays: %s" % (self.text().strip().replace("\r\n", " | ").replace("\n", " | ") or "there is none"),
            "  what the system's stand-in has running: %s" % running,
            "  the file that starts it: %s" % ("there" if os.path.exists(p.entry) else "not there"),
            "  the last things asked of the system's tools: %s" % ([" ".join(c) for c in p.calls()[-10:]] or "nothing"),
            "  what the part that stays wrote when the system started it: %s" % (read(p.at("started.txt")) or "nothing"),
            "  the list of runs: %s" % (read(p.runs).replace("\n", " || ") or "empty")])

    def until(self, what, true, seconds=PATIENCE):
        """Waits until it is so, and goes on at once when it is: as in the checks of Windows' part that stays, the
        wait is long, and goes on while the file of the part that stays says that it is sending."""
        began = time.time()
        while True:
            if true():
                return
            waited = time.time() - began
            if waited > seconds and not (self.sending() and waited < LONGEST):
                break
            time.sleep(0.2)
        raise AssertionError(self.told("%s: not within %d s" % (what, waited)))

    def looks(self, n=2):
        """Waits until the one that stays has looked n more times."""
        seen, began = [(self.now() or {}).get("looked")], time.time()
        while len(seen) <= n:
            waited = time.time() - began
            assert waited < PATIENCE or (self.sending() and waited < LONGEST), self.told("the part that stays did not look %d more times within %d s" % (n, waited))
            v = (self.now() or {}).get("looked")
            if v and v != seen[-1]:
                seen.append(v)
            time.sleep(0.1)

    def idle(self):
        self.until("it is idle", lambda: "nothing new" in self.text())

    def gone(self, n, what):
        """The part that stays has ended, whatever it started has ended, and the system has nothing of it running."""
        self.until(what + ": its process ends", lambda: not stand_ins.alive(n))
        self.until(what + ": everything it started ends", lambda: not started_here(self.p.top))
        self.until(what + ": the system has nothing of it running", lambda: self.p.system("state") == {})


def check_auto(r, rules):
    """A Mac's and Linux' rules: automatic sending (tests 35 to 46, and 66: the update from version 1.4.1, whose start
    files had other names).

    What is the program's own here: everything upload.ps1 does. It writes the file that starts it at sign-in, asks
    the system to start it, stays, watches, sends, ends, and takes away what it set up.
    What is a stand-in: the system. "launchctl" and "id" (a Mac) and "systemctl" (Linux) are tests/stand_ins.py,
    which does what the real ones do as far as the program relies on it, and a sign-in is the stand-in's too. So this
    shows that the program asks the right things in the right order and copes with the answers, not that a real
    launchd or systemd takes its file: that is tests/real_auto.py, on GitHub's machines.
    On a Mac and on Linux the stand-in runs the file's line with the real /bin/sh, and a file held for one program
    alone is the real thing there (an agreement between programs). On Windows the line is played in Python, and a held
    file is Windows' own kind of hold.

    The times are the program's own, shortened (-Pace), as in the checks of Windows' part that stays."""
    pid, digest, codes, one, mac = r.pid, r.digest, r.codes, r.one, rules == "Mac"
    version = re.search(r"(?m)^\$Version = '([\d.]+)'", io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii").read()).group(1)
    # the program in a folder with everything in its name that trips a careless file: the file has to name it
    odd = "home/Games/My Things/WoW [new] & 'old'; (x) \u00dcb/JartinsLevelingGuide-Uploader"
    # Linux: the game where only the window's own setting (WINEPREFIX) leads to; the system starts things without it
    game = GAME["Mac"] if mac else "home/somewhere else/my prefix/drive_c/Program Files/World of Warcraft/_forever_"
    name = stand_ins.LABEL if mac else stand_ins.UNIT
    theirs = "home/Library/Preferences/somebody.plist" if mac else "home/.config/somebody/keep.txt"
    pcs = []

    def pc(tool=odd, pace="1,1,2,6,3", **state):
        p = r.pc(rules, tool=tool)
        if pace:
            plain = p.command
            p.command = lambda *a, **kw: plain(*a, **kw) + ["-Pace", pace, "-Wait", "0"]
        if not mac:
            p.more["WINEPREFIX"] = p.at("home/somewhere else/my prefix")
        p.save = lambda d, **kw: p.game(game, pid, d, one, **kw)
        p.write(theirs, "somebody else's")
        if state:
            p.remember(**state)
        pcs.append(p)
        Form.seen[:] = []
        return p, Staying(p)

    def sent_digest():
        return p.remembered().get("sent." + pid, "").split(" ")[0]

    def set_up(p):
        """What is there for automatic sending, beyond the program's notes."""
        return sorted(f for f in (p.entry, p.link, p.copy, os.path.dirname(p.entry), p.at("home/.config/systemd")) if os.path.lexists(f))

    def nothing_left(p, before, what):
        """Everything that was set up is gone: the player's own folder holds what it held before, and the notes."""
        left = sorted(f[len(p.top) + 1:] for f in set(listing(p.at("home"))) - before)
        notes = [os.path.join(*p.notes.split("/"), n) for n in ("uploader-runs.txt", "uploader.txt", "")]
        assert [f for f in left if f not in notes] == [], Staying(p).told("%s: this is left in the player's own folder: %s" % (what, [f for f in left if f not in notes]))
        assert os.path.isfile(p.at(theirs)), what + ": somebody else's file was taken away"

    sends = lambda: len(Form.seen)
    try:
        with r.case("tests 35 to 41"):
            # 35. switched on: the file is made, the system is asked to start it, it runs, and it sends what was there
            p, s = pc(consent="1")
            save = p.save(digest)
            before = set(listing(p.at("home")))
            code, out, reqs = p.run("-Setup", "-Answer", "yn")
            assert code == 0 and "Automatic sending is on." in out and "It is running now, in the background." in out and s.now(), s.told("test 35, switched on: %d\n%s" % (code, out))
            flat = " ".join(out.split())   # (the window's lines break where they like)
            assert ("Library/LaunchAgents" in flat and "Activity Monitor" in flat) if mac else ("systemd user service" in flat and ".config/systemd/user" in flat), \
                "test 35: the window does not say what is set up where:\n" + out
            check_entry(p, p.tool, "1,1,2,6,3")
            first = s.pid()
            assert p.system("state") == {name: int(first)}, s.told("test 35: what the system started is not what stays")
            assert same_file(s.now()["dir"], p.tool) and s.now()["version"] == version, s.told("test 35: which program stays")
            s.until("test 35, what was there when it started is sent", lambda: sends() == 1 and sent_digest() == digest)
            assert answers(Form.seen) == one, "test 35: something else was sent"
            check_request(Form.seen[0], p.top)
            s.looks(1)
            code, out, reqs = p.run()   # (this empties the form's list)
            assert "Automatic sending is running in the background, since" in out and "It last looked at" in out and not reqs and "Repaired" not in out, s.told("test 35, by hand while it runs:\n" + out)
            assert s.pid() == first, s.told("test 35: a run by hand started another one")
            if not mac:   # the game's folder is in the notes: the system's own start does not know the window's settings
                assert same_file(p.remembered().get("folder", ""), p.at(game)), "test 35: the game's folder was not kept: %s" % p.remembered()
            # a second one ends itself
            done = subprocess.run(p.command("-Watch"), capture_output=True, encoding="utf-8", errors="replace", timeout=600, env=p.env(), stdin=subprocess.DEVNULL)
            assert done.returncode == 0 and done.stdout.strip() == "" and s.pid() == first, s.told("test 35, a second one: %d %r" % (done.returncode, done.stdout))
            if not WINDOWS:
                private_folder(os.path.dirname(p.state))
            allowed_calls(p)

            # 36. the game saves: sent once, whole; and nothing more while nothing changes
            Form.seen[:] = []
            io.open(save, "w", encoding="utf-8", newline="").write(saved_file(pid, "cccc01", codes, quests=901))
            s.until("test 36, a save is sent", lambda: sent_digest() == "cccc01")
            s.idle()
            s.looks(2)
            assert answers(Form.seen) == codes, s.told("test 36: %d requests for one save" % sends())

            # 37. a sign-in: the system starts it, by the file alone and without anything of a window's
            p.system("login")
            s.until("test 37, the one from before the sign-in is gone", lambda: not stand_ins.alive(first))
            s.until("test 37, the system started it at sign-in", lambda: (s.now() or {}).get("looked") and s.pid() != first)
            second = s.pid()
            assert p.system("state") == {name: int(second)}, s.told("test 37: what the system started is not what stays")
            Form.seen[:] = []
            p.save("cccc02")
            s.until("test 37, a save after the sign-in is sent", lambda: sent_digest() == "cccc02")

            # 38. ended by force: the next run by hand says so, and has the system start it again
            end_by_force(second)
            s.until("test 38, ended by force", lambda: not stand_ins.alive(second))
            code, out, reqs = p.run()
            why = "It was ended in Activity Monitor, or did not start at the last sign-in to this Mac." if mac else "It was ended, or did not start at the last sign-in."
            assert "Automatic sending is on, but was not running. " + why in out and "It is running now, in the background" in out, s.told("test 38, by hand after it was ended:\n" + out)
            assert s.pid() not in (None, second) and p.system("state") == {name: int(s.pid())}, s.told("test 38: it was not started again")

            # 39. the file is gone, or (Linux) switched off, while automatic sending is on: made again, and said
            third = s.pid()
            s.idle()
            os.remove(p.entry)
            code, out, reqs = p.run()
            what = "its file in Library/LaunchAgents" if mac else "its systemd user service"
            assert "Automatic sending is on, but %s was gone. Repaired: it starts this copy now." % what in out, s.told("test 39, the file gone:\n" + out)
            check_entry(p, p.tool, "1,1,2,6,3")
            assert s.pid() == third, s.told("test 39: mending the file ended the part that stays")
            if not mac:
                os.remove(p.link)
                code, out, reqs = p.run()
                assert "Automatic sending is on, but its systemd user service was switched off. Repaired" in out, s.told("test 39, the link gone:\n" + out)
                check_entry(p, p.tool, "1,1,2,6,3")
            code, out, reqs = p.run()
            assert "Repaired" not in out and "Automatic sending is running" in out, s.told("test 39: a good file was called broken:\n" + out)

            # 40. another version in its place: the part that stays asks the system to start it anew, and ends
            ps1 = os.path.join(p.tool, "upload.ps1")
            text = io.open(ps1, encoding="ascii", newline="").read()
            io.open(ps1, "w", encoding="ascii", newline="").write(re.sub(r"(?m)^\$Version = '[\d.]+'", "$Version = '9.9.9'", text))
            s.until("test 40, another version in its place", lambda: (s.now() or {}).get("version") == "9.9.9")
            s.until("test 40, the old one has ended", lambda: not stand_ins.alive(third))
            again = ["launchctl", "kickstart", "-k", "gui/%s/%s" % (stand_ins.UID, name)] if mac else ["systemctl", "--user", "restart", "--no-block", name]
            assert again in p.calls() and p.system("state") == {name: int(s.pid())}, s.told("test 40: the system was not asked to start it anew")
            code, out, reqs = p.run()
            assert "Automatic sending is running" in out and "Repaired" not in out and "another copy" not in out, s.told("test 40, by hand afterwards:\n" + out)

            # 41. switched off: it ends at once, and everything that was set up is gone. Nothing more is sent.
            s.idle()
            n = s.pid()
            made = set_up(p)
            assert made and p.entry in made, "test 41: nothing was set up?"
            code, out, reqs = p.run("-Setup", "-Answer", "nn")
            assert code == 0 and "Automatic sending is off, and nothing of it is running." in out and not s.now(), s.told("test 41, switched off: %d\n%s" % (code, out))
            s.gone(n, "test 41, switched off")
            assert set_up(p) == [] and p.remembered().get("auto") == "0", s.told("test 41: still there after it was switched off: %s" % set_up(p))
            nothing_left(p, before, "test 41, switched off")
            allowed_calls(p)
            Form.seen[:] = []
            p.save("cccc03"); time.sleep(4)
            assert not Form.seen and not started_here(p.top), s.told("test 41: sent although it was switched off")
            p.system("login")   # ... and a sign-in starts nothing
            time.sleep(2)
            assert p.system("state") == {} and not started_here(p.top) and not Form.seen, s.told("test 41: a sign-in started something after it was switched off")
            # switched on and off again without its ever running (as the other checks do, which give no times): the same
            q, _ = pc(pace=None, consent="1")
            before_q = set(listing(q.at("home")))
            assert q.run("-Setup", "-Answer", "yn")[0] == 0 and set_up(q), "test 41: not switched on"
            assert q.run("-Setup", "-Answer", "nn")[0] == 0 and set_up(q) == [], "test 41: still there after it was switched off: %s" % set_up(q)
            nothing_left(q, before_q, "test 41, on and off without running")

        with r.case("test 42"):
            # 42. switched off while a send is going. There is one run at a time, so the window says to wait, and nothing is
            #     changed; once the send is done, switching off works and leaves nothing.
            for n_try in range(TRIES):
                p, s = pc(consent="1")
                p.save(digest)
                before = set(listing(p.at("home")))
                Form.hold.clear()
                try:
                    on = subprocess.run(p.command("-Setup", "-Answer", "yn"), capture_output=True, encoding="utf-8", errors="replace", timeout=600, env=p.env(), stdin=subprocess.DEVNULL)
                    assert on.returncode == 0 and "It is running now" in on.stdout, s.told("test 42, switched on: %d\n%s" % (on.returncode, on.stdout))
                    n = s.pid()
                    s.until("test 42, a send has begun", lambda: Form.seen)
                    began = time.time()
                    off = subprocess.run(p.command("-Setup", "-Answer", "nn"), capture_output=True, encoding="utf-8", errors="replace", timeout=600, env=p.env(), stdin=subprocess.DEVNULL)
                    took = time.time() - began
                    there = os.path.exists(p.entry), p.remembered().get("auto"), s.pid()
                finally:
                    Form.hold.set()
                if took < 100:
                    break
                # the form holds a send for 120 seconds at most; a switching-off that took this computer nearly as long
                # says nothing about a send that is still going
                s.gone(n, "test 42, played again")
            else:
                raise AssertionError("this computer took longer than 100 s for one run that switches automatic sending off, %d times over (last time %d s): nothing can be said about a send that is still going" % (TRIES, took))
            assert off.returncode == 2 and "This program is already running, perhaps sending by itself just now. Wait a minute, then run it again." in off.stdout, \
                s.told("test 42, switched off while a send is going (%d s): %d\n%s" % (took, off.returncode, off.stdout))
            assert there == (True, "1", n), s.told("test 42: a run that was told to wait changed something: %s" % (there,))
            s.until("test 42, the send that was going is finished", lambda: sent_digest() == digest)
            assert answers(Form.seen) == one, s.told("test 42: the send that was going was not finished whole")
            s.idle()
            code, out, reqs = p.run("-Setup", "-Answer", "nn")
            assert code == 0 and "Automatic sending is off, and nothing of it is running." in out, s.told("test 42, switched off after the send: %d\n%s" % (code, out))
            s.gone(n, "test 42, switched off after the send")
            nothing_left(p, before, "test 42, switched off after the send")
            allowed_calls(p)

        with r.case("test 42, off in the notes, and the notes deleted"):
            # ... the notes say "off", or are gone, and nobody told the part that stays to end (so it is when a run by hand
            #     switched it off and the part that stays did not end in time, and when the notes were deleted): it ends by
            #     itself and takes away what was set up. Without the notes it cannot know which folders were made for its
            #     file: those stay, empty.
            for how in ("off in the notes", "the notes deleted"):
                p, s = pc(consent="1", **{"sent__" + pid: "%s 1" % digest})
                p.save(digest)
                before = set(listing(p.at("home")))
                assert "It is running now" in p.run("-Setup", "-Answer", "yn")[1], s.told("test 42, %s: not switched on" % how)
                n = s.pid()
                s.idle()
                if how == "the notes deleted":
                    os.remove(p.state)
                else:
                    text = io.open(p.state, encoding="utf-8", newline="").read()
                    assert text.count("auto=1") == 1, "test 42: the notes do not say that automatic sending is on: " + text
                    io.open(p.state, "w", encoding="utf-8", newline="").write(text.replace("auto=1", "auto=0"))
                s.gone(n, "test 42, " + how)
                s.until("test 42, %s: the file that starts it is taken away" % how, lambda: not os.path.exists(p.entry) and not os.path.lexists(p.link))
                for f in (".watch", ".watch.one", ".watch.end"):
                    assert not os.path.exists(p.state + f), s.told("test 42, %s: uploader.txt%s is left" % (how, f))
                if how == "the notes deleted":
                    left = [f.rstrip(os.sep) for f in set(listing(p.at("home"))) - before if not f[len(p.top) + 1:].startswith(os.path.join(*p.notes.split("/")))]
                    chain = [os.path.dirname(p.entry)]
                    while os.path.dirname(chain[-1]).startswith(p.at("home") + os.sep):
                        chain.append(os.path.dirname(chain[-1]))
                    assert all(f in chain and os.path.isdir(f) for f in left), s.told("test 42, the notes deleted: more is left than the folders made for the file: %s" % sorted(left))
                else:
                    nothing_left(p, before, "test 42, off in the notes")
                allowed_calls(p)

        with r.case("test 42, a part that stays and does not end"):
            # ... and a part that stays and does not end when it is told to (a stand-in here: a PowerShell that holds the two
            #     files of one and does nothing): the window says so, and the file that starts it is gone at once all the same
            p, s = pc(pace=None, consent="1")
            assert p.run("-Setup", "-Answer", "yn")[0] == 0 and os.path.isfile(p.entry), "test 42: not switched on"
            p.write("holder.ps1", "param([string]$State)\r\n"
                    "$one = New-Object System.IO.FileStream(($State + '.watch.one'), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)\r\n"
                    "$f = New-Object System.IO.FileStream(($State + '.watch'), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::Read)\r\n"
                    "$b = [System.Text.Encoding]::UTF8.GetBytes(\"version=0.0.0`r`ndir=nowhere`r`npid=$PID`r`nlooked=1`r`nsays=sending now`r`nsince=1`r`n\")\r\n"
                    "$f.Write($b, 0, $b.Length); $f.Flush()\r\nStart-Sleep -Seconds 900\r\n")
            holder = subprocess.Popen(harness.ps_file(p.at("holder.ps1"), "-State", p.state), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=p.env())
            try:
                s.until("test 42, the stand-in holds the files of a part that stays", lambda: "pid=" in s.text())
                code, out, reqs = p.run("-Setup", "-Answer", "nn")
                assert code == 0 and "Automatic sending is off. The part in the background is still busy and ends as soon as it is done." in out, \
                    s.told("test 42, one that does not end: %d\n%s" % (code, out))
                assert not os.path.exists(p.entry) and not os.path.lexists(p.link) and p.remembered().get("auto") == "0", s.told("test 42: the file that starts it was left with one that does not end")
                assert holder.poll() is None and os.path.exists(p.state + ".watch.end"), s.told("test 42: the one that does not end was not told to end, or was ended by force")
            finally:
                holder.kill()
                holder.wait()
            # the next time it is switched off, nothing of it runs any more, and the rest goes
            code, out, reqs = p.run("-Setup", "-Answer", "nn")
            assert code == 0 and "nothing of it is running" in out, s.told("test 42, switched off once more: %d\n%s" % (code, out))
            for f in (".watch", ".watch.one", ".watch.end"):
                assert not os.path.exists(p.state + f), s.told("test 42, switched off once more: uploader.txt%s is left" % f)

        with r.case("test 43"):
            # 43. the program's folder is gone and nobody switched automatic sending off: the part that stays ends and
            #     takes its file away. And when none was running: at the next sign-in the file takes itself away.
            p, s = pc(consent="1", **{"sent__" + pid: "%s 1" % digest})
            p.save(digest)
            assert "It is running now" in p.run("-Setup", "-Answer", "yn")[1], s.told("test 43: not switched on")
            n = s.pid()
            s.idle()
            os.rename(p.tool, p.tool + " gone")
            s.until("test 43, the program is gone", lambda: not s.now() and not os.path.exists(p.entry))
            s.gone(n, "test 43, the program is gone")
            assert not os.path.lexists(p.link) and not os.path.exists(p.state + ".watch.end"), s.told("test 43: something of it is left")
            p, s = pc(consent="1", **{"sent__" + pid: "%s 1" % digest})
            p.save(digest)
            assert "It is running now" in p.run("-Setup", "-Answer", "yn")[1], s.told("test 43: not switched on")
            n = s.pid()
            s.idle()
            end_by_force(n)
            s.until("test 43, ended by force", lambda: not stand_ins.alive(n))
            os.rename(p.tool, p.tool + " gone")
            p.system("login")
            s.until("test 43, a sign-in with the program gone: the file takes itself away", lambda: not os.path.exists(p.entry) and not os.path.lexists(p.link))
            time.sleep(2)
            assert p.system("state") == {} and not started_here(p.top), s.told("test 43: something was started although the program is gone")
            # ... but when only PowerShell is gone, nothing is started and the file stays: the next run by hand sets it right
            p, s = pc(pace=None, consent="1")
            assert p.run("-Setup", "-Answer", "yn")[0] == 0 and os.path.isfile(p.entry), "test 43: not switched on"
            text = io.open(p.entry, encoding="utf-8", newline="").read()
            shell = entry_words(p)[5]
            assert text.count(shell) == 1, "test 43: the test cannot put another PowerShell into the file"
            io.open(p.entry, "w", encoding="utf-8", newline="").write(text.replace(shell, shell + "-that-is-gone"))
            p.system("login")
            time.sleep(2)
            assert os.path.isfile(p.entry) and p.system("state") == {} and not started_here(p.top), s.told("test 43: PowerShell gone")
            code, out, reqs = p.run()
            assert "led to another copy of this program, or to another PowerShell. Repaired" in out, s.told("test 43, by hand after PowerShell was gone:\n" + out)
            check_entry(p, p.tool)

        with r.case("test 44" if mac else "test 45"):
            if mac:
                # 44. a Mac: the program in Downloads, where the Mac keeps programs in the background out. Asked; a no sets
                #     up nothing and says why; a yes puts a copy into the Library, and that copy is what stays
                p, s = pc(tool="home/Downloads/JartinsLevelingGuide-Uploader", consent="1")
                p.save(digest)
                before = set(listing(p.at("home")))
                code, out, reqs = p.run("-Setup", "-Answer", "ynn")
                assert "So automatic sending needs a copy of this program in your Library. It would go to" in out and p.copy in out, s.told("test 44, what is asked:\n" + out)
                assert "Automatic sending stays off: the Mac keeps programs that run in the background out of this folder. Move it somewhere else" in out, s.told("test 44, no copy:\n" + out)
                assert set_up(p) == [] and p.remembered().get("auto") != "1" and "localcopy" not in p.remembered(), s.told("test 44, no copy: %s" % set_up(p))
                code, out, reqs = p.run("-Setup", "-Answer", "yyn")
                assert "Copied." in out and "It runs from the copy in your Library" in out and "It is running now" in out, s.told("test 44, a copy:\n" + out)
                check_entry(p, p.copy, "1,1,2,6,3")
                assert sorted(os.listdir(p.copy)) == ["LICENSE", "Mac - Send my data.command", "README.txt", "upload.ps1"], "test 44: the copy holds %s" % sorted(os.listdir(p.copy))
                assert same_file(s.now()["dir"], p.copy), s.told("test 44: the copy is not the one that stays")
                s.until("test 44, the copy sends", lambda: sent_digest() == digest)
                n = s.pid()
                code, out, reqs = p.run()
                assert "Automatic sending is running" in out and "needs a copy" not in out and s.pid() == n, s.told("test 44, by hand from Downloads:\n" + out)
                # a newer version in Downloads, and a no to the copy: nothing is set up anew and nothing is started anew,
                # and the window says what is true: the older copy is the one that sends by itself
                s.idle()
                ps1 = os.path.join(p.tool, "upload.ps1")
                text = io.open(ps1, encoding="ascii", newline="").read()
                io.open(ps1, "w", encoding="ascii", newline="").write(re.sub(r"(?m)^\$Version = '[\d.]+'", "$Version = '9.9.9'", text))
                was = io.open(p.entry, encoding="utf-8", newline="").read()
                code, out, reqs = p.run("-Answer", "n")
                flat = " ".join(out.split())
                assert "where version %s is now" % version in flat and "Then the older copy stays as it is, and it is the one that sends by itself: version %s, in" % version in flat and \
                    out.count(p.copy) >= 2 and "This version, 9.9.9, sends when you start it." in flat, s.told("test 44, a newer version and a no to the copy:\n" + out)
                assert "does not work" not in out and "was not running" not in out and "Repaired" not in out and "Copied" not in out and \
                    "Automatic sending is running in the background, since" in out, s.told("test 44, a newer version and a no to the copy, what the window says of automatic sending:\n" + out)
                assert s.pid() == n and (s.now() or {}).get("version") == version and same_file(s.now()["dir"], p.copy) and io.open(p.entry, encoding="utf-8", newline="").read() == was, \
                    s.told("test 44, a newer version and a no to the copy: something was set up or started anew")
                # ... and a yes: asked again, copied, and the part that stays is started from the new copy
                s.idle()
                code, out, reqs = p.run("-Answer", "y")
                assert "where version %s is now" % version in out and "Copied." in out and "was ended for a moment, to put the copy" in out and "It is running now" in out, \
                    s.told("test 44, a newer version:\n" + out)
                assert (s.now() or {}).get("version") == "9.9.9" and s.pid() != n and same_file(s.now()["dir"], p.copy), s.told("test 44: the new copy is not what stays")
                # switched off from Downloads: the copy goes too
                n = s.pid()
                s.idle()
                code, out, reqs = p.run("-Setup", "-Answer", "nn")
                assert "nothing of it is running" in out, s.told("test 44, switched off:\n" + out)
                s.gone(n, "test 44, switched off")
                assert set_up(p) == [], s.told("test 44: still there after it was switched off: %s" % set_up(p))
                nothing_left(p, before, "test 44, switched off")
                allowed_calls(p)
                # ... and when the notes say "off" while the copy still runs (a run by hand switched it off, and the copy did
                #     not end in time): the copy ends, takes itself away, and has the Mac forget it
                p.save("dddd01")
                code, out, reqs = p.run("-Setup", "-Answer", "yyn")
                assert "It is running now" in out, s.told("test 44, switched on again:\n" + out)
                n = s.pid()
                s.until("test 44, the copy sends again", lambda: sent_digest() == "dddd01")
                s.idle()
                text = io.open(p.state, encoding="utf-8", newline="").read()
                assert text.count("auto=1") == 1, "test 44: the notes do not say that automatic sending is on: " + text
                io.open(p.state, "w", encoding="utf-8", newline="").write(text.replace("auto=1", "auto=0"))
                s.gone(n, "test 44, the copy with \"off\" in the notes")
                s.until("test 44, the copy takes itself away", lambda: set_up(p) == [])
                nothing_left(p, before, "test 44, the copy with \"off\" in the notes")
                assert ["launchctl", "bootout", "gui/%s/%s" % (stand_ins.UID, name)] == p.calls()[-1], s.told("test 44: the copy did not have the Mac forget it, as the last thing it did")
                allowed_calls(p)
                # the other folders the Mac keeps such programs out of: asked there too
                for place in ("home/Desktop/U", "home/Documents/Games/U", "Volumes/Stick/U", "home/Library/Mobile Documents/com~apple~CloudDocs/U", "home/Library/CloudStorage/Box/U"):
                    q, _ = pc(tool=place, pace=None, consent="1")
                    out = q.run("-Setup", "-Answer", "ynn")[1]
                    assert "needs a copy of this program in your Library" in out and "stays off: the Mac keeps programs that run in the background out of" in out and set_up(q) == [], \
                        "test 44, %s:\n%s" % (place, out)
            else:
                # 45. Linux: a folder whose name a user service cannot say: nothing is set up, and that is said
                q, _ = pc(tool="home/Games/100% wow $5/JartinsLevelingGuide-Uploader", pace=None, consent="1")
                before_q = set(listing(q.at("home")))
                out = q.run("-Setup", "-Answer", "yn")[1]
                assert "Automatic sending stays off: the name of a folder has one of the letters" in out and "give it a plainer name" in out and set_up(q) == [], "test 45, a folder with %% and $:\n" + out
                assert q.remembered().get("auto") != "1", q.remembered()
                nothing_left(q, before_q, "test 45, a folder with % and $")
                # ... and where XDG_CONFIG_HOME names another place for such files, the file goes there, and leaves from there
                q, _ = pc(pace=None, consent="1")
                q.more["XDG_CONFIG_HOME"] = q.at("home/my config")
                q.entry, q.link = q.at("home/my config/systemd/user/" + name), q.at("home/my config/systemd/user/default.target.wants/" + name)
                assert q.run("-Setup", "-Answer", "yn")[0] == 0, "test 45: not switched on"
                check_entry(q, q.tool)
                assert not os.path.exists(q.at("home/.config/systemd")), "test 45: the file went to .config although XDG_CONFIG_HOME names another place"
                assert q.run("-Setup", "-Answer", "nn")[0] == 0 and not os.path.exists(q.at("home/my config")), "test 45: still there after it was switched off: %s" % sorted(listing(q.at("home/my config")))

        with r.case("test 46"):
            # 46. the system refuses: said with the system's own words, and nothing half-made is left
            p, s = pc(consent="1")
            p.save(digest)
            before = set(listing(p.at("home")))
            if mac:
                p.fail("launchctl bootstrap|5|Bootstrap failed: 5: Input/output error")
                code, out, reqs = p.run("-Setup", "-Answer", "yn")
                assert "Automatic sending is on." in out and "It could not be started now (The Mac says: Bootstrap failed: 5: Input/output error). It starts at your next sign-in to this Mac." in out, \
                    s.told("test 46, the system does not start it:\n" + out)
                code, out, reqs = p.run()
                assert "Automatic sending is on, but is not running, and could not be started (The Mac says: Bootstrap failed" in out and "Login Items" in out, s.told("test 46, by hand:\n" + out)
                p.fail()
            else:
                p.fail("systemctl --user enable|1|Failed to enable unit: Access denied")
                code, out, reqs = p.run("-Setup", "-Answer", "yn")
                assert "Automatic sending stays off: The system says: Failed to enable unit: Access denied." in out and set_up(p) == [] and p.remembered().get("auto") != "1", \
                    s.told("test 46, the system does not take the file:\n" + out)
                nothing_left(p, before, "test 46, the system does not take the file")
                p.fail("systemctl --user restart|1|Failed to start %s: Unit not found." % name)
                code, out, reqs = p.run("-Setup", "-Answer", "yn")
                assert "Automatic sending is on." in out and "It could not be started now (The system says: Failed to start" in out and "It starts at your next sign-in." in out, \
                    s.told("test 46, the system does not start it:\n" + out)
                p.fail()
            assert not s.now() and p.system("state") == {}, s.told("test 46: something runs although the system refused")
            code, out, reqs = p.run()
            assert "Automatic sending is on, but was not running." in out and "It is running now, in the background" in out and s.now(), s.told("test 46, by hand once the system is willing:\n" + out)
            n = s.pid()
            s.idle()
            assert "nothing of it is running" in p.run("-Setup", "-Answer", "nn")[1], s.told("test 46: not switched off")
            s.gone(n, "test 46, switched off")
            nothing_left(p, before, "test 46, switched off")

        with r.case("test 47"):
            # 47. switched on before the first "Send my data", so before anybody was asked whether this may send at all
            #     (test 47 of the Windows check has the whole of it): the question about sending itself comes first. A no
            #     sets nothing up and says why; a yes is kept, and the part that stays sends.
            p, s = pc()
            p.save(digest)
            os.makedirs(os.path.dirname(p.state), exist_ok=True)   # (the notes' folder is the notes' own, not automatic sending's)
            before = set(listing(p.at("home")))
            code, out, reqs = p.run("-Setup", "-Answer", "ynn")
            flat = " ".join(out.split())
            assert code == 0 and "This sends the data the guide collected" in flat and "count the data as public" in flat and \
                "Automatic sending stays off: nothing is sent without your yes to that." in flat, s.told("test 47, a no to sending:\n" + out)
            mem = p.remembered()
            assert "consent" not in mem and "auto" not in mem and set_up(p) == [] and not s.now() and not reqs, s.told("test 47, a no to sending: %s %s" % (mem, set_up(p)))
            nothing_left(p, before, "test 47, a no to sending")
            code, out, reqs = p.run("-Setup", "-Answer", "yyn")
            flat = " ".join(out.split())
            assert code == 0 and "This sends the data the guide collected" in flat and "Automatic sending is on." in flat and "It is running now, in the background." in flat, \
                s.told("test 47, a yes to sending:\n" + out)
            assert p.remembered().get("consent") == "1" and p.remembered().get("auto") == "1" and s.now(), s.told("test 47, a yes to sending: %s" % p.remembered())
            s.until("test 47, the part that stays sends", lambda: sent_digest() == digest)
            n = s.pid()
            s.idle()
            assert "nothing of it is running" in p.run("-Setup", "-Answer", "nn")[1], s.told("test 47: not switched off")
            s.gone(n, "test 47, switched off")
            nothing_left(p, before, "test 47, switched off")

        with r.case("test 48"):
            # 48. the disk the program lies on is away (a second disk, or a locked folder, that comes after sign-in): the
            #     program is not taken for deleted. At sign-in nothing is started and nothing is taken away, and the next
            #     sign-in with the disk there starts it again. While it stays, it waits for the disk. (Deleted it is when
            #     its folder is there without it, or when the folder that one lay in is there and holds something: test 43.)
            disk, away = "home/mnt/second disk", "home/the disk, while it is away"
            p, s = pc(tool=disk + "/JartinsLevelingGuide-Uploader", consent="1", **{"sent__" + pid: "%s 1" % digest})
            p.save(digest)
            assert "It is running now" in p.run("-Setup", "-Answer", "yn")[1], s.told("test 48: not switched on")
            set_up_still = lambda: os.path.isfile(p.entry) and (mac or os.path.lexists(p.link))
            n = s.pid()
            s.idle()
            end_by_force(n)
            s.until("test 48, ended by force", lambda: not stand_ins.alive(n))
            os.rename(p.at(disk), p.at(away))
            for how in ("nothing of it is there", "the empty folder it is hung into is there"):
                if how.startswith("the empty"):
                    os.makedirs(p.at(disk))
                p.system("login")
                time.sleep(2)
                assert set_up_still(), s.told("test 48, a sign-in with the disk away (%s): what starts it was taken away" % how)
                assert p.system("state") == {} and not started_here(p.top), s.told("test 48, a sign-in with the disk away (%s): something was started" % how)
            os.rmdir(p.at(disk))
            os.rename(p.at(away), p.at(disk))
            p.system("login")
            s.until("test 48, a sign-in with the disk there again: it is started", lambda: s.now())
            p.save("dddd48")
            s.until("test 48, a sign-in with the disk there again: it sends", lambda: sent_digest() == "dddd48")
            # ... and while it stays: it says that it waits, takes nothing away, and goes on when the disk is there again
            n = s.pid()
            s.idle()
            os.rename(p.at(disk), p.at(away))
            s.until("test 48, the disk goes away while it stays: it says so", lambda: "cannot be reached just now" in s.text())
            s.looks(2)
            assert set_up_still() and s.pid() == n, s.told("test 48, the disk away while it stays: it ended, or what starts it was taken away")
            os.rename(p.at(away), p.at(disk))
            p.save("dddd49")
            s.until("test 48, the disk is there again while it stays: it sends", lambda: sent_digest() == "dddd49")
            assert s.pid() == n, s.told("test 48: the part that stays is another one")
            s.idle()
            assert "nothing of it is running" in p.run("-Setup", "-Answer", "nn")[1], s.told("test 48: not switched off")
            s.gone(n, "test 48, switched off")

        with r.case("test 49"):
            # 49. the part that stays, and the runs it starts, look nowhere else while the guide's saved file is found in
            #     the game folder that was kept in the notes. A second copy of the game on another disk (a usual place, so
            #     a search would find it) is read by a run by hand only. When the kept folder has the file no more, the
            #     part that stays looks everywhere again.
            second = "Volumes/Second Disk/Games/World of Warcraft/_forever_" if mac else GAME["Linux"]
            p, s = pc(consent="1", **{"sent__" + pid: "%s 1" % digest})
            kept = p.save(digest)
            assert "It is running now" in p.run("-Setup", "-Answer", "yn")[1], s.told("test 49: not switched on")
            assert same_file(p.remembered().get("folder", ""), p.at(game)), s.told("test 49: the game folder was not kept in the notes")
            n = s.pid()
            s.idle()
            p.game(second, pid, "dddd50", one, at=1765700000 + 100)   # the same install, with newer data
            p.system("login")   # a sign-in: the part that stays begins anew, and looks for the game as it does at its start
            s.until("test 49, a sign-in: it is started anew", lambda: (s.now() or {}).get("looked") and s.pid() != n)
            n = s.pid()
            s.idle()   # (one that had found the second copy would be idle only after it has sent it)
            s.looks(3)
            assert not Form.seen and sent_digest() == digest and "nothing new" in s.text(), \
                s.told("test 49: the part that stays looked beyond the folder that was kept (%d request(s), last sent %s)" % (len(Form.seen), sent_digest()))
            code, out, reqs = p.run()   # by hand: both are read and named, and the newer data goes
            assert code == 0 and out.count("Saved file of the guide:") == 2 and "only the newer of the two is used" in out and answers(reqs) == one and sent_digest() == "dddd50", \
                s.told("test 49, by hand with a second copy of the game: %d\n%s" % (code, out))
            assert s.pid() == n, s.told("test 49: the part that stays is another one")
            # (the run by hand has dealt with both files; the part that stays sees that its one file is not what was
            #  dealt with, starts a run, and that run finds nothing new in the folder that was kept)
            by_hand = p.remembered().get("saves.done")
            Form.seen[:] = []
            s.until("test 49, after the run by hand: the part that stays has looked at its own folder again", lambda: p.remembered().get("saves.done") not in (None, by_hand))
            s.idle()
            assert not Form.seen and sent_digest() == "dddd50", s.told("test 49: after the run by hand the part that stays sent something")
            os.remove(kept)   # the kept folder has the guide's saved file no more: now the other one counts
            p.game(second, pid, "dddd51", one, at=1765700000 + 200)
            p.system("login")
            s.until("test 49, a second sign-in: it is started anew", lambda: (s.now() or {}).get("looked") and s.pid() != n)
            s.until("test 49, the kept folder without the file: the part that stays looks everywhere, and sends", lambda: sent_digest() == "dddd51")
            n = s.pid()
            s.idle()
            assert "nothing of it is running" in p.run("-Setup", "-Answer", "nn")[1], s.told("test 49: not switched off")
            s.gone(n, "test 49, switched off")

        with r.case("test 63"):
            # 63. the places where a creature that walks around was seen (the guide's 2.28.8), with the part that
            #     stays. With the yes to them they go by themselves after a save, after the quest data, and alone when
            #     only they are new. After a no none goes. Without a line about them in the notes (the yes that 1.4.0
            #     got) none goes either, nothing is asked, and no run is started again and again for them.
            spots, more = made_up_places(pid), made_up_places(pid, sizes=(1500,), seed=20270102)
            placed = lambda: p.remembered().get("walks.sent." + pid, "").split(" ")[0]
            about = lambda: sorted(k for k in p.remembered() if k.startswith("walks"))

            def on(what, places, **state):
                """A made-up computer with automatic sending switched on and its part that stays idle. places: whether
                the saved file has places from the start. state: what the notes say besides the yes to sending."""
                q, t = pc(consent="1", **dict({"sent__" + pid: "%s 1" % digest}, **state))
                q.save(digest, **({"walks": walks_field(pid, "f0f0f0", spots)} if places else {}))
                assert "It is running now" in q.run("-Setup", "-Answer", "yn")[1], t.told("test 63, %s: not switched on" % what)
                t.idle()
                Form.seen[:] = []
                return q, t

            def off(what):
                n = s.pid()
                assert "nothing of it is running" in p.run("-Setup", "-Answer", "nn")[1], s.told("test 63, %s: not switched off" % what)
                s.gone(n, "test 63, %s, switched off" % what)

            p, s = on("with the yes to the places", False, walks="1")
            p.save("eeee01", quests=901, walks=walks_field(pid, "f0f0f1", spots))
            s.until("test 63: the quest data and the places of a save are sent by themselves", lambda: sent_digest() == "eeee01" and placed() == "f0f0f1")
            s.idle()
            assert answers(Form.seen) == one + spots, s.told("test 63: what went for a save with places, and in which order: %d request(s)" % sends())
            for q in Form.seen:
                check_request(q, p.top)
            time.sleep(6)
            Form.seen[:] = []
            p.save("eeee01", quests=901, walks=walks_field(pid, "f0f0f2", more))
            s.until("test 63: places that are new by themselves are sent", lambda: placed() == "f0f0f2")
            s.idle()
            assert answers(Form.seen) == more and sent_digest() == "eeee01", s.told("test 63: what went when only the places were new: %d request(s)" % sends())
            off("with the yes to the places")

            p, s = on("after a no to the places", True, walks="0")
            p.save("eeee02", quests=902, walks=walks_field(pid, "f0f0f4", more))
            s.until("test 63, after a no to the places: the quest data of a save is sent", lambda: sent_digest() == "eeee02")
            s.idle()
            s.looks(2)
            assert answers(Form.seen) == one and about() == ["walks"] and p.remembered().get("walks") == "0", \
                s.told("test 63, after a no to the places: %d request(s)" % sends())
            off("after a no to the places")

            p, s = on("without a line about the places", True)
            seen_at = p.remembered().get("autoseen")   # (every run that is started by itself writes the second it ran in)
            s.looks(4)
            assert not Form.seen and not about() and p.remembered().get("autoseen") == seen_at, \
                s.told("test 63, without a line about the places: %d request(s), and a run by itself was started at %s and at %s" % (sends(), seen_at, p.remembered().get("autoseen")))
            p.save("eeee03", quests=903, walks=walks_field(pid, "f0f0f0", spots))
            s.until("test 63, without a line about the places: the quest data of a save is sent", lambda: sent_digest() == "eeee03")
            s.idle()
            s.looks(2)
            assert answers(Form.seen) == one and not about(), s.told("test 63, without a line about the places: %d request(s)" % sends())
            off("without a line about the places")

        with r.case("test 66"):
            # 66. (1.4.2) The six start files have new names (Windows' tests 64 and 65 are the same for Windows). What
            #     starts automatic sending here names upload.ps1 and no start file. So when this version is unzipped
            #     over version 1.4.1, the part that stays has the system start the new program, the file that starts it
            #     is right as it is, and a run by hand finds nothing to mend. The old files are never touched.
            def old_one(new, tool=odd, said="yn"):
                """A made-up computer where version 1.4.1 sends by itself, switched on by its player; the program of
                this version lies in another folder (new)."""
                q, t = pc(tool=tool, consent="1", **{"sent__" + pid: "%s 1" % digest})
                os.makedirs(os.path.dirname(q.at(new)), exist_ok=True)
                os.rename(q.tool, q.at(new))
                put_141(q.tool)
                q.save(digest)
                code, out, reqs = q.run("-Setup", "-Answer", said)
                assert code == 0 and "It is running now" in out and (t.now() or {}).get("version") == "1.4.1", t.told("test 66, version 1.4.1 switched on: %d\n%s" % (code, out))
                t.idle()
                return q, t, q.at(new)

            def entry_text():
                return io.open(p.entry, encoding="utf-8", newline="").read()

            def off_again(what, tool):
                n = s.pid()
                code, out, reqs = p.run("-Setup", "-Answer", "nn", tool=tool)
                assert code == 0 and "nothing of it is running" in out, s.told("test 66, %s, switched off: %d\n%s" % (what, code, out))
                s.gone(n, "test 66, %s, switched off" % what)
                assert set_up(p) == [], s.told("test 66, %s: still there after it was switched off: %s" % (what, set_up(p)))
                allowed_calls(p)

            p, s, new = old_one("home/unzipped")
            n, was = s.pid(), entry_text()
            check_entry(p, p.tool, "1,1,2,6,3")
            unzip_over(p, new)
            before = old_files(p.tool)
            assert sorted(before) == OLD_NAMES and all(os.path.exists(os.path.join(p.tool, x)) for x in PLAYER_FILES), "test 66: the folder holds %s" % sorted(os.listdir(p.tool))
            s.until("test 66, unzipped over: the new version is started", lambda: (s.now() or {}).get("version") == version)
            s.until("test 66, unzipped over: the old one has ended", lambda: not stand_ins.alive(n))
            s.idle()
            n = s.pid()
            code, out, reqs = p.run()
            assert code == 0 and "Automatic sending is running in the background, since" in out and "Repaired" not in out and "another copy" not in out, \
                s.told("test 66, unzipped over, by hand: %d\n%s" % (code, out))
            assert s.pid() == n and entry_text() == was, s.told("test 66, unzipped over: the file that starts it was changed, or the part that stays is another one")
            p.system("login")
            s.until("test 66, unzipped over: the one from before the sign-in is gone", lambda: not stand_ins.alive(n))
            s.until("test 66, unzipped over: the system starts it at sign-in", lambda: (s.now() or {}).get("looked") and s.pid() != n)
            assert (s.now() or {}).get("version") == version, s.told("test 66, unzipped over: which version the system started at sign-in")
            s.idle()
            code, out, reqs = p.run(launcher="old")   # the start file's old name starts the new program too
            assert code == 0 and "send my data, version " + version in out and "Automatic sending is running" in out and \
                'You started this by its old name. From now on start "%s"' % STARTS[rules][0] in out, s.told("test 66, by the old start file: %d\n%s" % (code, out))
            assert old_files(p.tool) == before, "test 66: the old start files were touched: %s" % sorted(old_files(p.tool))
            off_again("unzipped over", p.tool)
            assert old_files(p.tool) == before, "test 66: switched off, and the old start files were touched: %s" % sorted(old_files(p.tool))

            # ... and unpacked into a folder of its own, and started there once: it takes over as every version does
            p, s, new = old_one("home/Games/another folder/JartinsLevelingGuide-Uploader")
            n, there = s.pid(), listing(p.tool)
            code, out, reqs = p.run(tool=new)
            assert code == 0 and "led to another copy of this program, or to another PowerShell. Repaired: it starts this copy now." in out and \
                "Until now it ran from another copy, or an older version, of this program." in out and "It is running now" in out, s.told("test 66, a folder of its own: %d\n%s" % (code, out))
            s.until("test 66, a folder of its own: the old one has ended", lambda: not stand_ins.alive(n))
            check_entry(p, new, "1,1,2,6,3")
            assert (s.now() or {}).get("version") == version and same_file(s.now()["dir"], new), s.told("test 66, a folder of its own: which program stays")
            s.idle()
            off_again("a folder of its own", new)
            assert listing(p.tool) == there, "test 66, a folder of its own: the old folder holds %s" % sorted(os.listdir(p.tool))

            if mac:
                # ... and a Mac's copy in the Library that version 1.4.1 made. Asked, and after a yes the new files lie
                #     beside the old start file. The file that starts it is right as it is. Off takes the whole copy.
                p, s, new = old_one("home/Downloads/unzipped", tool="home/Downloads/JartinsLevelingGuide-Uploader", said="yyn")
                assert sorted(os.listdir(p.copy)) == ["LICENSE", "README.txt", "Send my data.command", "upload.ps1"], "test 66, the copy of version 1.4.1 holds %s" % sorted(os.listdir(p.copy))
                n, was = s.pid(), entry_text()
                unzip_over(p, new)
                code, out, reqs = p.run("-Answer", "y")
                assert code == 0 and "where version 1.4.1 is now" in out and "Copied." in out and "Repaired" not in out and "It is running now" in out, \
                    s.told("test 66, the copy is made anew: %d\n%s" % (code, out))
                s.until("test 66, the copy: the old one has ended", lambda: not stand_ins.alive(n))
                assert sorted(os.listdir(p.copy)) == ["LICENSE", "Mac - Send my data.command", "README.txt", "Send my data.command", "upload.ps1"], \
                    "test 66, the new copy holds %s" % sorted(os.listdir(p.copy))
                assert (s.now() or {}).get("version") == version and same_file(s.now()["dir"], p.copy) and entry_text() == was, s.told("test 66, the copy: which program stays")
                s.idle()
                off_again("the copy", p.tool)
        return "the file's line run by the real /bin/sh" if not WINDOWS else "the file's line played in Python: Windows has no /bin/sh"
    finally:
        Form.hold.set()
        for p in pcs:   # nothing that a test started stays
            end_all(p.top)


def check_old_prints():
    """68. (1.4.2) The list in upload.ps1 of the start files by their old names ($OldFiles) holds what the released
    versions held, and nothing else: it is worked out again here from this repository's history. Of each released
    version its last commit counts (the version is the one its upload.ps1 names; 1.0 named none). The versions behind
    each fingerprint are compared too. Where git cannot give a version, this fails and says so."""
    need = ("The tests need this repository with its history for that: a clone that is not shallow, and on GitHub's "
            "machines a fetch without --depth (.github/workflows/tests.yml).")
    assert shutil.which("git"), "The start files' old fingerprints cannot be worked out: there is no git on this computer. " + need
    assert os.path.exists(os.path.join(SRC, ".git")), "The start files' old fingerprints cannot be worked out: %s is no git repository. %s" % (SRC, need)

    def git(*words):
        done = subprocess.run(["git", "-C", SRC] + list(words), capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
        return done.stdout if done.returncode == 0 else None

    last = {}
    for commit in (git("rev-list", "--topo-order", "--reverse", "HEAD") or b"").decode("ascii").split():
        text = git("cat-file", "blob", commit + ":upload.ps1")
        if text is not None:
            named = re.search(rb"(?m)^\$Version = '([\d.]+)'", text)
            last[named.group(1).decode("ascii") if named else "1.0"] = commit
    versions = ("1.0", "1.1.0", "1.2.0", "1.2.1", "1.4.0", "1.4.1")   # (1.3.0 was never released)
    lacking = [v for v in versions if v not in last]
    assert not lacking, "The start files' old fingerprints cannot be worked out: git's history here has no version %s. %s" % (", ".join(lacking), need)
    want = dict((name, {}) for name in OLD_NAMES)
    for v in versions:
        for name in OLD_NAMES:
            data = git("cat-file", "blob", "%s:%s" % (last[v], name))
            if data is not None:   # (the files for a Mac and for Linux came with 1.4.0)
                want[name].setdefault(hashlib.sha256(data).hexdigest(), []).append(v)
    block = re.search(r"(?ms)^\$OldFiles = \[ordered\]@\{\n(.*?)^\}\n", raw("upload.ps1").decode("ascii").replace("\r\n", "\n"))
    assert block, "upload.ps1 has no list $OldFiles"
    block, have = block.group(1), {}
    for name, lines in re.findall(r"(?ms)^  '([^']+)' = @\(\n(.*?)(?=^  '|\Z)", block):
        have[name] = dict((print_, of.split(", ")) for print_, of in re.findall(r"(?m)^    '([0-9a-f]{64})'[,)] +# ([\d., ]+)$", lines))
    assert have == want and len(re.findall(r"[0-9a-f]{64}", block)) == sum(len(x) for x in want.values()), \
        "upload.ps1's list of the old start files is not what the released versions held.\nIn upload.ps1: %s\nIn git: %s" % (have, want)
    return "%d fingerprints of %d released versions" % (sum(len(x) for x in want.values()), len(versions))


def check_names(r, rules):
    """67. (1.4.2) The start files by their old names, left beside the new ones when this version was unzipped over an
    older one: "Send my data" names them and asks once whether to delete them. Only a typed yes deletes them, only in
    a window that a start file by its new name opened, only what a released version brought, and on Windows only when
    the Startup shortcut leads to no old name. (That the part that stays never touches them: tests 64 and 66.)"""
    pid, digest, windows, mine = r.pid, r.digest, rules == "Windows", STARTS[rules]
    asks = "In this folder there are still start files by their old names, from an older version."
    own = {"Windows": "Send my data.cmd", "Mac": "Send my data.command", "Linux": "Send my data.sh"}[rules]   # this system's old one

    def pc(tool=None, auto="0"):
        """A made-up computer that sent its saved file before, with the six old files beside the new ones."""
        p = r.pc(rules, **({"tool": tool} if tool else {}))
        p.game(GAME[rules], pid, digest, r.one)
        p.remember(consent="1", auto=auto, **{"sent__" + pid: "%s 1" % digest})
        put_141(p.tool, *OLD_NAMES)
        return p

    def rest(folder):
        """Every file of the folder but those by an old name, with size and time."""
        return dict((k, v) for k, v in listing(folder).items() if os.path.basename(k) not in OLD_NAMES)

    def run(p, what, *args, **kw):
        there = rest(p.tool)
        code, out, reqs = p.run(*args, **kw)
        assert code == 0 and not reqs and "went wrong" not in out, "test 67, %s: ended with %d, %d request(s)\n%s" % (what, code, len(reqs), out)
        assert rest(p.tool) == there, "test 67, %s: another file of the folder was touched: %s" % (what, sorted(os.listdir(p.tool)))
        return out

    def kept(p):
        return [k for k in p.remembered() if k.startswith("keepold.")]

    def named(out, name):   # how often the file has a line of its own in the window
        return len(re.findall(r"(?m)^  %s(?: \(|\r?$)" % re.escape(name), out))

    def untouched(p, what, out, before):
        assert asks not in out, "test 67, %s: asked about the old files:\n%s" % (what, out)
        assert old_files(p.tool) == before and not kept(p), "test 67, %s: the folder holds %s, the notes %s" % (what, sorted(os.listdir(p.tool)), p.remembered())

    # a yes: all six are named and deleted, nothing else is; and then there is nothing to ask about
    p = pc()
    out = run(p, "a yes", launcher=True, said="y\n\n")
    assert asks in out and all(named(out, n) == 1 for n in OLD_NAMES) and "Deleted." in out, "test 67, a yes:\n" + out
    assert not old_files(p.tool) and not kept(p), "test 67, a yes: the folder holds %s, the notes %s" % (sorted(os.listdir(p.tool)), p.remembered())
    untouched(p, "after a yes", run(p, "after a yes", launcher=True, said="\n"), {})

    # Enter alone is a no: nothing is deleted, and this folder is not asked about again; another folder is
    p = pc()
    before = old_files(p.tool)
    assert sorted(before) == OLD_NAMES, "test 67: the test did not lay the old files"
    out = run(p, "Enter alone", launcher=True, said="\n\n")
    assert asks in out and "Nothing was deleted, and you are not asked again." in out, "test 67, Enter alone:\n" + out
    assert old_files(p.tool) == before and len(kept(p)) == 1, "test 67, Enter alone: the folder holds %s, the notes %s" % (sorted(os.listdir(p.tool)), p.remembered())
    out = run(p, "the start after Enter alone", launcher=True, said="y\n\n")
    assert asks not in out and old_files(p.tool) == before, "test 67, asked again after a no:\n" + out
    second = tool_copy(SRC, p.at(("drives/D" if windows else "home") + "/Uploader two"))
    put_141(second, *OLD_NAMES)
    out = run(p, "another folder after a no", launcher=True, said="n\n\n", tool=second)
    assert asks in out and old_files(second) == before and len(kept(p)) == 2, "test 67, another folder after a no: %s\n%s" % (p.remembered(), out)

    # nobody can answer, as when the window is closed: nothing is deleted or remembered, and the next start asks
    p = pc()
    out = run(p, "no answer", launcher=True, said="")
    assert asks in out and "This question comes again the next time." in out and old_files(p.tool) == before and not kept(p), "test 67, no answer: %s\n%s" % (p.remembered(), out)
    out = run(p, "the start after no answer", launcher=True, said="y\n\n")
    assert asks in out and not old_files(p.tool), "test 67, the start after no answer: the folder holds %s\n%s" % (sorted(os.listdir(p.tool)), out)

    # a file that is not as a release brought it stays, and the window says so; one of version 1.0 goes. When only
    # such files are left, nothing is asked
    p = pc()
    changed = before[own] + b"# the player's own line\n"
    io.open(os.path.join(p.tool, own), "wb").write(changed)
    io.open(os.path.join(p.tool, "Automatic sending on or off.cmd"), "wb").write(harness.released_file(*SWITCH_10))
    out = run(p, "a changed file", launcher=True, said="y\n\n")
    assert asks in out and "So they stay:" in out and named(out, own) == 1 and out.index("So they stay:") < out.rindex("  " + own), "test 67, a changed file:\n" + out
    assert old_files(p.tool) == {own: changed}, "test 67, a changed file: of the old files these are there: %s" % sorted(old_files(p.tool))
    untouched(p, "only a changed file", run(p, "only a changed file", launcher=True, said="y\n\n"), {own: changed})

    # a link by an old name stays, and so does what it leads to
    linked = "a link by an old name too"
    p = pc()
    link, target = os.path.join(p.tool, own), p.at("elsewhere.txt")
    io.open(target, "wb").write(before[own])
    os.remove(link)
    try:
        os.symlink(target, link)
    except OSError:
        linked = "a link by an old name was NOT tested (Windows makes none for this user)"
    else:
        out = run(p, "a link", launcher=True, said="y\n\n")
        assert "So they stay:" in out and os.path.islink(link) and io.open(target, "rb").read() == before[own] and sorted(old_files(p.tool)) == [own], "test 67, a link:\n" + out

    # a file that cannot be deleted stays and is named with the reason; the others go; nothing is asked again
    for how in ("read-only",) + (("held open",) if WINDOWS else ()):
        p = pc()
        stuck, hold = os.path.join(p.tool, own), None
        if how == "read-only":
            os.chmod(stuck, 0o444)
        else:
            hold = io.open(stuck, "rb")   # (Windows deletes no file that a program has open in this way)
        try:
            out = run(p, how, launcher=True, said="y\n\n")
            assert "Deleted, but not these:" in out and named(out, own) == 2 and (how != "read-only" or "  %s (it is read-only)" % own in out), "test 67, a file that is %s:\n%s" % (how, out)
            assert old_files(p.tool) == {own: before[own]} and len(kept(p)) == 1, "test 67, a file that is %s: of the old files these are there: %s; the notes: %s" % (how, sorted(old_files(p.tool)), p.remembered())
            assert asks not in run(p, "after " + how, launcher=True, said="y\n\n"), "test 67, asked again about a file that is " + how
        finally:
            if hold:
                hold.close()
            os.chmod(stuck, 0o755)

    # started through an old file: not asked (that file is running), and told the new name. Without any start file: nothing
    p = pc()
    told = "You started this by its old name. From now on start \"%s\"" % mine[0]
    out = run(p, "by an old start file", launcher="old", said="y\n\n")
    untouched(p, "by an old start file", out, before)
    assert told in out, "test 67, by an old start file: the window does not tell the new name:\n" + out
    out = run(p, "without a start file", said="y\n\n")
    untouched(p, "without a start file", out, before)
    assert told not in out, "test 67, without a start file:\n" + out

    # a run by itself, a send of the part that stays, and "Automatic sending on or off": never asked
    for args in (("-Auto",), ("-Auto", "-Watched"), ("-Setup", "-Answer", "nn")):
        untouched(p, " ".join(args), run(p, " ".join(args), *args, launcher=True), before)

    # the new files are not all there: not asked
    os.remove(os.path.join(p.tool, mine[1]))
    untouched(p, "a new file is missing", run(p, "a new file is missing", launcher=True, said="y\n\n"), before)

    if windows:
        # the shortcut led to the old name: it is mended first, and then comes the question
        p = pc(auto="1")
        p.make_shortcut(os.path.join(p.tool, "Send my data.cmd"))
        out = run(p, "the shortcut is mended", launcher=True, said="y\n\n")
        assert 0 < out.index("led to the old name of its start file. Repaired:") < out.index(asks) and not old_files(p.tool) and \
            os.path.normcase(p.shortcut() or "") == os.path.normcase(os.path.join(p.tool, mine[0])), "test 67, the shortcut is mended: it leads to %s\n%s" % (p.shortcut(), out)
        # it cannot be mended (the folder is a temporary one): not asked
        p = pc(tool="temp/Uploader", auto="1")
        p.make_shortcut(os.path.join(p.tool, "Send my data.cmd"))
        out = run(p, "the shortcut is not mended", launcher=True, said="y\n\n")
        assert "and no new one was made" in out, "test 67, the shortcut is not mended:\n" + out
        untouched(p, "the shortcut is not mended", out, before)
        # automatic sending is off in the notes, and a shortcut to the old name is there all the same: not asked
        p = pc()
        p.make_shortcut(os.path.join(p.tool, "Send my data.cmd"))
        untouched(p, "off, and a shortcut to the old name", run(p, "off, and a shortcut to the old name", launcher=True, said="y\n\n"), before)
    return linked


def check_watch_file(r):
    """Windows: the file the part that stays holds open, and how it is read, each by itself.

    The two functions are taken out of upload.ps1 as they are written there and run alone, so that what a reader finds
    in the file can be set by the test: nothing in it yet (whoever holds it has only just begun), then its text with
    the rest of an older, longer text behind it."""
    d = os.path.join(r.tmp, "watch")
    os.makedirs(d)
    script = os.path.join(d, "alone.ps1")

    def run(body):
        io.open(script, "w", encoding="ascii", newline="\r\n").write(body)
        done = subprocess.run(ps_file(script), capture_output=True, encoding="utf-8", errors="replace", timeout=300, stdin=subprocess.DEVNULL, env=env())
        assert done.returncode == 0, "the test's own script failed:\n%s%s" % (done.stdout, done.stderr)
        return done.stdout.split()

    # Read-Watch: what Read-Shared gives is the test's, a text at each call and the last one from then on
    head = """$ErrorActionPreference = 'Stop'
$OS = 'Windows'
$statePath = Join-Path $PSScriptRoot 'uploader.txt'
function Watch-Path { return ($statePath + '.watch') }
$script:Reads = 0
function Read-Shared([string]$path) { $script:Reads++; return $Texts[[Math]::Min($script:Reads, $Texts.Count) - 1] }
""" + function_text("Read-Watch") + """
function Tell($w) {
  if ($null -eq $w) { 'nothing' } else { 'pid:' + $w['pid'] + ';says:' + $w['says'] + ';since:' + $w['since'] + ';keys:' + $w.Count }
  'reads:' + $script:Reads
  'file:' + [System.IO.File]::Exists((Watch-Path))
}
"""
    hold = "$held = New-Object System.IO.FileStream((Watch-Path), 'OpenOrCreate', 'ReadWrite', 'Read')\ntry { Tell (Read-Watch) } finally { $held.Close() }\n"
    whole = "version=1.4.0`r`ndir=X`r`npid=4242`r`nsays=new`r`nsince=5`r`n"
    # held, and empty at the first two looks: it looks again, and of a word that stands there twice it takes the first
    got = run("$Texts = @('', '', \"%sd=170`r`nsays=old`r`nsince=1`r`n\")\n" % whole + head + hold)
    assert got == ["pid:4242;says:new;since:5;keys:6", "reads:3", "file:True"], "a file that says nothing at first: %s" % got
    # held, and empty for good: it gives up after a moment, and does not take it for "nothing runs"
    got = run("$Texts = @('')\n" + head + hold)
    assert got == ["pid:;says:;since:;keys:0", "reads:11", "file:True"], "a file that never says anything: %s" % got
    # held, with its text: read once
    got = run("$Texts = @(\"%s\")\n" % whole + head + hold)
    assert got == ["pid:4242;says:new;since:5;keys:5", "reads:1", "file:True"], "a file with its text: %s" % got
    # held by nobody (left over from a PC that went off): it is deleted, and nothing runs. And no file at all.
    got = run("$Texts = @(\"%s\")\n" % whole + head + "[System.IO.File]::WriteAllText((Watch-Path), 'version=1')\nTell (Read-Watch)\nTell (Read-Watch)\n")
    assert got == ["nothing", "reads:0", "file:False"] * 2, "a file nobody holds: %s" % got

    # Write-Watch: a long text, a short one, a long one again: after each the file is that text, letter for letter
    # (that it says who holds it at every moment in between is checked with the part that stays itself, test 25)
    body = """$ErrorActionPreference = 'Stop'
$Version = '1.4.0'
""" + function_text("Write-Watch") + """
$path = Join-Path $PSScriptRoot 'written.watch'
$f = New-Object System.IO.FileStream($path, 'Create', 'ReadWrite', 'Read')
$look = New-Object System.IO.FileStream($path, 'Open', 'Read', 'ReadWrite')   # somebody has it open to read all the while
function Now-Holds {   # read anew each time: a reader that stays open may give what it read before (PowerShell 7's does)
  $now = New-Object System.IO.FileStream($path, 'Open', 'Read', 'ReadWrite')
  try {
    $bytes = New-Object 'byte[]' $now.Length
    $n = 0
    while ($n -lt $bytes.Length) { $got = $now.Read($bytes, $n, $bytes.Length - $n); if ($got -le 0) { break }; $n += $got }
    [Convert]::ToBase64String($bytes, 0, $n)
  } finally { $now.Close() }
}
'pid:' + $PID
Write-Watch $f @{ since = 5; looked = 7; says = ('x' * 200) }
Now-Holds
Write-Watch $f @{ since = 5; says = 'short' }
Now-Holds
Write-Watch $f @{ since = 6; looked = 9; says = ('y' * 300) }
Now-Holds
$look.Close(); $f.Close()
"""
    import base64
    got = run(body)
    start = "version=1.4.0\r\ndir=%s\r\npid=%s\r\n" % (d, got[0][4:])
    want = [start + "looked=7\r\nsays=%s\r\nsince=5\r\n" % ("x" * 200), start + "says=short\r\nsince=5\r\n", start + "looked=9\r\nsays=%s\r\nsince=6\r\n" % ("y" * 300)]
    assert [base64.b64decode(g).decode("utf-8") for g in got[1:]] == want, "what Write-Watch left in its file: %s" % [base64.b64decode(g) for g in got[1:]]


def dragged(folder):
    """A folder as a terminal window gets it when it is dragged there: a backslash before every letter that is none."""
    return re.sub(r"([^A-Za-z0-9_/.\-])", r"\\\1", folder)


def private_folder(path):
    """On a real Mac or Linux the folder with the notes is the player's alone."""
    if not WINDOWS:
        mode = os.stat(path).st_mode & 0o777
        assert mode == 0o700, "the folder with the notes can be read by others: %o" % mode


def listing(top):
    """Every file under a folder with its size and time: what a run that must change nothing is measured by."""
    out = {}
    for d, _, files in os.walk(top):
        for f in files + [""]:
            s = os.stat(os.path.join(d, f))
            out[os.path.join(d, f)] = (s.st_size if f else 0, s.st_mtime_ns if f else 0)
    return out


def check_asking(r, rules, odd, asks, hint):
    """A Mac and Linux: found nowhere, the player is asked; a folder may be typed, pasted or dragged into the window."""
    pid, digest, one, ok = r.pid, r.digest, r.one, r.ok
    folder = "/" + os.path.dirname(odd)   # as the player sees it
    p = r.pc(rules)
    p.game(odd, pid, digest, one)
    code, out, reqs = p.run()   # nobody can answer: the input is closed
    assert code == 2 and not reqs and "Nothing was sent" in out and "went wrong" not in out, "no folder and no input: %d %s" % (code, out)
    assert asks in out and hint in out, "the question is not this system's:\n" + out
    assert "FAILED | The game folder was not found." in io.open(p.runs).read(), "the run was not noted: " + io.open(p.runs).read()
    # in the real window's way (the start file, the answers typed): first something that is no folder, then the folder dragged in
    code, out, reqs = p.run(launcher=True, said="Games\n%s\ny\nn\n\n" % dragged(folder))
    assert answers(reqs) == one and "not a whole folder name" in out and "starts with /" in out and "Found it" in out, "typed folder: %d requests\n%s" % (len(reqs), out)
    assert p.remembered().get("folder") == p.top + os.sep + folder[1:], "the typed folder was not remembered: %s" % p.remembered()
    p.game(odd, pid, "131313", one)
    out = ok(p, "the remembered folder", "-Answer", "n")
    assert "Where is World of Warcraft" not in out, "the folder was asked for again:\n" + out
    for q in Form.seen:
        everything = q["path"] + q["body"] + "".join(q["headers"].values())
        assert "My+Things" not in everything and "My%20Things" not in everything and "My Things" not in everything, "the folder was sent"
    # every way a folder reaches the window, and whatever is typed inside the game will do
    quoted = "'" + folder.replace("'", "'\\''") + "'"
    for typed in (folder, dragged(folder), '"%s"' % folder, quoted, "file://" + urllib.parse.quote(folder), "  %s/  " % dragged(folder),
                  folder + "/_forever_/WTF", dragged(folder + "/_forever_/WTF/Account/SECRETACCT/SavedVariables/JartinsLevelingGuide.lua")):
        p = r.pc(rules)
        p.game(odd, pid, digest, one)
        ok(p, "typed: " + typed, "-Answer", "yn", "-Typed", typed)
    # "~" is the player's own folder
    p = r.pc(rules)
    p.game("home/My Games/wow here/_forever_", pid, digest, one)
    ok(p, "typed: a folder in one's own", "-Answer", "yn", "-Typed", "~/My\\ Games/wow\\ here")
    assert p.remembered().get("folder") == os.path.join(p.at("home"), "My Games/wow here"), p.remembered()
    p = r.pc(rules)
    p.game("opt/x/World of Warcraft/_forever_", pid, digest, one)
    p.write("opt/empty/note.txt", "no game here")
    out = ok(p, "typed: first a folder without the game, then the one above it", "-Answer", "yn", "-Typed", "/opt/empty|/opt/x")
    assert "World of Warcraft is not in that folder" in out, out
    # the game is found, the guide has saved nothing there: that is said, with the folder, and another one can be typed
    p = r.pc(rules)
    p.game(GAME[rules], pid, None, None)
    p.game(odd, pid, digest, one)
    out = ok(p, "the guide is in another game folder", "-Answer", "yn", "-Typed", folder)
    assert "the guide has not saved anything in it" in out and p.at(GAME[rules]) in out, out


def check_not_possible(r, rules):
    """A Mac and Linux: where the system cannot start anything at sign-in, that is said, nothing is asked about it,
    nothing is made, and sending by hand goes on as ever."""
    pid, digest, one = r.pid, r.digest, r.one
    words = {"Mac": "this Mac has no launchctl", "Linux": "this system has no systemd for your own programs (systemctl --user)"}[rules]

    def none(p, what):
        p.game(GAME[rules], pid, digest, one)
        before = set(listing(p.at("home")))
        # asked what may be sent by itself: why it cannot be here, then the numbers and nothing else
        code, out, reqs = p.run("-Setup", "-Answer", "y")
        mem = p.remembered()
        assert code == 0 and not reqs and "Sending by itself after you play is not possible here: " + words in out, "%s, %s: %d\n%s" % (rules, what, code, out)
        assert mem.get("combat") == "1" and "auto" not in mem and "Send new data by itself" not in out, "%s, %s: %s\n%s" % (rules, what, mem, out)
        # by hand: sent, and the same sentence in the place of the question
        out = r.ok(p, "%s, %s, by hand" % (rules, what), "-Answer", "y")
        assert "not possible here" in out and "auto" not in p.remembered(), out
        # (the notes, their folder and the folders made on the way to it are the notes' own: they are there after any run)
        notes = os.path.dirname(p.state)
        left = {f for f in set(listing(p.at("home"))) - before if not f.startswith(notes) and not notes.startswith(f)}
        assert not left and not os.path.exists(p.entry) and not os.path.lexists(p.link), "%s, %s: something was made for automatic sending: %s" % (rules, what, sorted(left))
        return p

    p = none(r.pc(rules, tools=False), "a system without the tool")
    assert not p.calls(), "a tool was asked that is not there: %s" % p.calls()
    if rules == "Linux":   # systemctl is there, and there is no systemd for this user behind it
        p = r.pc(rules)
        p.fail("systemctl --user show-environment|1|Failed to connect to bus: No medium found")
        none(p, "no systemd for the user")
        assert [c for c in p.calls() if c[:3] != ["systemctl", "--user", "show-environment"]] == [], "more was asked of the system than whether it is there: %s" % p.calls()
    # the part that stays, started there all the same (nothing does that): it finds nothing to do, ends, and leaves nothing
    p = r.pc(rules, tools=False)
    p.game(GAME[rules], pid, digest, one)
    p.remember(consent="1")
    for args in (["-Watch", "-Pace", "1,1,2,6,3"], ["-Auto", "-Watched"], ["-Auto"]):
        code, out, reqs = p.run(*args)
        assert code == 0 and out.strip() == "" and (not reqs or args != ["-Watch", "-Pace", "1,1,2,6,3"]), "%s on %s: %d %r" % (args, rules, code, out)
        assert not os.path.exists(p.state + ".watch") and not os.path.exists(p.entry), "%s left something behind" % args
    assert not started_here(p.top), "something still runs"


def check_letters(r, rules):
    """Folders with letters that are not English: found, remembered and read back the same under every PowerShell."""
    pid, digest, one = r.pid, r.digest, r.one
    name = "Spiele \u00dcbung \u00f1 \u65e5\u672c"
    place = {"Windows": "drives/D/%s/wow here", "Mac": "Users/Shared/%s/wow here", "Linux": "home/%s/wow here"}[rules] % name
    p = r.pc(rules)
    p.game(place + "/_forever_", pid, digest, one, account="\u00c5CC\u00d6UNT \u00e9")
    typed = p.at(place) if p.windows else "/" + place
    r.ok(p, "a folder with other letters, typed", "-Answer", "yn", "-Typed", typed)
    want = p.at(place) if p.windows else p.top + os.sep + place
    kept = io.open(p.state, "rb").read()
    assert not kept.startswith(b"\xef\xbb\xbf") and ("folder=" + want).encode("utf-8") + b"\r\n" in kept.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"), \
        "the folder is not kept as UTF-8: %r" % kept
    p.game(place + "/_forever_", pid, "141414", one, account="\u00c5CC\u00d6UNT \u00e9")
    out = r.ok(p, "the folder with other letters, remembered", "-Answer", "n")
    assert "Where is World of Warcraft" not in out, "the folder was not read back as it was kept:\n" + out
    for f in (p.state, p.runs):
        io.open(f, encoding="utf-8").read()   # (whatever is in them is UTF-8)


def check_switch(r):
    """-System is for the tests: without a made-up computer it does nothing but end the run, and it takes only the
    two names."""
    p = r.pc(REAL)
    p.game(GAME[REAL], r.pid, r.digest, r.one)
    other = [s for s in ("Mac", "Linux") if s != REAL][0]
    where = ["-Endpoint", r.url, "-Field", FIELD, "-State", p.state, "-StartupDir", p.startup]
    for args in (["-System", other] + where, ["-System", "Amiga", "-Look", p.top] + where, ["-System", other.lower(), "-Look", p.top] + where):
        Form.seen[:] = []
        done = subprocess.run(ps_file(os.path.join(p.tool, "upload.ps1"), "-Wow", p.at(GAME[REAL]), "-Answer", "yn", *args), capture_output=True,
                              encoding="utf-8", errors="replace", timeout=600, stdin=subprocess.DEVNULL, env=p.env())
        assert done.returncode == 2 and not Form.seen and "-System is for the tests only" in done.stdout, "%s: %d %s" % (args[:2], done.returncode, done.stdout)
    assert not os.path.exists(p.state), "a run that was refused wrote its notes"


def check_own_places(r):
    """Windows: a run that carries a word of the tests and does not name both its own notes and its own Startup
    folder ends at once and has written nothing. So a test that forgot one of the two could not reach the uploader a
    player uses on this PC: not its notes and its copy of itself in %LOCALAPPDATA%\\JartinsLevelingGuide, and not its
    shortcut in the Startup folder.

    What is made-up for these runs, and what is not. %LOCALAPPDATA% and %APPDATA% are made-up folders, and every
    run names -Look: so a run that got through would keep its notes and look for the game inside the made-up PC,
    where this test sees it. The Startup folder is NOT made-up where a run names none: Windows gives its place
    from its own record, whatever %APPDATA% says. There the program's own guard is all that stands before the
    real folder. So:
    - check_reach comes first, and not one program is started when it fails: it holds the guard to its words and
      to its place in the program, before the notes and the Startup folder are chosen;
    - the runs that name no Startup folder are only such as never touch the shortcut even without the guard, with
      the empty notes they find: a run by hand that is given no answer, the run at sign-in (-Auto), and the part
      that stays (-Watch). "Automatic sending on or off" (-Setup) is left out of them: its yes would make the
      shortcut and its no, or no answer, would delete it. It is run where the Startup folder is named and the
      notes are not: there all it could reach is made-up."""
    check_reach()
    p = r.pc("Windows")
    p.game(GAME["Windows"], r.pid, r.digest, r.one)   # a run that got through would have something to send
    for d in ("own/Local", "own/Roaming"):
        os.makedirs(p.at(d))
    e = p.env()
    e.update(LOCALAPPDATA=p.at("own/Local"), APPDATA=p.at("own/Roaming"))

    def written():   # what a run of the program leaves: its notes and the files beside them, a shortcut, a copy of itself
        found = [os.path.join(d, f) for d, _, files in os.walk(p.top) for f in files if f.lower().startswith("uploader") or f.lower().endswith(".lnk")]
        return sorted(found + [os.path.join(d, x) for d, dirs, _ in os.walk(p.top) for x in dirs if x in ("JartinsLevelingGuide", "Uploader")])

    assert not written(), "the test's own made-up PC holds what it looks for: %s" % written()
    test = ["-Endpoint", r.url, "-Field", FIELD, "-Look", p.top]
    plain = ([], ["-Auto"], ["-Watch"])   # they never touch the shortcut while the notes are empty, guard or no guard
    count = 0
    try:
        for what, named, modes in (("neither", test, plain),
                                   ("neither, and -Look as the only word of the tests", ["-Look", p.top], plain),
                                   ("-State alone", test + ["-State", p.state], plain),
                                   ("-StartupDir alone", test + ["-StartupDir", p.startup], plain + (["-Setup", "-Answer", "yy"],))):
            for mode in modes:
                Form.seen[:] = []
                done = subprocess.run(ps_file(os.path.join(p.tool, "upload.ps1"), *(mode + named)), capture_output=True, encoding="utf-8", errors="replace",
                                      timeout=300, stdin=subprocess.DEVNULL, env=e)
                out = (done.stdout or "") + (done.stderr or "")
                # (the run at sign-in and the part that stays have no window to say it in: upload.ps1 sets $Auto for
                #  -Watch too, and Say writes nothing then. So they end with 2 and not a word)
                said = out.strip() == "" if mode in (["-Auto"], ["-Watch"]) else "A test has to name its own -State and -StartupDir." in out
                assert done.returncode == 2 and said and not Form.seen and not written() and not os.listdir(p.startup), \
                    ("a run with a word of the tests, %s named, %s: it ended with %d (2 is right), %d request(s) reached the form, and it left %s\n%s"
                     % (what, " ".join(mode) or "by hand", done.returncode, len(Form.seen), written() + os.listdir(p.startup) or "nothing", out))
                count += 1
        assert not started_here(p.top), "a run that was held back left something running: %s" % started_here(p.top, lines=True)
    finally:
        end_all(p.top)   # (nothing, unless a run got through and started the part that stays in the made-up PC)
    return "%d runs held back" % count


def found_once(r, p, what):
    """A game that the computer has under more than one name (a link leads to it): it is read once, named once and
    sent once. What is looked for is what the program itself writes: its line for each saved file it found, its
    sentence for a second find of one install, and what reached the form. Not a word, which another sentence of the
    window may hold as well ("again" stands in the question about automatic sending since 1.4.0)."""
    code, out, reqs = p.run("-Answer", "y")
    lines = out.splitlines()
    named = [l for l in lines if l.startswith("Saved file of the guide")]
    twice = [l for l in lines if "The same install" in l]
    assert code == 0 and len(named) == 1 and not twice and answers(reqs) == r.one, \
        ("%s: ended with %d; the saved file was named %d time(s) (once is right), a second find of the same install was spoken of %d time(s) "
         "(never is right), and %d request(s) reached the form (one is right, with the one code)\n%s" % (what, code, len(named), len(twice), len(reqs), out))


def check_mac(r):
    """A Mac's rules: where the game is looked for, what is asked, where the notes go."""
    rules, pid, digest, one, ok = "Mac", r.pid, r.digest, r.one, r.ok
    with r.case("the Applications folder, the notes and a second run"):
        # the Applications folder
        p = r.pc(rules)
        p.game(GAME[rules], pid, digest, one)
        out = ok(p, "the Applications folder", "-Answer", "y")
        assert "a usual place" in out and p.at(GAME[rules]) in out, "the window does not say what was found where:\n" + out
        assert os.path.isfile(p.at("home/Library/Application Support/JartinsLevelingGuide/uploader.txt")), "the notes are not in the Library"
        private_folder(p.at("home/Library/Application Support/JartinsLevelingGuide"))
        out = ok(p, "a second run", expect=[])
        assert "Last time data was sent from this Mac" in out, out
    with r.case("the other usual places"):
        # the other usual places, one at a time: the player's own Applications and Games, the shared folder, other disks
        for place in ("home/Applications/World of Warcraft/_forever_", "home/Games/World of Warcraft/_forever_", "Users/Shared/World of Warcraft/_forever_",
                      "Volumes/Games Disk/World of Warcraft/_forever_", "Volumes/Games Disk/Games/World of Warcraft/_forever_",
                      "Volumes/Other/Applications/World of Warcraft/_forever_", "Volumes/Other/Blizzard/World of Warcraft/_forever_", "Applications/World of Warcraft"):
            p = r.pc(rules)
            p.game(place, pid, digest, one)
            out = ok(p, place, "-Answer", "y")
            assert "a usual place" in out and p.at(place) in out, out
    odd = "Volumes/Other Disk/My Things/WoW [new] & 'old'/_forever_"   # a place nobody could guess, with letters that trip scripts
    with r.case("the folder named by Battle.net's list"):
        # Battle.net's list of its games
        p = r.pc(rules)
        p.game(odd, pid, digest, one)
        p.write("Users/Shared/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28/%s\x12\x02us\x18\x02 \xff\xfe" % os.path.dirname(odd).encode("ascii"))
        out = ok(p, "the folder named by Battle.net's list", "-Answer", "y")
        assert "Battle.net's list" in out, out
    with r.case("a game that is running"):
        # a game that is running: it will not always be running, so its folder is remembered
        p = r.pc(rules)
        p.game(odd, pid, digest, one)
        p.write("running.txt", "/%s/World of Warcraft Forever.app/Contents/MacOS/World of Warcraft\n" % odd)
        out = ok(p, "the game that is running", "-Answer", "y")
        assert "the game that is running" in out, out
        os.remove(p.at("running.txt"))
        p.game(odd, pid, "121212", one)
        ok(p, "the running game's folder at the next run")
    with r.case("the Mac's own disk among the other disks"):
        if not WINDOWS:   # the Mac's own disk has a name among the other disks too (a link to the top): its game is found once
            p = r.pc(rules)
            p.game(GAME[rules], pid, digest, one)
            os.makedirs(p.at("Volumes"))
            os.symlink(p.top, p.at("Volumes/Macintosh HD"))
            found_once(r, p, "the Mac's own disk among the other disks")
    with r.case("asking for the folder"):
        check_asking(r, rules, odd, "Where is World of Warcraft on this Mac?", "Finder")
    with r.case("a system that cannot start anything at sign-in"):
        check_not_possible(r, rules)
    with r.case("other letters in folder names"):
        check_letters(r, rules)
    with r.case("a security setting that holds scripts back"):
        p = r.pc(rules)
        held_back(p, "A security setting on this Mac holds scripts back")


def check_linux(r):
    """Linux' rules: the folders Wine and its kin make, capital and small letters, where the notes go."""
    rules, pid, digest, one, ok = "Linux", r.pid, r.digest, r.one, r.ok
    places = (("plain Wine", GAME[rules]),
              ("Lutris", "home/Games/world-of-warcraft/drive_c/Program Files (x86)/World of Warcraft/_forever_"),
              ("Steam's Proton", "home/.steam/steam/steamapps/compatdata/3141592653/pfx/drive_c/Program Files (x86)/World of Warcraft/_forever_"),
              ("Steam in its other place", "home/.local/share/Steam/steamapps/compatdata/27182/pfx/drive_c/Games/World of Warcraft/_forever_"),
              ("Steam as a Flatpak", "home/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata/1/pfx/drive_c/World of Warcraft/_forever_"),
              ("Bottles", "home/.local/share/bottles/bottles/Gaming/drive_c/Program Files (x86)/World of Warcraft/_forever_"),
              ("Bottles as a Flatpak", "home/.var/app/com.usebottles.bottles/data/bottles/bottles/Gaming/drive_c/World of Warcraft/_forever_"))
    with r.case("the usual places, the notes and a second run"):
        for what, place in places:
            p = r.pc(rules)
            p.game(place, pid, digest, one)
            out = ok(p, what, "-Answer", "y")
            assert "a usual place" in out and p.at(place) in out, "%s: the window does not say what was found where:\n%s" % (what, out)
        # the notes: where the XDG rules put a program's own data
        assert os.path.isfile(p.at("home/.local/share/JartinsLevelingGuide/uploader.txt")), "the notes are not in .local/share"
        private_folder(p.at("home/.local/share/JartinsLevelingGuide"))
        out = ok(p, "a second run", expect=[])
        assert "Last time data was sent from this computer" in out, out
    with r.case("XDG_DATA_HOME"):
        p = r.pc(rules)
        p.game(GAME[rules], pid, digest, one)
        p.more["XDG_DATA_HOME"] = p.at("home/my data")
        ok(p, "XDG_DATA_HOME is set", "-Answer", "y")
        assert os.path.isfile(p.at("home/my data/JartinsLevelingGuide/uploader.txt")) and not os.path.exists(p.at("home/.local/share/JartinsLevelingGuide")), "the notes did not go where XDG_DATA_HOME says"
        private_folder(p.at("home/my data/JartinsLevelingGuide"))
    with r.case("settings that name folders outside the made-up computer"):
        # ... and a test never writes outside its made-up computer, whatever the settings of the real one say
        p = r.pc(rules)
        p.game(GAME[rules], pid, digest, one)
        p.more["XDG_DATA_HOME"], p.more["WINEPREFIX"] = os.path.join(r.tmp, "outside"), os.path.join(r.tmp, "outside", "prefix")
        there = os.path.join(r.tmp, "outside", "prefix", "drive_c", "World of Warcraft", "_forever_", "WTF", "Account", "ELSEWHERE", "SavedVariables")
        os.makedirs(there)   # a game with another install's data: were it looked at, it would be sent
        io.open(os.path.join(there, "JartinsLevelingGuide.lua"), "w", encoding="utf-8", newline="").write(
            saved_file("0a0b0c", "abcdef", [one[0].replace("JLG1." + pid, "JLG1.0a0b0c")]))
        out = ok(p, "settings that name folders outside the made-up computer", "-Answer", "y")
        assert os.listdir(os.path.join(r.tmp, "outside")) == ["prefix"] and "outside" not in out and os.path.isfile(p.state), "a test left its made-up computer:\n" + out
    with r.case("Steam's folder under three names"):
        if not WINDOWS:   # Steam's folder is often a link to its other place: the game there is found once
            p = r.pc(rules)
            p.game(places[3][1], pid, digest, one)
            os.makedirs(p.at("home/.steam"))
            os.symlink(p.at("home/.local/share/Steam"), p.at("home/.steam/steam"))
            os.symlink(p.at("home/.local/share/Steam"), p.at("home/.steam/root"))
            found_once(r, p, "Steam's folder under three names")
    with r.case("the folder WINEPREFIX names"):
        # the folder WINEPREFIX names
        p = r.pc(rules)
        p.game("home/somewhere else/my prefix/drive_c/Program Files/World of Warcraft/_forever_", pid, digest, one)
        code, out, reqs = p.run("-Answer", "y")
        assert code == 2 and not reqs and "Could not find the game folder" in out, "a game in a place nobody names: %d %s" % (code, out)
        p.more["WINEPREFIX"] = p.at("home/somewhere else/my prefix")
        ok(p, "the folder WINEPREFIX names", "-Answer", "y")
    with r.case("Battle.net's list inside Wine's folder"):
        # Battle.net's list inside Wine's folder names the game's folder as Windows would
        p = r.pc(rules)
        p.game("home/.wine/drive_c/My Things/Blizz/World of Warcraft/_forever_", pid, digest, one)
        p.write("home/.wine/drive_c/ProgramData/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28C:/My Things/Blizz/World of Warcraft\x12\x02us\x18\x02 \xff\xfe")
        out = ok(p, "Battle.net's list inside Wine's folder", "-Answer", "y")
        assert "Battle.net's list" in out, out
    with r.case("Battle.net's list names another drive letter"):
        if not WINDOWS:   # ... and on another drive letter, which Wine keeps as a link
            p = r.pc(rules)
            p.game("mnt/second disk/Spiele/World of Warcraft/_forever_", pid, digest, one)
            os.makedirs(p.at("home/.wine/drive_c"))
            os.makedirs(p.at("home/.wine/dosdevices"))
            os.symlink(p.at("mnt/second disk"), p.at("home/.wine/dosdevices/d:"))
            p.write("home/.wine/drive_c/ProgramData/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28D:\\Spiele\\World of Warcraft\x12\x02us\x18\x02 \xff\xfe")
            out = ok(p, "Battle.net's list names another drive letter", "-Answer", "y")
            assert "Battle.net's list" in out, out
    with r.case("capital and small letters"):
        # capital and small letters: the game inside Wine does not care how a folder is written, Linux does
        p = r.pc(rules)
        small = "home/.wine/drive_c/program files (x86)/world of warcraft/_forever_"
        p.game(small, pid, digest, one, parts=("wtf", "account", "savedvariables", "jartinslevelingguide.lua"))
        log = combat_log.Log(); log.zone(2970); log.fight()
        p.write(small + "/logs/wowcombatlog-123026_190000.txt", log.text())
        code, out, reqs = p.run("-Answer", "yy")
        got = answers(reqs)
        assert code == 0 and got[:1] == one and len(got) == 2, "small letters everywhere: %d, %d requests\n%s" % (code, len(got), out)
        combat_log.same(r.reader, got[1:], log)
    # a game that is running is not looked for on Linux: the program that runs there is Wine's own
    odd = "srv/My Things/WoW [new] & 'old'/_forever_"
    with r.case("a game that is running is not looked for"):
        p = r.pc(rules)
        p.game(odd, pid, digest, one)
        p.write("running.txt", "/%s/Wow.exe\n" % odd)
        code, out, reqs = p.run("-Answer", "y")
        assert code == 2 and not reqs and "Could not find the game folder" in out, "a running game on Linux: %d %s" % (code, out)
    with r.case("asking for the folder"):
        check_asking(r, rules, odd, "Where is World of Warcraft on this computer?", "drive_c")
    with r.case("a system that cannot start anything at sign-in"):
        check_not_possible(r, rules)
    with r.case("other letters in folder names"):
        check_letters(r, rules)
    with r.case("a security setting that holds scripts back"):
        p = r.pc(rules)
        held_back(p, "A security setting on this computer holds scripts back")


class Result:
    def __init__(self, text, sent=(), combat=()):
        self.text, self.sent, self.combat = text, list(sent), list(combat)

    def __str__(self):
        return self.text


def check(blob=None, reader=None, only=None, say=None, rules=None):
    """Runs the tests and gives a Result: .text says what was run, .sent is the data codes as the form got them,
    .combat a record of combat numbers as the form got it.

    blob: "install digest time quests code code ..."; without it the codes are made up (harness.made_up_blob).
    reader: what reads a record of combat numbers back (tests/combat_reader.py unless another is given).
    only: the parts to run (PARTS), all of them when nothing is named.
    rules: the systems whose rules are played ("Windows", "Mac", "Linux"), all this computer can play when none is named."""
    say = say or (lambda text: None)
    only = list(only or PARTS)
    assert not [o for o in only if o not in PARTS], "the parts are: " + ", ".join(PARTS)
    play = [x for x in RULES if rules is None or x in rules]
    assert play, "this computer cannot play the rules of %s (it can: %s)" % (rules, ", ".join(RULES))
    done = []
    if "files" in only:
        done.append("files: version %s, plain ASCII, line ends as each system needs them" % check_files())
    only = [o for o in only if o != "files"]
    if not only:
        return Result("uploader: " + "; ".join(done))
    if not powershell():
        return Result("uploader: %s. THE RUNS WERE SKIPPED: no PowerShell here (%s)" % ("; ".join(done) or "nothing checked",
                                                                                         os.environ.get("JLG_POWERSHELL") or ("powershell.exe" if WINDOWS else "pwsh")))
    which = "%s %s on %s" % (("Windows PowerShell" if not core() else "PowerShell"), edition()[1], REAL)
    check_reads()
    tmp = scratch(avoid=combat_log.SECRET + PRIVATE)
    server, url = serve()
    r = Round(tmp, url, blob or made_up_blob(), reader or combat_reader)
    go = r.go
    go.say = say

    def after():
        """In a run that goes on after a failure: what the failed stretch left is ended and emptied, so that the
        next one begins as if nothing had been before it."""
        Form.hold.set()
        left = end_all(tmp)
        Form.seen[:] = []
        if left:
            say("  ended, because the failed stretch left it running:\n    " + "\n    ".join(left))
    go.after = after

    def part(name, what, f, *args):
        if name not in only:
            return None
        began, before = time.time(), len(go.bad)
        go.where = "the part \"%s\" (%s), with %s" % (name, what, which)
        try:
            got = f(*args)
        except AssertionError as e:   # said once more with where it was: the part, the system, the PowerShell
            if not go.on:
                raise AssertionError("FAILED in the part \"%s\" (%s), with %s:\n%s" % (name, what, which, e))
            go.keep("", e)
        except Exception as e:
            if not go.on:
                raise
            go.keep("", e)
        finally:
            go.where = ""
        if len(go.bad) > before:   # (only in a run that goes on)
            say("  %s: FAILED, %d failure(s) in %d s" % (what, len(go.bad) - before, time.time() - began))
            return None
        say("  %s: passed in %d s" % (what, time.time() - began))
        done.append(what + (" (%s)" % got if got else ""))
        return got

    try:
        if not WINDOWS:   # what every check that nothing still runs rests on
            go.where = "what comes before the parts, with %s" % which
            with r.case("the system's list of what runs"):
                harness.check_listing()
            go.where = ""
        for x in play:
            part("sending", "sending by hand, %s" % x, check_sending, r, x)
        if "Windows" in play:
            part("finding", "the game found and automatic sending mended, Windows", check_finding, r)
            part("systems", "-System refused without a made-up computer", check_switch, r)
            part("systems", "a test's run that does not name its own notes and Startup folder is held back", check_own_places, r)
            part("systems", "other letters in folder names, Windows", check_letters, r, "Windows")
        for x in play:
            part("combat", "combat numbers, %s" % x, check_combat, r, x)
        for x in play:
            part("places", "the places where a creature that walks around was seen, %s" % x, check_places, r, x)
        if "Mac" in play:
            part("systems", "a Mac's folders, questions and notes", check_mac, r)
        if "Linux" in play:
            part("systems", "Linux' folders, questions and notes", check_linux, r)
        if not WINDOWS:
            part("systems", "-System refused without a made-up computer", check_switch, r)
        for x in play:
            if x != "Windows":
                part("auto", "automatic sending, %s, with stand-ins for the system's own tools" % x, check_auto, r, x)
        part("names", "the list of the start files by their old names", check_old_prints)
        for x in play:
            part("names", "the start files by their old names, %s" % x, check_names, r, x)
        if "Windows" in play:
            part("background", "the file of the part that stays", check_watch_file, r)
            part("background", "the part that stays", check_background, r)
        left = end_all(tmp)
        if go.bad:   # (only in a run that goes on after a failure)
            if left:
                say("  %d PowerShell(s) of the tests were still running at the end (they were ended):\n    %s" % (len(left), "\n    ".join(left)))
            raise go.failed("the uploader's tests with %s, on %d made-up computers" % (which, r.count), passed=done)
        assert not left, "%d PowerShell(s) of the tests were still running at the end (they were ended):\n%s" % (len(left), "\n".join(left))
        if harness.LATE:   # no fault by itself: the part that stays was ended by force, and had just started a run
            say("  note: started while the part that stays was being ended, and ended too:\n    " + "\n    ".join(harness.LATE))
        return Result("uploader tests passed with %s, on %d made-up computers: %s" % (which, r.count, "; ".join(done)), r.sent, r.combat)
    finally:
        end_all(tmp)
        server.shutdown()
        server.server_close()
        shutil.rmtree(tmp, ignore_errors=True)
