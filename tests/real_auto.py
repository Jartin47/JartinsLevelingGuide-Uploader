"""Automatic sending on a Mac and on Linux, for real: the system's own launchd or systemd is asked to start the part
that stays, and does.

    python3 tests/run.py real-auto

This is for GitHub's machines, and it refuses to run anywhere else. Unlike every other test here it does not stay
inside a made-up computer: it sets automatic sending up for the user who runs it, in that user's own folder, just as
the program does for a player (one file in Library/LaunchAgents on a Mac, one in .config/systemd/user on Linux), and
takes it away again. On a machine that is thrown away after the run that harms nobody; on somebody's own computer
it is not a test's business.

Still nothing reaches the internet: the form is a web server on this machine, the copy of the script that is run
has its own address blanked, and the game is a made-up folder beside the program.

What is real here: the program, PowerShell 7, /bin/sh, launchctl and launchd or systemctl and systemd, the file the
system reads, the hold on a file that keeps a second part from staying, the program asking the system to start it
anew or to forget it from inside what the system started.
What is not: a player signing in. On Linux the user's own systemd is started anew (JLG_REAL_SIGNIN=1, which needs
the machine's administrator, so only the workflow sets it), and that starts what is switched on as a sign-in does. A
Mac cannot be signed out of and into from a test: there launchd is asked to load the file and to start what it
says, which is what it does with every file in Library/LaunchAgents at sign-in, but the sign-in itself is not
played. Nor is the real game there, or a Mac's own asking about folders it protects.

Every step says when it is done, so that the output shows how far a run came; a step that fails says which system,
which step, what the program wrote and what the system has to say about it.
"""
import io, os, re, shutil, subprocess, sys, time

import harness, stand_ins
from harness import FIELD, Form, answers, made_up_blob, powershell, saved_file, serve, tool_copy

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
MAC = sys.platform == "darwin"
SYSTEM = "a Mac (launchd)" if MAC else "Linux (systemd)"
NAME = stand_ins.LABEL if MAC else stand_ins.UNIT
START = "Mac - Send my data.command" if MAC else "Linux - Send my data.sh"
PACE = "1,1,2,6,3"      # the program's own times, shortened, as in the other checks of the part that stays
PATIENCE = 300
ODD = "My Things & 'more' (x) \u00dcb"   # in the program's folder name: what trips a careless file


def sh(*words, **kw):
    """Runs a program of the system and gives its exit status and what it wrote."""
    try:
        r = subprocess.run(list(words), capture_output=True, encoding="utf-8", errors="replace", timeout=kw.pop("timeout", 120), stdin=subprocess.DEVNULL, **kw)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def read(path):
    try:
        return io.open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def alive(n):
    return bool(n) and stand_ins.alive(n)


class Real:
    """This machine's own user, with one program folder at a time."""
    def __init__(self, url, blob):
        parts = blob.split()
        self.url, self.pid, self.digest, self.one = url, parts[0], parts[1], parts[4:5]
        self.home = os.path.realpath(os.path.expanduser("~"))
        self.uid = str(os.getuid())
        mark = "jlg-real-auto-%d" % os.getpid()
        # not in a temporary folder: the program sets nothing up from there. On a Mac the notes go where a player's go.
        self.top = os.path.join(self.home, mark)
        self.library = os.path.join(self.home, "Library", "Application Support", mark) if MAC else self.top
        self.downloads = os.path.join(self.home, "Downloads", mark)
        self.state = os.path.join(self.library, "notes", "uploader.txt")
        self.runs = os.path.join(self.library, "notes", "uploader-runs.txt")
        self.copy = os.path.join(self.library, "notes", "Uploader")
        # (the program is started without XDG_CONFIG_HOME, as every test starts it: so the file goes into .config)
        self.entry = os.path.join(self.home, "Library", "LaunchAgents", NAME + ".plist") if MAC else os.path.join(self.home, ".config", "systemd", "user", NAME)
        self.link = os.path.join(os.path.dirname(self.entry), "default.target.wants", NAME)
        self.step = "before the first step"
        self.last = ""     # what the program wrote in its last run
        self.tool = self.place(os.path.join(self.top, ODD, "World of Warcraft"))
        self.game = os.path.join(self.top, ODD, "World of Warcraft", "_forever_")

    def place(self, wow):
        """A copy of the program in the World of Warcraft folder: so it finds the game beside it, and nowhere else."""
        return tool_copy(SRC, os.path.join(wow, "JartinsLevelingGuide-Uploader"))

    def save(self, digest, game=None):
        d = os.path.join(game or self.game, "WTF", "Account", "SECRETACCT", "SavedVariables")
        os.makedirs(d, exist_ok=True)
        io.open(os.path.join(d, "JartinsLevelingGuide.lua"), "w", encoding="utf-8", newline="").write(saved_file(self.pid, digest, self.one))

    def remember(self, **kw):
        os.makedirs(os.path.dirname(self.state), exist_ok=True)
        io.open(self.state, "w", encoding="utf-8", newline="").write("".join("%s=%s\r\n" % (k.replace("__", "."), v) for k, v in kw.items()))

    def remembered(self):
        return dict(l.split("=", 1) for l in read(self.state).splitlines() if "=" in l)

    def env(self, **more):
        e = harness.env(**more)   # the start file looks for "pwsh" itself: it finds the one these tests use
        e["PATH"] = os.path.dirname(powershell()) + os.pathsep + e.get("PATH", "")
        return e

    def command(self, *args, tool=None):
        """As a player starts it: the start file. (What a test has to give goes along: the form on this machine, the
        notes' own place, the shortened times.)"""
        return ["/bin/sh", os.path.join(tool or self.tool, START)] + list(args) + [
            "-Endpoint", self.url, "-Field", FIELD, "-State", self.state, "-Pace", PACE, "-Wait", "0"]

    def run(self, *args, tool=None, keep=False, **env):
        if not keep:
            Form.seen[:] = []
        r = subprocess.run(self.command(*args, tool=tool), capture_output=True, encoding="utf-8", errors="replace", timeout=900,
                           stdin=subprocess.DEVNULL, env=self.env(**env), cwd=self.home)
        self.last = (r.stdout or "") + (r.stderr or "")
        return r.returncode, self.last

    # ---- the part that stays, and what the system says about it
    def watch(self):
        w = {}
        for line in read(self.state + ".watch").splitlines():
            k, eq, v = line.partition("=")
            if eq and k not in w:
                w[k] = v.strip()
        return w if alive(w.get("pid")) else {}

    def stays(self):
        return self.watch().get("pid")

    def running(self):
        """What runs of this test's program: the system's list, a line each (the number, the command line). Every
        run of it is given this test's own notes (-State), and the part that stays is told of them by its file."""
        return [l for l in harness.listed() if "upload.ps1" in l and self.state in l]

    def system_pid(self):
        """The number of what the system itself has running under the name, or None."""
        if MAC:
            code, out = sh("launchctl", "print", "gui/%s/%s" % (self.uid, NAME))
            found = re.search(r"(?m)^\s*pid = (\d+)", out)
            return found.group(1) if code == 0 and found else None
        code, out = sh("systemctl", "--user", "show", "-p", "MainPID", "--value", NAME)
        return out.strip() if code == 0 and out.strip() not in ("", "0") else None

    def system_rests(self):
        """Whether the system itself has taken note that what it started has ended: launchd has nothing of it
        running, systemd has the unit as "inactive" or "failed". A process that is ended by force is gone at once,
        but the system that started it hears of that a moment later, and until then it still has it as running."""
        if MAC:
            return not self.system_pid()
        return sh("systemctl", "--user", "show", "-p", "ActiveState", "--value", NAME)[1].strip() in ("inactive", "failed")

    def system_knows(self):
        """Whether the system would start it at the next sign-in, as far as it can be asked."""
        if MAC:
            return sh("launchctl", "print", "gui/%s/%s" % (self.uid, NAME))[0] == 0
        return sh("systemctl", "--user", "is-enabled", NAME)[1].strip() == "enabled"

    def about(self):
        """Everything there is to read, for a step that failed."""
        if MAC:
            system = "launchctl print gui/%s/%s: %d\n%s" % ((self.uid, NAME) + sh("launchctl", "print", "gui/%s/%s" % (self.uid, NAME)))
        else:
            system = "systemctl --user status: %d\n%s\n  the system's notes about it:\n%s" % (
                sh("systemctl", "--user", "status", "--no-pager", "--full", NAME) + (sh("journalctl", "--user", "--no-pager", "-n", "40", "-u", NAME)[1],))
        running = harness.listed("ppid")
        return "\n".join([
            "  the program wrote, in its last run:\n%s" % (self.last.rstrip() or "(nothing)"),
            "  the file that starts it (%s): %s" % (self.entry, ("\n" + read(self.entry)) if os.path.exists(self.entry) else "not there"),
            "  the program's notes: %s" % self.remembered(),
            "  the file of the part that stays: %s" % (read(self.state + ".watch").strip().replace("\r\n", " | ") or "there is none"),
            "  the list of runs: %s" % (read(self.runs).strip().replace("\n", " || ") or "empty"),
            "  what runs of it (the number, its parent's, the command line): %s" % ([l for l in running if "upload.ps1" in l] or "nothing"),
            "  requests the form on this machine got: %d" % len(Form.seen),
            "  " + system])

    def fail(self, text):
        raise AssertionError("FAILED on %s, with %s %s, at step %s: %s\n%s" % ((SYSTEM,) + harness.edition() + (self.step, text, self.about())))

    def must(self, true, text):
        if not true:
            self.fail(text)

    def until(self, what, true, seconds=PATIENCE):
        began = time.time()
        while not true():
            if time.time() - began > seconds:
                self.fail("%s: not within %d s" % (what, seconds))
            time.sleep(0.3)

    def begin(self, n, text):
        self.step = "%d (%s)" % (n, text)

    def done(self, say, more=""):
        say("  real-auto, %s, step %s: done%s" % (SYSTEM, self.step, (". " + more) if more else ""))

    def sent(self):
        return self.remembered().get("sent." + self.pid, "").split(" ")[0]

    def gone(self, n, what):
        self.until(what + ": its process ends", lambda: not alive(n))
        self.until(what + ": everything it started ends", lambda: not self.running())
        self.until(what + ": the system has nothing of it running", lambda: not self.system_pid())

    def on(self, tool=None, answer="yn", **env):
        code, out = self.run("-Setup", "-Answer", answer, tool=tool, **env)
        self.must(code == 0 and "Automatic sending is on." in out and "It is running now, in the background." in out, "automatic sending was not switched on, or does not run: ended with %d" % code)
        self.until("the part that stays writes its file", self.stays)
        return self.stays()

    def off(self, tool=None):
        n = self.stays()
        code, out = self.run("-Setup", "-Answer", "nn", tool=tool)
        self.must(code == 0 and "Automatic sending is off, and nothing of it is running." in out, "automatic sending was not switched off: ended with %d" % code)
        self.gone(n, "switched off")
        self.nothing_left()

    def nothing_left(self):
        left = [f for f in (self.entry, self.link, self.copy, self.state + ".watch", self.state + ".watch.one", self.state + ".watch.end", self.state + ".probe")
                if os.path.lexists(f)]
        self.must(not left, "this is left of what was set up: %s" % left)
        for d in self.made:
            self.must(not os.path.exists(d), "a folder that was made for the file is left: " + d)
        self.until("the system forgets it, so that it would not start it at the next sign-in", lambda: not self.system_knows(), 60)


def check(say=print):
    assert os.name != "nt", "real-auto needs a Mac or Linux"
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return ("real-auto: NOT RUN. It is for GitHub's machines: it sets automatic sending up for the user who runs it, in that user's own folder, "
                "with the system's own launchd or systemd, and that is no test's business on somebody's own computer.")
    assert powershell(), "real-auto needs PowerShell 7 (pwsh), or one named by JLG_POWERSHELL"
    server, url = serve()
    r = Real(url, made_up_blob())
    version = re.search(r"(?m)^\$Version = '([\d.]+)'", io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii").read()).group(1)
    go = harness.GoOn(say, after=lambda: reset(r))
    go.where = "real-auto on %s, with %s %s" % ((SYSTEM,) + harness.edition())
    try:
        return steps(r, version, say, go)
    except AssertionError:
        raise
    except Exception as e:   # what no step expected is said like a step that failed: with the system, the step and what the program wrote
        r.fail("the test itself stopped: %s: %s" % (type(e).__name__, e))
    finally:
        clean_up(r, server)


def steps(r, version, say, go):
    """The steps. Step 1 is what all others stand on. After it they come in stretches that each begin with automatic
    sending switched off and leave it so: where the run goes on after a failure (JLG_TESTS_GO_ON=1, see
    harness.GoOn), a stretch that failed is cleaned up after (reset) and the next one is run all the same."""
    if True:
        # ---- 1. the machine as it is: nothing of this program is set up, and the system can be asked
        r.begin(1, "the machine as it is")
        try:   # what the checks that nothing of it still runs rest on
            harness.check_listing()
        except AssertionError as e:
            r.fail(str(e))
        r.must(not os.path.lexists(r.entry) and not os.path.lexists(r.link), "the file is there before anything was switched on")
        # the folders the program will have to make for its file, so that it can be seen that they go again
        r.made, d = [], os.path.dirname(r.entry)
        while not os.path.exists(d):
            r.made.append(d)
            d = os.path.dirname(d)
        asked = sh("launchctl", "print", "gui/" + r.uid) if MAC else sh("systemctl", "--user", "show-environment")
        r.must(asked[0] == 0, "the system's own tool does not answer for this user (%d): %s" % (asked[0], asked[1][-600:]))
        r.save(r.digest)
        r.remember(consent="1")
        r.done(say, "folders to be made for the file: %s" % (r.made or "none"))

    with go.case('steps 2 to 9 (switched on, what was there is sent, never a second one, a save, ended by force, a sign-in, another version, switched off)'):
        # ---- 2. switched on, as a player does it: the start file, a yes. The system starts the part that stays.
        r.begin(2, "switched on")
        first = r.on()
        r.must(os.path.isfile(r.entry), "the file is not there: " + r.entry)
        r.must(os.stat(r.entry).st_mode & 0o777 == 0o600 and os.stat(r.entry).st_uid == os.getuid(),
               "the file is not the user's own with mode 600: mode %o, owner %d, this user %d" % (os.stat(r.entry).st_mode & 0o777, os.stat(r.entry).st_uid, os.getuid()))
        r.must(MAC or os.path.islink(r.link), "the user service is not switched on: systemctl made no link in default.target.wants")
        if MAC:
            lint = sh("plutil", "-lint", r.entry)
            r.must(lint[0] == 0, "the Mac's own check of the file (plutil -lint) says: " + lint[1])
        r.until("the system has it running under its name", lambda: r.system_pid() == first)
        r.must(r.system_knows(), "the system does not know the file, and would not start it at the next sign-in")
        w = r.watch()
        r.must(w.get("version") == version and os.path.realpath(w.get("dir", "")) == os.path.realpath(r.tool), "what stays is not this program: %s" % w)
        mode = os.stat(os.path.dirname(r.state)).st_mode & 0o777
        r.must(mode == 0o700, "the folder with the notes can be read by others: %o" % mode)
        r.done(say, "the system started it (process %s)" % first)

        # ---- 3. what the saved file had is sent, by the part the system started
        r.begin(3, "what was there is sent")
        r.until("the send", lambda: r.sent() == r.digest and len(Form.seen) == 1)
        r.must(answers(Form.seen) == r.one, "something else was sent")
        harness.check_request(Form.seen[0], r.top, r.home)
        r.done(say)

        # ---- 4. a file held for one program alone: a second part ends at once, and a run by hand sees the first
        r.begin(4, "there is never a second one")
        again = subprocess.run(["/bin/sh", os.path.join(r.tool, START), "-Watch", "-Endpoint", r.url, "-Field", FIELD, "-State", r.state, "-Pace", PACE, "-Wait", "0"],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=600, stdin=subprocess.DEVNULL, env=r.env(), cwd=r.home)
        r.last = (again.stdout or "") + (again.stderr or "")
        r.must(again.returncode == 0 and r.stays() == first, "a second part that stays: ended with %d, and the first is %s" % (again.returncode, "still there" if alive(first) else "gone"))
        code, out = r.run()
        r.must("Automatic sending is running in the background, since" in out and "Repaired" not in out and r.stays() == first, "a run by hand does not see the part that stays")
        rss = sh("ps", "-o", "rss=", "-p", str(first))[1].strip()
        r.done(say, "the part that stays takes %s MB of memory here (what \"ps\" calls rss)" % (int(rss) // 1024 if rss.isdigit() else "an unknown number of"))

        # ---- 5. the game saves: sent
        r.begin(5, "a save is sent")
        Form.seen[:] = []
        r.save("eeee01")
        r.until("the send", lambda: r.sent() == "eeee01")
        r.done(say)

        # ---- 6. ended by force: a run by hand finds the file it left held by nobody, says so, and has the system start it again
        r.begin(6, "ended by force")
        subprocess.run(["kill", "-9", str(first)])
        r.until("it is gone", lambda: not alive(first))
        code, out = r.run()
        r.must("Automatic sending is on, but was not running." in out and "It is running now, in the background" in out, "a run by hand after it was ended by force: ended with %d" % code)
        second = r.stays()
        r.until("the system has the new one running", lambda: r.system_pid() == r.stays() and r.stays() != first)
        second = r.stays()
        r.done(say)

        # ---- 7. a sign-in
        r.begin(7, "a sign-in")
        if MAC:
            # launchd is asked to forget it and to load the file again, which is what it does with the file at sign-in
            sh("launchctl", "bootout", "gui/%s/%s" % (r.uid, NAME))
            r.until("the one from before is gone", lambda: not alive(second))
            for i in range(10):
                loaded = sh("launchctl", "bootstrap", "gui/" + r.uid, r.entry)
                if loaded[0] == 0:
                    break
                time.sleep(1)
            r.must(loaded[0] == 0, "launchd does not load the file (%d): %s" % loaded)
            how = "launchd loaded the file anew (the sign-in itself cannot be played on this machine)"
        elif os.environ.get("JLG_REAL_SIGNIN") == "1":
            again = sh("sudo", "-n", "systemctl", "restart", "user@%s.service" % r.uid, timeout=300)
            r.must(again[0] == 0, "the user's own systemd could not be started anew (%d): %s" % again)
            r.until("the user's own systemd answers again", lambda: sh("systemctl", "--user", "show-environment")[0] == 0)
            how = "the user's own systemd was started anew, as at a sign-in"
        else:
            how = None
        if how:
            r.until("the system starts it by the file alone", lambda: r.stays() and r.stays() != second and r.system_pid() == r.stays() and r.watch().get("looked"))
            Form.seen[:] = []
            r.save("eeee02")
            r.until("a save after that is sent", lambda: r.sent() == "eeee02")
            r.done(say, how)
        else:
            say("  real-auto, %s, step %s: NOT RUN (JLG_REAL_SIGNIN is not set: starting the user's systemd anew needs the machine's administrator)" % (SYSTEM, r.step))

        # ---- 8. another version in its place: the part that stays asks the system to start it anew, from inside what
        #         the system started
        r.begin(8, "another version in its place")
        third = r.stays()
        ps1 = os.path.join(r.tool, "upload.ps1")
        text = io.open(ps1, encoding="ascii", newline="").read()
        io.open(ps1, "w", encoding="ascii", newline="").write(re.sub(r"(?m)^\$Version = '[\d.]+'", "$Version = '9.9.9'", text))
        r.until("the other version stays", lambda: r.watch().get("version") == "9.9.9")
        r.until("the old one has ended", lambda: not alive(third))
        r.until("the system has the new one running", lambda: r.system_pid() == r.stays())
        code, out = r.run()
        r.must("Automatic sending is running in the background" in out and "Repaired" not in out, "a run by hand after the version changed: ended with %d" % code)
        r.done(say)

        # ---- 9. switched off: it ends, and everything that was set up is gone
        r.begin(9, "switched off")
        r.until("it is idle", lambda: "nothing new" in read(r.state + ".watch"))
        r.off()
        Form.seen[:] = []
        r.save("eeee03")
        time.sleep(5)
        r.must(not Form.seen, "something was sent although it was switched off")
        r.done(say)

    with go.case('steps 10 and 11 (switched off while a send is going; "off" in the notes)'):
        # ---- 10. switched off while a send is going: there is one run at a time, so the window says to wait, and nothing
        #          is changed. The send is finished.
        r.begin(10, "switched off while a send is going")
        r.save("eeee10")   # (a save of its own, so that there is something to send whatever came before)
        Form.hold.clear()
        try:
            n = r.on()
            r.until("a send has begun", lambda: Form.seen)
            began = time.time()
            code, out = r.run("-Setup", "-Answer", "nn", keep=True)
            took = time.time() - began
            there = os.path.exists(r.entry), r.remembered().get("auto"), r.stays()
        finally:
            Form.hold.set()
        if took < 100:   # (the form holds a send for 120 seconds at most)
            r.must(code == 2 and "This program is already running, perhaps sending by itself just now." in out, "switched off while a send is going (%d s): ended with %d" % (took, code))
            r.must(there == (True, "1", n), "a run that was told to wait changed something: %s" % (there,))
        r.until("the send that was going is finished", lambda: r.sent() == "eeee10")
        r.done(say, "" if took < 100 else "this machine took %d s for the run that switches it off, so the send was over by then" % took)

        # ---- 11. the notes say "off" and nobody told the part that stays to end (so it is when a run by hand switched it
        #          off and the part that stays did not end in time): it ends by itself, takes away what was set up, and (a
        #          Mac) has the system forget it. All of that from inside what the system started.
        r.begin(11, "\"off\" in the notes, and nobody ends it")
        r.until("it is idle", lambda: "nothing new" in read(r.state + ".watch"))
        n = r.stays()
        text = io.open(r.state, encoding="utf-8", newline="").read()
        r.must(text.count("auto=1") == 1, "the notes do not say that automatic sending is on")
        io.open(r.state, "w", encoding="utf-8", newline="").write(text.replace("auto=1", "auto=0"))
        r.gone(n, "\"off\" in the notes")
        r.until("what was set up is taken away", lambda: not [f for f in (r.entry, r.link, r.state + ".watch", r.state + ".watch.one", r.state + ".watch.end") if os.path.lexists(f)])
        r.nothing_left()
        r.done(say)

    with go.case('step 12 (the program is gone while it stays)'):
        # ---- 12. the program's folder is gone and nobody switched it off: the part that stays ends and takes its file away
        r.begin(12, "the program is gone while it stays")
        n = r.on()
        r.until("it is idle", lambda: "nothing new" in read(r.state + ".watch"))
        os.rename(r.tool, r.tool + " gone")
        r.until("the file is taken away", lambda: not os.path.exists(r.entry) and not os.path.lexists(r.link))
        r.gone(n, "the program is gone")
        r.until("the system forgets it", lambda: not r.system_knows(), 60)
        os.rename(r.tool + " gone", r.tool)
        r.done(say)

    with go.case('step 13 (the program is gone at the next start)'):
        # ---- 13. the program's folder is gone and nothing of it runs: when the system starts the file's line, the line
        #          takes the file away
        r.begin(13, "the program is gone at the next start")
        n = r.on()
        r.until("it is idle", lambda: "nothing new" in read(r.state + ".watch"))
        subprocess.run(["kill", "-9", str(n)])
        r.until("it is gone", lambda: not alive(n))
        # The system that started it hears of its end a moment later. Asked to start it before that, systemd takes it
        # for running still, says "done" and starts nothing, and when it then hears of the end nobody asks again: so
        # the line was never run on GitHub's Linux machine with arm64, in 1.4.0's second round there. Only this test
        # asks in that moment. At a sign-in the system has nothing of it from before, and the program itself never
        # asks for a "start": it asks for a "restart", or a Mac for a "kickstart -k" or to load the file anew, which
        # start it whatever the system took it for (allowed_calls in uploader_tests.py holds the program to that).
        r.until("the system itself has taken note that it has ended", r.system_rests)
        os.rename(r.tool, r.tool + " gone")
        started = sh("launchctl", "kickstart", "gui/%s/%s" % (r.uid, NAME)) if MAC else sh("systemctl", "--user", "start", NAME)
        r.until("the line takes the file away (the system said %d: %s)" % started, lambda: not os.path.exists(r.entry) and not os.path.lexists(r.link))
        time.sleep(2)
        r.must(not r.system_pid() and not r.stays(), "something was started although the program is gone")
        os.rename(r.tool + " gone", r.tool)
        # the program is back and "off" is said by hand: what the line could not take away goes too (the folders that were
        # made for the file, and on a Mac what launchd still knew of it)
        code, out = r.run("-Setup", "-Answer", "nn")
        r.must(code == 0 and "Automatic sending is off, and nothing of it is running." in out, "switched off after the file took itself away: ended with %d" % code)
        r.nothing_left()
        r.done(say)

    with go.case('step 14 (a disk that keeps no hold on a file)'):
        # ---- 14. a disk that keeps no hold on a file (played by telling PowerShell's own machinery to keep none):
        #          said, nothing is asked, nothing is set up
        r.begin(14, "a disk that keeps no hold on a file")
        code, out = r.run("-Setup", "-Answer", "nn", DOTNET_SYSTEM_IO_DISABLEFILELOCKING="1")
        r.must(code == 0 and "Sending by itself after you play is not possible here: the folder with this program's notes is on a disk where a file cannot be held" in out,
               "ended with %d" % code)
        r.must(not os.path.exists(r.entry) and r.remembered().get("auto") != "1" and not r.stays(), "something was set up all the same")
        r.done(say)

    with go.case("step 15 (a Mac: a copy in the Library, PowerShell and all)"):
        downloads = MAC
        if MAC:
            try:
                os.makedirs(r.downloads)
                io.open(os.path.join(r.downloads, "probe"), "w").close()
                os.remove(os.path.join(r.downloads, "probe"))
            except OSError as e:
                downloads = False
                say("  real-auto, %s, step 15 (a copy in the Library, PowerShell and all): NOT RUN, this machine does not let the test write into Downloads (%s)" % (SYSTEM, e))
        if downloads:
            # ---- 15. a Mac: the program in Downloads, with PowerShell in its own folder as the start file fetches it. A
            #          yes puts a copy of both into the Library; the system starts that copy, with the copied PowerShell
            r.begin(15, "a copy in the Library, PowerShell and all")
            wow = os.path.join(r.library, "World of Warcraft")   # the copy finds the game beside it, and nowhere else
            r.save(r.digest, os.path.join(wow, "_forever_"))
            r.remember(consent="1")
            tool = tool_copy(SRC, os.path.join(r.downloads, "JartinsLevelingGuide-Uploader"))
            home = os.path.dirname(os.path.realpath(powershell()))
            shutil.copytree(home, os.path.join(tool, "powershell-7.7.1"), symlinks=True)
            empty = os.path.join(r.top, "empty")
            os.makedirs(empty, exist_ok=True)
            # the start file is to find no PowerShell but the one in its own folder
            bare = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", JLG_TEST_ROOT=empty)
            Form.seen[:] = []
            r.env_ = r.env
            r.env = lambda **more: dict(harness.env(**more), **bare)
            try:
                code, out = r.run("-Setup", "-Answer", "yyn", tool=tool)
                r.must(code == 0 and "Copied." in out and "It runs from the copy in your Library" in out and "It is running now, in the background." in out, "ended with %d" % code)
                r.until("the part that stays writes its file", r.stays)
                n = r.stays()
                w = r.watch()
                r.must(os.path.realpath(w.get("dir", "")) == os.path.realpath(r.copy), "what stays is not the copy: %s" % w)
                mine = os.path.join(r.copy, "powershell-7.7.1", "pwsh")
                r.must(os.access(mine, os.X_OK) and mine in read(r.entry), "the file does not name the copy's own PowerShell (%s)" % mine)
                running = sh("ps", "-ww", "-o", "comm=", "-p", str(n))[1].strip()   # (-ww: without a terminal a Mac's "ps" cuts the line at 79 letters)
                r.must(os.path.realpath(running) == os.path.realpath(mine), "the part that stays runs in %s, not in the copied PowerShell" % running)
                r.until("the copy sends what the saved file has", lambda: r.sent() == r.digest)
                r.off(tool=tool)
                r.must(not os.path.exists(r.copy), "the copy is left after it was switched off")
            finally:
                r.env = r.env_
            r.done(say)
    if go.bad:   # (only in a run that goes on after a failure: JLG_TESTS_GO_ON=1)
        raise go.failed("real-auto on %s with %s %s" % ((SYSTEM,) + harness.edition()))
    return "real-auto passed on %s with %s %s: the system's own tools started the part that stays, started it anew, and forgot it" % ((SYSTEM,) + harness.edition())


def reset(r):
    """In a run that goes on after a failure: whatever the failed stretch left is taken away, by the program itself
    and then by hand, and the notes are as step 1 left them. The test's own folders and the saved file stay."""
    Form.hold.set()
    gone = r.tool + " gone"
    if os.path.isdir(gone) and not os.path.exists(r.tool):
        os.rename(gone, r.tool)
    if os.path.isfile(os.path.join(r.tool, START)) and (os.path.lexists(r.entry) or r.stays() or r.remembered().get("auto") == "1"):
        r.run("-Setup", "-Answer", "nn")
    if MAC:
        sh("launchctl", "bootout", "gui/%s/%s" % (r.uid, NAME))
    elif os.path.lexists(r.entry) or os.path.lexists(r.link):
        sh("systemctl", "--user", "disable", "--now", NAME)
    for f in (r.entry, r.link):
        if os.path.lexists(f):
            os.remove(f)
    if not MAC:
        sh("systemctl", "--user", "daemon-reload")
    for line in r.running():
        subprocess.run(["kill", "-9", line.split()[0]])
    for f in (r.state + ".watch", r.state + ".watch.one", r.state + ".watch.end", r.state + ".probe"):
        if os.path.lexists(f):
            os.remove(f)
    shutil.rmtree(r.copy, ignore_errors=True)
    for d in getattr(r, "made", []):   # the folders the program made for its file, the deepest first
        try:
            os.rmdir(d)
        except OSError:
            pass
    r.remember(consent="1")
    Form.seen[:] = []


def clean_up(r, server):
    """Whatever a failed step left: switched off by the program itself, then by hand."""
    Form.hold.set()
    try:
        for tool in (r.tool, r.tool + " gone"):
            if os.path.isfile(os.path.join(tool, START)) and (os.path.lexists(r.entry) or r.stays()):
                r.run("-Setup", "-Answer", "nn", tool=tool)
        if MAC:
            sh("launchctl", "bootout", "gui/%s/%s" % (r.uid, NAME))
        elif os.path.lexists(r.entry) or os.path.lexists(r.link):
            sh("systemctl", "--user", "disable", "--now", NAME)
        for f in (r.entry, r.link):
            if os.path.lexists(f):
                os.remove(f)
        for line in r.running():
            subprocess.run(["kill", "-9", line.split()[0]])
    except Exception:
        pass
    finally:
        server.shutdown()
        server.server_close()
        for d in (r.top, r.library, r.downloads):
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    print(check())
