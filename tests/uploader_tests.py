"""The tests of the uploader. The real script is run against made-up computers (tests/harness.py) and a web server
on this computer that plays the form. Nothing reaches the internet, and nothing of this computer's own game is read.

    python tests/run.py                     everything this computer and its PowerShell can run
    python tests/run.py sending combat      only these parts

The parts: files, sending (tests 1 to 9), finding (10 to 18), combat (19 to 24), background (25 to 34 and the file
the part that stays writes), systems (a Mac and Linux: where the game and the notes are, what is asked, what is not
offered). Windows' own rules need Windows; a Mac's and Linux' rules are run on every system, on made-up computers.
"""
import datetime, io, os, re, shutil, socket, subprocess, threading, time, urllib.parse, zipfile

import combat_log, combat_reader, harness
from harness import (FIELD, PRIVATE, REAL, RULES, SRC, WINDOWS, Form, MadeUpPC, answers, check_request, check_runs, core, edition, end_all,
                     env, made_up_blob, powershell, ps_command, ps_file, saved_file, scratch, serve, started_here, tool_copy)

PARTS = ("files", "sending", "finding", "combat", "background", "systems")
MARK = combat_reader.MARK
# the game folder on a made-up computer, and a second one
GAME = {"Windows": "drives/D/Games/World of Warcraft/_forever_", "Mac": "Applications/World of Warcraft/_forever_",
        "Linux": "home/.wine/drive_c/Program Files (x86)/World of Warcraft/_forever_"}
SECOND = {"Windows": "drives/C/World of Warcraft/_forever_", "Mac": "Users/Shared/World of Warcraft/_forever_",
          "Linux": "home/Games/wow/drive_c/World of Warcraft/_forever_"}
# ... and the one the program itself lies in, three folders down
AROUND = {"Windows": "drives/C/Program Files (x86)/World of Warcraft/_forever_", "Mac": GAME["Mac"], "Linux": GAME["Linux"]}
LATER = {"Mac": "Sending by itself is not there yet on a Mac: it comes with a later version of this program.",
         "Linux": "Sending by itself is not there yet on Linux: it comes with a later version of this program."}
START_FILES = ("Send my data.command", "Send my data.sh")
PATIENCE = 300  # seconds: how long a check of the part that stays waits for something to happen (it goes on at once when it has)
LONGEST = 900   # seconds: the longest such a check waits for a send that has begun
TRIES = 5       # how often a check is played again when this computer, and not the program, was too slow for it
# what a player gets: the files of a release's zip
PLAYER_FILES = ("Send my data.cmd", "Automatic sending on or off.cmd") + START_FILES + ("upload.ps1", "README.txt", "LICENSE")


class Round:
    """One round of tests: a folder for its made-up computers, the form, and the codes to send."""
    def __init__(self, tmp, url, blob, reader):
        parts = blob.split()
        assert len(parts) >= 6, "no upload codes were given"
        self.pid, self.digest, self.quests, self.codes = parts[0], parts[1], parts[3], parts[4:]
        assert len(self.codes) >= 2 and all(c.startswith("JLG1." + self.pid + ".") for c in self.codes), "the codes look wrong"
        self.one, self.tmp, self.url, self.reader, self.count = self.codes[:1], tmp, url, reader, 0
        self.sent, self.combat = [], []   # what the form got: the data codes of test 2, a record of combat numbers of test 19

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


def function_text(name):
    """One function of upload.ps1, as it is written there."""
    text = io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii", newline="").read().replace("\r\n", "\n")
    at = re.search(r"\nfunction %s[ (]" % re.escape(name), text).start() + 1
    return text[at:text.index("\n}\n", at) + 2]


def check_files():
    """What the files themselves have to be, before anything is run."""
    for name in ("upload.ps1", "Send my data.cmd", "Automatic sending on or off.cmd", "README.txt"):
        data = raw(name)
        assert all(b < 128 for b in data), "%s is not plain ASCII (Windows PowerShell reads other bytes wrongly)" % name
        assert b"\n" not in data.replace(b"\r\n", b""), "%s needs CRLF line ends" % name
    start = raw(START_FILES[0])
    assert start == raw(START_FILES[1]), "the two start files for a Mac and for Linux are not the same file"
    assert all(b < 128 for b in start) and b"\r" not in start, "a start file for a Mac and Linux is not plain ASCII with Unix line ends"
    assert start.startswith(b"#!/bin/sh\n"), "a start file has to begin with #!/bin/sh"
    sums = dict(re.findall(r"(?m)^SUM_(\w+)=([0-9a-f]{64})$", start.decode("ascii")))
    assert sorted(sums) == ["linux_arm64", "linux_x64", "osx_arm64", "osx_x64"] and len(set(sums.values())) == 4, "the four fingerprints: %s" % sorted(sums)
    # the address the shipped script posts to: both lines empty, or a form's own "formResponse" address and its field
    shipped = raw("upload.ps1").decode("ascii")
    form = re.search(r"(?m)^\$FormUrl = '([^']*)'", shipped).group(1)
    field = re.search(r"(?m)^\$FormField = '([^']*)'", shipped).group(1)
    assert (form == "" and field == "") or (
        re.fullmatch(r"https://docs\.google\.com/forms/d/e/[A-Za-z0-9_-]{40,}/formResponse", form) and re.fullmatch(r"entry\.\d+", field)), \
        "upload.ps1's address lines look wrong: %r %r" % (form, field)
    version = re.search(r"(?m)^\$Version = '(\d+\.\d+\.\d+)'", shipped).group(1)
    first = raw("README.txt").decode("ascii").splitlines()[0]
    assert first.strip().endswith("version " + version), "README.txt and upload.ps1 should name the same version: %r, %s" % (first, version)
    # a Mac and Linux start a file only when it is marked as a program: the mark is in git, and a zip made by git keeps it
    if os.path.exists(os.path.join(SRC, ".git")) and shutil.which("git"):
        listed = subprocess.run(["git", "-C", SRC, "ls-files", "-s", "--"] + list(START_FILES), capture_output=True, text=True).stdout.splitlines()
        if listed:
            assert len(listed) == 2 and all(l.startswith("100755 ") for l in listed), "a start file is not marked as a program in git: %s" % listed
        # ... and a zip that git makes of the last commit keeps the mark, and every file's line ends, whatever this
        # computer's git is set to do with line ends (not looked at while the start files are in no commit yet)
        made = subprocess.run(["git", "-C", SRC, "archive", "--format=zip", "HEAD", "--"] + list(PLAYER_FILES), capture_output=True)
        if made.returncode == 0:
            with zipfile.ZipFile(io.BytesIO(made.stdout)) as z:
                assert sorted(z.namelist()) == sorted(PLAYER_FILES), "a zip of the last commit holds %s" % z.namelist()
                for info in z.infolist():
                    data, unix = z.read(info), info.filename in START_FILES
                    if unix:
                        assert b"\r" not in data, "in a zip made by git, %s has lost its Unix line ends" % info.filename
                        assert info.create_system == 3 and (info.external_attr >> 16) & 0o111 == 0o111, \
                            "in a zip made by git, %s is not marked as a program" % info.filename
                    elif info.filename != "LICENSE":
                        assert b"\n" not in data.replace(b"\r\n", b""), "in a zip made by git, %s has lost its Windows line ends" % info.filename
    if not WINDOWS:
        assert all(os.access(os.path.join(SRC, n), os.X_OK) for n in START_FILES), "a start file is not marked as a program here"
    # the part that stays: the new text goes over the old one, and only then the file is cut to its length
    write = function_text("Write-Watch")
    assert 0 < write.index(".Write(") < write.index(".SetLength(") and "SetLength(0)" not in write, "Write-Watch empties its file before it writes"
    return version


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
        assert os.path.normcase(target) == os.path.normcase(os.path.join(p.tool, "Send my data.cmd")) and arguments == "-Auto" and style == "7", \
            "the Startup shortcut is wrong: %r" % ((target, arguments, style),)
    else:   # there sending by itself is not offered: one sentence says so, nothing is kept about it, nothing is made for it
        assert "auto" not in mem and LATER[rules] in out and out.count("by itself") == 1, "a Mac or Linux was offered automatic sending: %s\n%s" % (mem, out)
        assert not os.path.exists(p.startup) and not os.path.exists(p.state + ".watch"), "something was made for automatic sending"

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

    if windows:
        # 8. switching the automatic sending off takes the shortcut away
        code, out, reqs = run("-Setup", "-Answer", "n")
        assert code == 0 and not reqs and not os.path.exists(p.lnk) and p.remembered().get("auto") == "0", "setup off: %d %s" % (code, out)
        code, out, reqs = run("-Setup", "-Answer", "y")
        assert code == 0 and os.path.exists(p.lnk) and p.remembered().get("auto") == "1", "setup on: %d %s" % (code, out)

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
    mine = os.path.join(p.tool, "Send my data.cmd")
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
    p.write("drives/C/Users/someone/Desktop/JartinsLevelingGuide-Uploader/Send my data.cmd:Zone.Identifier", "[ZoneTransfer]\r\nZoneId=3\r\n")
    out = ok(p, "a shortcut that is gone", expect=[])
    assert "tick Unblock" in out, "nothing was said about the mark Windows puts on downloaded files:\n" + out
    assert "was gone. Repaired" in out and p.shortcut(), "the missing shortcut was not made again:\n" + out
    second = tool_copy(SRC, p.at("drives/D/Uploader two"))
    out = ok(p, "a shortcut that leads to another copy", expect=[], tool=second)
    assert "another copy" in out and os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(second, "Send my data.cmd")), out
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
        shutil.copy(mine if os.path.exists(mine) else os.path.join(SRC, "Send my data.cmd"), p.at("inside the zip"))
        code, out, reqs = p.run(launcher=True, tool=p.at("inside the zip"))
        assert code == 2 and not reqs and "Extract All" in out and "Press any key" in out, "the launcher alone: %d %s" % (code, out)
    held_back(p, "does not let this program work on this PC")


def held_back(p, words):
    """A computer that lets scripts do next to nothing: the program says so and how to hand the data over by hand."""
    where = "-State '%s' -StartupDir '%s'" % (p.state.replace("'", "''"), p.startup.replace("'", "''")) if p.windows else "-System " + p.rules
    out = ps_command("$ExecutionContext.SessionState.LanguageMode = 'ConstrainedLanguage'; & '%s' -Look '%s' %s"
                     % (os.path.join(p.tool, "upload.ps1").replace("'", "''"), p.top.replace("'", "''"), where))
    assert words in out and "Nothing was sent" in out and "/jlg export" in out, "a computer that holds scripts back:\n" + out


def no_secrets(where, text, words=None):
    for w in words or combat_log.SECRET:
        assert w not in text, "%s holds %r" % (where, w)


def check_combat(r, rules):
    """Numbers from the combat log, only with a yes of their own, right to the last figure, without a name (tests 19 to 24)."""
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
    if not windows:   # how to change the answer is said without a word about Windows' own file for it
        assert "-Setup" in out and "README.txt" in out, out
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
    out, sent = run(p, "taken back", "-Setup", "-Answer", "nn" if windows else "n")   # (a Mac and Linux are asked about the numbers only)
    assert not sent and p.remembered().get("combat") == "0" and "combat.todo.0001" not in p.remembered(), "the yes was not taken back: %s" % p.remembered()
    out, sent = run(p, "given again", "-Setup", "-Answer", "ny" if windows else "y")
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


def check_background(r):
    """Windows: with automatic sending on, one process stays, watches the saved file and sends when the game wrote it
    (tests 25 to 34).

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
        assert os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(p.tool, "Send my data.cmd"))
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

        # 34. the program on a network folder (this PC's own, by its network name, where Windows allows that)
        p = pc(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
        p.save(digest)
        far = "\\\\localhost\\%s$%s" % (p.tool[0], p.tool[2:])
        if not os.path.exists(os.path.join(far, "upload.ps1")):
            return "a network folder was NOT tested (Windows shows none here)"
        p.make_shortcut(os.path.join(far, "Send my data.cmd"))
        code, out, reqs = p.run("-Auto", launcher=True, tool=far)   # at sign-in, never asked anything: it works from there as before
        assert code == 0 and out.strip() == "" and stays(p), "automatic from a network folder: %d %r" % (code, out)
        idle()
        p.run("-Setup", "-Answer", "nn")
        assert not stays(p)
        p.remember(consent="1", auto="1", **{"sent__" + pid: "%s 1" % digest})
        p.make_shortcut(os.path.join(far, "Send my data.cmd"))
        code, out, reqs = p.run("-Answer", "n", tool=far)
        assert code == 0 and "lies on a network folder" in out and "better copy the folder onto this PC" in out and not os.path.exists(p.at("state/Uploader")), out
        code, out, reqs = p.run(tool=far)
        assert "Keep a copy" not in out and "only while the network folder" in out, "asked again after a no:\n" + out
        idle()
        code, out, reqs = p.run("-Setup", "-Answer", "yyn", tool=far)
        local = p.at("state/Uploader")
        assert "Copied" in out and os.path.normcase(p.shortcut()) == os.path.normcase(os.path.join(local, "Send my data.cmd")), "%s\n%s" % (p.shortcut(), out)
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
        return "a network folder too"
    finally:
        for p in pcs:   # nothing that a test started stays
            end_all(p.top)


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
    whole = "version=1.3.0`r`ndir=X`r`npid=4242`r`nsays=new`r`nsince=5`r`n"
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
$Version = '1.3.0'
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
    start = "version=1.3.0\r\ndir=%s\r\npid=%s\r\n" % (d, got[0][4:])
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


def check_no_automatic(r, rules):
    """A Mac and Linux: sending by itself is not offered, and nothing of it can be reached."""
    pid, digest, one = r.pid, r.digest, r.one
    p = r.pc(rules)
    p.game(GAME[rules], pid, digest, one)
    p.remember(consent="1")
    before = listing(p.top)
    for args in (["-Auto"], ["-Watch"], ["-Watched"], ["-Auto", "-Watched"], ["-Watch", "-Pace", "1,1,2,6,3"]):
        code, out, reqs = p.run(*args)
        assert code == 2 and not reqs and out.strip() == LATER[rules], "%s on %s: %d %r" % (args, rules, code, out)
        assert listing(p.top) == before, "%s left something behind" % args
    assert not started_here(p.top), "something still runs"
    # asked what may be sent by itself: one sentence about sending by itself, then the numbers and nothing else
    code, out, reqs = p.run("-Setup", "-Answer", "y")
    mem = p.remembered()
    assert code == 0 and not reqs and LATER[rules] in out and mem.get("combat") == "1" and "auto" not in mem, "-Setup: %d %s\n%s" % (code, mem, out)
    assert not os.path.exists(p.startup) and not os.path.exists(p.state + ".watch"), "something was made for automatic sending"
    # notes that say automatic sending is on (nothing on a Mac or Linux writes that) start nothing and mend nothing
    p.remember(consent="1", auto="1", watched="1", **{"sent__" + pid: "%s 1" % digest})
    code, out, reqs = p.run("-Pace", "1,1,2,6,3")
    assert code == 0 and not reqs and "nothing new" in out and LATER[rules] in out, "by hand: %d %s" % (code, out)
    assert not started_here(p.top) and not os.path.exists(p.startup) and not os.path.exists(p.state + ".watch"), "automatic sending was started"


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


def check_mac(r):
    """A Mac's rules: where the game is looked for, what is asked, where the notes go."""
    rules, pid, digest, one, ok = "Mac", r.pid, r.digest, r.one, r.ok
    # the Applications folder
    p = r.pc(rules)
    p.game(GAME[rules], pid, digest, one)
    out = ok(p, "the Applications folder", "-Answer", "y")
    assert "a usual place" in out and p.at(GAME[rules]) in out, "the window does not say what was found where:\n" + out
    assert os.path.isfile(p.at("home/Library/Application Support/JartinsLevelingGuide/uploader.txt")), "the notes are not in the Library"
    private_folder(p.at("home/Library/Application Support/JartinsLevelingGuide"))
    out = ok(p, "a second run", expect=[])
    assert "Last time data was sent from this Mac" in out, out
    # the other usual places, one at a time: the player's own Applications and Games, the shared folder, other disks
    for place in ("home/Applications/World of Warcraft/_forever_", "home/Games/World of Warcraft/_forever_", "Users/Shared/World of Warcraft/_forever_",
                  "Volumes/Games Disk/World of Warcraft/_forever_", "Volumes/Games Disk/Games/World of Warcraft/_forever_",
                  "Volumes/Other/Applications/World of Warcraft/_forever_", "Volumes/Other/Blizzard/World of Warcraft/_forever_", "Applications/World of Warcraft"):
        p = r.pc(rules)
        p.game(place, pid, digest, one)
        out = ok(p, place, "-Answer", "y")
        assert "a usual place" in out and p.at(place) in out, out
    odd = "Volumes/Other Disk/My Things/WoW [new] & 'old'/_forever_"   # a place nobody could guess, with letters that trip scripts
    # Battle.net's list of its games
    p = r.pc(rules)
    p.game(odd, pid, digest, one)
    p.write("Users/Shared/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28/%s\x12\x02us\x18\x02 \xff\xfe" % os.path.dirname(odd).encode("ascii"))
    out = ok(p, "the folder named by Battle.net's list", "-Answer", "y")
    assert "Battle.net's list" in out, out
    # a game that is running: it will not always be running, so its folder is remembered
    p = r.pc(rules)
    p.game(odd, pid, digest, one)
    p.write("running.txt", "/%s/World of Warcraft Forever.app/Contents/MacOS/World of Warcraft\n" % odd)
    out = ok(p, "the game that is running", "-Answer", "y")
    assert "the game that is running" in out, out
    os.remove(p.at("running.txt"))
    p.game(odd, pid, "121212", one)
    ok(p, "the running game's folder at the next run")
    if not WINDOWS:   # the Mac's own disk has a name among the other disks too (a link to the top): its game is found once
        p = r.pc(rules)
        p.game(GAME[rules], pid, digest, one)
        os.makedirs(p.at("Volumes"))
        os.symlink(p.top, p.at("Volumes/Macintosh HD"))
        out = ok(p, "the Mac's own disk among the other disks", "-Answer", "y")
        assert out.count("Saved file of the guide") == 1 and "again" not in out, out
    check_asking(r, rules, odd, "Where is World of Warcraft on this Mac?", "Finder")
    check_no_automatic(r, rules)
    check_letters(r, rules)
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
    p = r.pc(rules)
    p.game(GAME[rules], pid, digest, one)
    p.more["XDG_DATA_HOME"] = p.at("home/my data")
    ok(p, "XDG_DATA_HOME is set", "-Answer", "y")
    assert os.path.isfile(p.at("home/my data/JartinsLevelingGuide/uploader.txt")) and not os.path.exists(p.at("home/.local/share/JartinsLevelingGuide")), "the notes did not go where XDG_DATA_HOME says"
    private_folder(p.at("home/my data/JartinsLevelingGuide"))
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
    if not WINDOWS:   # Steam's folder is often a link to its other place: the game there is found once
        p = r.pc(rules)
        p.game(places[3][1], pid, digest, one)
        os.makedirs(p.at("home/.steam"))
        os.symlink(p.at("home/.local/share/Steam"), p.at("home/.steam/steam"))
        os.symlink(p.at("home/.local/share/Steam"), p.at("home/.steam/root"))
        out = ok(p, "Steam's folder under three names", "-Answer", "y")
        assert out.count("Saved file of the guide") == 1 and "again" not in out, out
    # the folder WINEPREFIX names
    p = r.pc(rules)
    p.game("home/somewhere else/my prefix/drive_c/Program Files/World of Warcraft/_forever_", pid, digest, one)
    code, out, reqs = p.run("-Answer", "y")
    assert code == 2 and not reqs and "Could not find the game folder" in out, "a game in a place nobody names: %d %s" % (code, out)
    p.more["WINEPREFIX"] = p.at("home/somewhere else/my prefix")
    ok(p, "the folder WINEPREFIX names", "-Answer", "y")
    # Battle.net's list inside Wine's folder names the game's folder as Windows would
    p = r.pc(rules)
    p.game("home/.wine/drive_c/My Things/Blizz/World of Warcraft/_forever_", pid, digest, one)
    p.write("home/.wine/drive_c/ProgramData/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28C:/My Things/Blizz/World of Warcraft\x12\x02us\x18\x02 \xff\xfe")
    out = ok(p, "Battle.net's list inside Wine's folder", "-Answer", "y")
    assert "Battle.net's list" in out, out
    if not WINDOWS:   # ... and on another drive letter, which Wine keeps as a link
        p = r.pc(rules)
        p.game("mnt/second disk/Spiele/World of Warcraft/_forever_", pid, digest, one)
        os.makedirs(p.at("home/.wine/drive_c"))
        os.makedirs(p.at("home/.wine/dosdevices"))
        os.symlink(p.at("mnt/second disk"), p.at("home/.wine/dosdevices/d:"))
        p.write("home/.wine/drive_c/ProgramData/Battle.net/Agent/product.db", b"\x0a\x15\x0a\x03wow\x1a\x62\x0a\x28D:\\Spiele\\World of Warcraft\x12\x02us\x18\x02 \xff\xfe")
        out = ok(p, "Battle.net's list names another drive letter", "-Answer", "y")
        assert "Battle.net's list" in out, out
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
    p = r.pc(rules)
    p.game(odd, pid, digest, one)
    p.write("running.txt", "/%s/Wow.exe\n" % odd)
    code, out, reqs = p.run("-Answer", "y")
    assert code == 2 and not reqs and "Could not find the game folder" in out, "a running game on Linux: %d %s" % (code, out)
    check_asking(r, rules, odd, "Where is World of Warcraft on this computer?", "drive_c")
    check_no_automatic(r, rules)
    check_letters(r, rules)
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

    def part(name, what, f, *args):
        if name not in only:
            return None
        began = time.time()
        got = f(*args)
        say("  %s: passed in %d s" % (what, time.time() - began))
        done.append(what + (" (%s)" % got if got else ""))
        return got

    try:
        for x in play:
            part("sending", "sending by hand, %s" % x, check_sending, r, x)
        if "Windows" in play:
            part("finding", "the game found and automatic sending mended, Windows", check_finding, r)
            part("systems", "-System refused without a made-up computer", check_switch, r)
            part("systems", "other letters in folder names, Windows", check_letters, r, "Windows")
        for x in play:
            part("combat", "combat numbers, %s" % x, check_combat, r, x)
        if "Mac" in play:
            part("systems", "a Mac's folders, questions and notes", check_mac, r)
        if "Linux" in play:
            part("systems", "Linux' folders, questions and notes", check_linux, r)
        if not WINDOWS:
            part("systems", "-System refused without a made-up computer", check_switch, r)
        if "Windows" in play:
            part("background", "the file of the part that stays", check_watch_file, r)
            part("background", "the part that stays", check_background, r)
        left = end_all(tmp)
        assert not left, "%d PowerShell(s) of the tests were still running at the end (they were ended):\n%s" % (len(left), "\n".join(left))
        if harness.LATE:   # no fault by itself: the part that stays was ended by force, and had just started a run
            say("  note: started while the part that stays was being ended, and ended too:\n    " + "\n    ".join(harness.LATE))
        return Result("uploader tests passed with %s, on %d made-up computers: %s" % (which, r.count, "; ".join(done)), r.sent, r.combat)
    finally:
        end_all(tmp)
        server.shutdown()
        server.server_close()
        shutil.rmtree(tmp, ignore_errors=True)
