"""What the tests of the uploader are built from: the PowerShell that runs the script, a web server on this
computer that plays the form, and a made-up computer in a folder. A made-up Mac or Linux also has stand-ins for the
system's own tools that automatic sending calls (tests/stand_ins.py).

Nothing here reaches the internet: the copy of the script that is run has its own address blanked, and every run is
given the local one. Nor does a test look at this computer's own game: every run names a made-up computer (-Look),
and the script looks at nothing outside that folder.

The PowerShell is named from outside, by the environment variable JLG_POWERSHELL: a program's name or its whole path.
Without it, it is Windows PowerShell ("powershell.exe") on Windows and PowerShell 7 ("pwsh") elsewhere.
"""
import hashlib, http.server, io, json, os, random, re, shutil, string, subprocess, sys, tempfile, threading, time, traceback, urllib.parse

import stand_ins

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)                     # the folder with upload.ps1: these tests lie in its "tests" folder
WINDOWS = os.name == "nt"
REAL = "Windows" if WINDOWS else "Mac" if sys.platform == "darwin" else "Linux"
# The made-up computers a test can build here, by the system whose rules the script follows on them. The script
# takes another system's rules only on a made-up computer (-Look with -System); Windows' rules need Windows itself.
RULES = {"Windows": ("Windows", "Mac", "Linux"), "Mac": ("Mac", "Linux"), "Linux": ("Linux", "Mac")}[REAL]
# The file the player starts on this computer's own system, and what it was called up to version 1.4.1.
START = {"Windows": "Windows - Send my data.cmd", "Mac": "Mac - Send my data.command", "Linux": "Linux - Send my data.sh"}[REAL]
OLD_START = {"Windows": "Send my data.cmd", "Mac": "Send my data.command", "Linux": "Send my data.sh"}[REAL]

FIELD = "entry.4242"
AGENT = "Mozilla/5.0 (guide data uploader)"
PRIVATE = ("SECRETACCT", "OTHERACCT", "Secretname", "Secretrealm", "Secretguild")
LNK = "Jartins Leveling Guide - send my data.lnk"
# PowerShell 7 tells Microsoft that it was started, and looks for a newer version of itself, unless it is told not to.
QUIET = {"POWERSHELL_TELEMETRY_OPTOUT": "1", "POWERSHELL_UPDATECHECK": "Off"}
# Words that belong to Windows alone: on a Mac and on Linux the window never says them.
WINDOWS_WORDS = ("Windows", "Task Manager", ".cmd", "this PC", "the PC", "Explorer", "Startup", "shortcut")
# What a request must never say: which system it comes from, or which PowerShell.
TELLTALE = ("windows", "win32", "win64", "wow64", "linux", "ubuntu", "darwin", "macos", "mac os", "macintosh", "powershell", "pwsh", "microsoft", ".net")


def go_on():
    """Whether a run goes on after a failure. Only where the environment says so: JLG_TESTS_GO_ON=1, which GitHub's
    workflow sets, so that one round there shows everything that fails and not only the first of it. Anywhere else
    the first failure ends the run, as it always did."""
    return os.environ.get("JLG_TESTS_GO_ON") == "1"


class Failed(AssertionError):
    """What a run that went on after a failure says at its end: every failure, by name. `names` has a line each."""
    def __init__(self, text, names):
        AssertionError.__init__(self, text)
        self.names = list(names)


def place(tb):
    """Where in the tests a failure came from, the innermost place first: "uploader_tests.py, line 2045, in check_mac"."""
    frames = [f for f in traceback.extract_tb(tb) if os.path.dirname(os.path.abspath(f.filename)) == HERE]
    return " < ".join("%s, line %d, in %s" % (os.path.basename(f.filename), f.lineno, f.name) for f in reversed(frames)) or "outside the tests' own files"


class GoOn:
    """Keeps what failed in a run that goes on after a failure.

        with go.case("test 42"):
            ...

    Without JLG_TESTS_GO_ON=1 such a stretch is run as if the "with" were not there: what fails in it ends the run.
    With it, the failure is said at once and kept, `after` is called (it ends what the stretch left running), and
    the run goes on behind the stretch. A stretch must stand for itself: what comes behind it uses nothing that was
    made inside it."""
    def __init__(self, say=None, after=None):
        self.on, self.bad, self.where, self.say, self.after = go_on(), [], "", say or (lambda text: None), after

    def case(self, what):
        return Case(self, what)

    def keep(self, what, e):
        """One failure: its name (where it was, in words and by file and line) and everything it said."""
        if isinstance(e, AssertionError):
            text = str(e)
        else:   # not a check that failed: the test itself stopped
            text = "the test itself stopped: %s: %s\n%s" % (type(e).__name__, e, "".join(traceback.format_exception(type(e), e, e.__traceback__)).rstrip())
        name = "%s (%s)" % (", ".join(x for x in (self.where, what) if x) or "the tests", place(e.__traceback__))
        self.bad.append((name, text))
        self.say("FAILED in %s:\n%s\n  The run goes on (JLG_TESTS_GO_ON=1); every failure is named once more at the end." % (name, text))
        if self.after:
            try:
                self.after()
            except Exception as x:
                self.say("  (while ending what the failed stretch left: %s: %s)" % (type(x).__name__, x))

    def names(self):
        return [name for name, text in self.bad]

    def failed(self, what, passed=None):
        """The failure to raise at the end of a run that went on: every failure by name and with its first line."""
        lines = ["%d FAILURE(S) in %s. The run went on after each (JLG_TESTS_GO_ON=1); what each one said stands above, where it happened." % (len(self.bad), what)]
        for i, (name, text) in enumerate(self.bad):
            first = (text.strip().splitlines() or [""])[0]
            lines.append("  %d. %s\n     %s" % (i + 1, name, first[:400]))
        if passed is not None:
            lines.append("  Passed: %s." % ("; ".join(passed) or "nothing"))
        return Failed("\n".join(lines), ["%s: %s" % (what, name) for name in self.names()])


class Case:
    def __init__(self, go, what):
        self.go, self.what = go, what

    def __enter__(self):
        return self

    def __exit__(self, kind, e, tb):
        if e is None or not self.go.on or not isinstance(e, Exception):
            return False   # nothing failed, or the run does not go on: as if the "with" were not there
        self.go.keep(self.what, e)
        return True


def powershell():
    """The PowerShell these tests run the script in, as a whole path; None when there is none."""
    name = os.environ.get("JLG_POWERSHELL") or ("powershell.exe" if WINDOWS else "pwsh")
    return shutil.which(name) or (os.path.abspath(name) if os.path.isfile(name) else None)


def env(**more):
    """The environment of every program a test starts."""
    e = dict(os.environ, **QUIET)
    for k in ("WINEPREFIX", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "JLG_LAUNCHER", "JLG_TEST_ROOT"):   # a test that wants one sets it itself
        e.pop(k, None)
    e.update(more)
    return e


def ps_file(script, *args):
    return [powershell(), "-NoProfile"] + (["-ExecutionPolicy", "Bypass"] if WINDOWS else []) + ["-File", script] + list(args)


def ps_command(command, timeout=300, **kw):
    """Runs a line of PowerShell and gives what it wrote."""
    head = [powershell(), "-NoProfile"] + (["-ExecutionPolicy", "Bypass"] if WINDOWS else [])
    r = subprocess.run(head + ["-Command", command], capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                       stdin=subprocess.DEVNULL, env=env(), **kw)
    return (r.stdout or "").strip()


_edition = []


def edition():
    """("Desktop", "5.1...") for Windows PowerShell, ("Core", "7...") for PowerShell 7."""
    if not _edition:
        words = ps_command("[string]$PSVersionTable.PSEdition + ' ' + [string]$PSVersionTable.PSVersion").split()
        assert len(words) == 2 and words[0] in ("Desktop", "Core"), "%s did not say which PowerShell it is: %r" % (powershell(), words)
        _edition.append(tuple(words))
    return _edition[0]


def core():
    return edition()[0] == "Core"


def scratch(avoid=()):
    """A folder for one round of tests. Its name is the real one, with no short form and no link in it: the tests
    compare folder names with what the script says. Nor does its name hold a word the tests look for."""
    while True:
        d = os.path.realpath(tempfile.mkdtemp(prefix="jlg-"))
        if not [w for w in avoid if w.lower() in os.path.basename(d).lower()]:
            return d
        os.rmdir(d)


def checksum(text):   # the one the codes carry
    h = 5381
    for b in text.encode("ascii"):
        h = (h * 33 + b) % 16777213
    return "%06x" % h


def made_up_blob(sizes=(30000, 12000, 800), quests=900):
    """Data codes in the shape the guide makes them, with nothing in them: "install digest time quests code code ...".
    The first is as long as a code can be (30,000 characters). The letters are the same at every run."""
    rnd = random.Random(20261231)
    install, digest = "5a17c3", "9e02b4"
    letters = string.ascii_letters + string.digits + "_-"
    codes = []
    for size in sizes:
        n = size - 20 - len(str(size))   # "JLG1." and the install, a checksum, the length, each with its point, then the rest
        if len(str(n)) != len(str(size)):
            n += 1
        body = "".join(rnd.choice(letters) for _ in range(n))
        codes.append("JLG1.%s.%s.%d.%s" % (install, checksum(body), len(body), body))
        assert len(codes[-1]) == size
    return "%s %s %d %d %s" % (install, digest, 1765700000, quests, " ".join(codes))


def made_up_places(install, sizes=(2400, 900), seed=20270101):
    """Codes of places, in the shape the guide makes them from its version 2.28.8 on: the shape of a data code, with
    nothing in them. Their letters are the same at every run, and other ones than the data codes' (made_up_blob)."""
    rnd = random.Random(seed)
    letters = string.ascii_letters + string.digits + "_-"
    codes = []
    for size in sizes:
        n = size - 20 - len(str(size))
        if len(str(n)) != len(str(size)):
            n += 1
        body = "".join(rnd.choice(letters) for _ in range(n))
        codes.append("JLG1.%s.%s.%d.%s" % (install, checksum(body), len(body), body))
        assert len(codes[-1]) == size
    return codes


def walks_field(pid, digest, codes, creatures=3, at=1765700000, v=1):
    """The field of the saved file the guide keeps the places in, as the game writes it (its lines, for saved_file):
    the upload code's own form under another name, with "creatures" where that one has "quests"."""
    L = ['["uploadWalks"] = {', '["codes"] = {']
    L += ['"%s", -- [%d]' % (c, i + 1) for i, c in enumerate(codes)]
    L += ["},", '["at"] = %d,' % at, '["creatures"] = %d,' % creatures, '["lines"] = %d,' % (creatures * 24), '["part"] = %d,' % len(codes),
          '["size"] = %d,' % sum(len(c) for c in codes), '["v"] = %d,' % v, '["digest"] = "%s",' % digest, '["pid"] = "%s",' % pid,
          '["version"] = "2.28.8",', "},"]
    return L


def saved_file(pid, digest, codes, quests=900, at=1765700000, tail="", walks=None, walks_first=False):
    """A saved-variables file as the game writes it: no indentation, CRLF, keys in no particular order.
    walks: the lines of the field with the places (walks_field), which stands after the upload code or, with
    walks_first, before it. codes None: no upload code at all."""
    L = ["", "JLGDB = {", '["settings"] = {', '["share"] = true,', '["shareAsked"] = true,', "},",
         '["characters"] = {', '["Secretrealm-Secretname"] = {', '["guild"] = "Secretguild",', '["level"] = 41,', "},", "},",
         '["collected"] = {', '["quests"] = {', '["A Quest Named JLG1.dddddd.eeeeee.5.AAAAA"] = {', '["note"] = "JLG1.dddddd.eeeeee.5.AAAAA",',
         '["id"] = 77,', "},", "},", "},",
         '["api"] = {', '["stage"] = {', '["state"] = "made",', '["parts"] = %d,' % len(codes or []), "},", "},",
         '["share"] = {', '["pid"] = "%s",' % pid, "},"]
    if walks and walks_first:
        L += list(walks)
    if codes is not None:
        L += ['["uploadCode"] = {', '["codes"] = {']
        L += ['"%s", -- [%d]' % (c, i + 1) for i, c in enumerate(codes)]
        L += ["},", '["at"] = %d,' % at, '["quests"] = %d,' % quests, '["v"] = 1,', '["digest"] = "%s",' % digest,
              '["pid"] = "%s",' % pid, '["version"] = "2.13.0",', "},"]
    if walks and not walks_first:
        L += list(walks)
    L += ['["questLevels"] = {', '["a grim task"] = 34,', "},", "}", tail]
    return "\r\n".join(L)


def released(blob, sha256):
    """The script of a version that was released, as this repository's own history has it, with the form's address
    taken out of it as out of every copy a test runs (tool_copy)."""
    text = released_file(blob, sha256).decode("ascii")
    text, n = re.subn(r"(?m)^\$FormUrl = '[^']*'", "$FormUrl = ''", text)
    text, m = re.subn(r"(?m)^\$FormField = '[^']*'", "$FormField = ''", text)
    assert n == 1 and m == 1, "the program as it was released does not have its two address lines"
    return text


def released_file(blob, sha256):
    """One file of a version that was released, byte for byte as this repository's own history has it.
    git gives the file by the id of its text. That id is the same in every copy of the repository whose history holds
    a commit with that file, whatever the commits' own ids are there. What git gives is checked against the file's
    SHA-256 fingerprint before anything is done with it.
    Where git cannot give it, this fails and says why: a test that needs the old program never passes without it."""
    need = ("The tests need this repository with its history for that: a clone that is not shallow, and on GitHub's "
            "machines a fetch without --depth (.github/workflows/tests.yml).")
    assert shutil.which("git"), "The program as it was released cannot be taken from git: there is no git on this computer. " + need
    assert os.path.exists(os.path.join(SRC, ".git")), "The program as it was released cannot be taken from git: %s is no git repository. %s" % (SRC, need)
    got = subprocess.run(["git", "-C", SRC, "cat-file", "blob", blob], capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    assert got.returncode == 0, "The program as it was released cannot be taken from git: this repository's history does not hold its file (%s): %s\n%s" % (
        blob, got.stderr.decode("utf-8", "replace").strip(), need)
    found = hashlib.sha256(got.stdout).hexdigest()
    assert found == sha256, "What git gives as the program that was released is not that program: its SHA-256 is %s, and %s was released." % (found, sha256)
    return got.stdout


class Form(http.server.BaseHTTPRequestHandler):
    """Plays the form: keeps every request, answers as the test planned (200 unless told otherwise)."""
    seen, plan = [], []
    hold = threading.Event()   # cleared: a request is kept waiting for its answer
    hold.set()

    def _take(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n).decode("ascii", "replace") if n else ""
        Form.seen.append({"method": self.command, "path": self.path, "headers": dict(self.headers.items()), "body": body})
        Form.hold.wait(120)
        status = Form.plan.pop(0) if Form.plan else 200
        # the real form's two rules: an answer holds something that begins like a code, and is not too long
        if status == 200 and not re.search(r"JLG1\.[0-9a-f]{6}\.[0-9a-f]{6}\.[0-9]+\.", urllib.parse.unquote_plus(body)):
            status = 400
        if n > 32500:
            status = 413
        self.send_response(status)
        if status in (301, 302, 303, 307):
            self.send_header("Location", "/login")
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    do_POST = _take
    do_GET = _take

    def log_message(self, *args):
        pass


def serve(port=0):
    """Starts the form on this computer. Gives the server and its address."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Form)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d/forms/d/e/TESTFORM/formResponse" % server.server_address[1]


def tool_copy(src, dst):
    """A copy of the program that never knows the real address: a run that lost its arguments could not reach it."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", ".github", "tests", "__pycache__", "powershell-*", "*.part"))
    ps1 = os.path.join(dst, "upload.ps1")
    text = io.open(ps1, encoding="ascii", newline="").read()
    text, n = re.subn(r"(?m)^\$FormUrl = '[^']*'", "$FormUrl = ''", text)
    text, m = re.subn(r"(?m)^\$FormField = '[^']*'", "$FormField = ''", text)
    assert n == 1 and m == 1, "upload.ps1 no longer has its two address lines"
    io.open(ps1, "w", encoding="ascii", newline="").write(text)
    return dst


def check_runs(path, *more):
    """The list of runs says when and how, never who or where: looked at after every run a test makes."""
    if not os.path.exists(path):
        return
    for line in io.open(path, encoding="utf-8").read().splitlines():
        for word in PRIVATE + ("World of Warcraft", "_forever_", "WTF", "drive_c", os.environ.get("USERNAME") or os.environ.get("USER") or "\0") + more:
            assert word.lower() not in line.lower(), "the list of runs holds %r: %s" % (word, line)
        assert not re.search(r"[A-Za-z]:[\\/]|\\|/[A-Za-z.~]", line), "the list of runs holds a folder: " + line


def answers(reqs):
    """The codes in these requests; each request has to be one answer to the form with the code in it and nothing more."""
    out = []
    for q in reqs:
        fields = urllib.parse.parse_qs(q["body"], keep_blank_values=True, strict_parsing=True)
        assert q["method"] == "POST" and q["path"] == "/forms/d/e/TESTFORM/formResponse", "odd request: %s %s" % (q["method"], q["path"])
        assert list(fields) == [FIELD] and len(fields[FIELD]) == 1, "more than the code was posted: %s" % list(fields)
        out.append(fields[FIELD][0])
    return out


def check_request(q, *never):
    """A request carries the code and nothing that tells who sent it, from where, or with what."""
    around = q["path"] + "".join("%s: %s\n" % kv for kv in q["headers"].items())
    for word in PRIVATE + ("dddddd.eeeeee", "BAKBAKBAK"):   # names in the saved file, the decoy and the .bak
        assert word not in around + q["body"], "the request carries %r" % word
    for word in never + (os.environ.get("USERNAME") or os.environ.get("USER") or "\0", os.environ.get("COMPUTERNAME") or "\0"):
        assert word.lower() not in around.lower(), "the request names this computer or its user: %r" % word
    for word in TELLTALE + edition()[1:]:
        assert word not in around.lower(), "the request says what sent it (%r):\n%s" % (word, around)
    assert q["headers"].get("User-Agent") == AGENT, "user agent: %r" % q["headers"].get("User-Agent")
    assert q["headers"].get("Content-Type", "").startswith("application/x-www-form-urlencoded"), "content type"
    assert "Cookie" not in q["headers"] and "Referer" not in q["headers"], "the request carries more headers than it needs"


class MadeUpPC:
    """A computer in a folder, by the rules of one system.

    Windows: drives/C and drives/D, the program on C's desktop, and what Windows, Battle.net and the list of running
    programs would name (windows.txt, product.db, running.txt), each only when a test writes it. Its notes and its
    Startup folder are named to the script (state/, startup/).
    A Mac and Linux: the folder is the top of the disk ("/"), "home" in it is the player's own folder, and the program
    lies in its Downloads. Where the notes go is left to the script, so every run shows that it finds the place.
    "tools" in it holds the stand-ins for the system's own tools (launchctl and id on a Mac, systemctl on Linux),
    unless a test wants a system that has none (tools=False)."""
    def __init__(self, top, url, rules="Windows", tool=None, tools=True):
        self.top, self.url, self.rules = top, url, rules
        self.windows = rules == "Windows"
        self.tool = tool_copy(SRC, self.at(tool or ("drives/C/Users/someone/Desktop/JartinsLevelingGuide-Uploader" if self.windows else
                                                    "home/Downloads/JartinsLevelingGuide-Uploader")))
        self.notes = {"Windows": "state", "Mac": "home/Library/Application Support/JartinsLevelingGuide",
                      "Linux": "home/.local/share/JartinsLevelingGuide"}[rules]
        self.state, self.runs, self.startup = self.at(self.notes + "/uploader.txt"), self.at(self.notes + "/uploader-runs.txt"), self.at("startup")
        self.lnk = os.path.join(self.startup, LNK)
        self.more = {}   # what the environment of its runs has besides
        for d in (("drives/D", "startup", "temp") if self.windows else ("home", "temp")):
            os.makedirs(self.at(d), exist_ok=True)
        # a Mac and Linux: the one file that starts automatic sending at sign-in, the link that switches it on (Linux),
        # and the copy of the program in the Library (a Mac)
        self.entry = {"Mac": self.at("home/Library/LaunchAgents/%s.plist" % stand_ins.LABEL), "Linux": self.at("home/.config/systemd/user/" + stand_ins.UNIT)}.get(rules)
        self.link = self.at("home/.config/systemd/user/default.target.wants/" + stand_ins.UNIT)
        self.copy = self.at(self.notes + "/Uploader")
        if tools and not self.windows:
            assert "'" not in top + sys.executable and "%" not in top + sys.executable, "the tests cannot write their stand-ins for this folder: " + top
            for name in {"Mac": ("launchctl", "id"), "Linux": ("systemctl",)}[rules]:
                mine = os.path.join(HERE, "stand_ins.py")
                if WINDOWS:
                    self.write("tools/%s.cmd" % name, '@"%s" -X utf8 "%s" %s "%s" %%*\r\n' % (sys.executable, mine, name, top))
                else:
                    self.write("tools/" + name, "#!/bin/sh\nexec '%s' '%s' %s '%s' \"$@\"\n" % (sys.executable, mine, name, top))
                    os.chmod(self.at("tools/" + name), 0o755)

    def at(self, path):
        return os.path.join(self.top, *path.split("/"))

    def game(self, path, pid, digest, codes, account="SECRETACCT", parts=("WTF", "Account", "SavedVariables", "JartinsLevelingGuide.lua"), **kw):
        sv = os.path.join(self.at(path), parts[0], parts[1], account, parts[2])
        os.makedirs(sv, exist_ok=True)
        f = os.path.join(sv, parts[3])
        if digest:
            io.open(f, "w", encoding="utf-8", newline="").write(saved_file(pid, digest, codes, **kw))
        return f

    def write(self, path, data):
        os.makedirs(os.path.dirname(self.at(path)), exist_ok=True)
        io.open(self.at(path), "wb").write(data.encode("utf-8") if isinstance(data, str) else data)

    def real_launcher(self):
        """Whether a run "as the player starts it" goes through the start file itself: "Windows - Send my data.cmd" on
        Windows (it starts Windows PowerShell, so only in a round with that), "Mac - Send my data.command" on a real
        Mac, "Linux - Send my data.sh" on a real Linux. In a folder that has it by its old name only (a copy of
        version 1.4.1 or older) it goes through that one, and so it does with launcher="old"."""
        return (self.windows and not core()) if WINDOWS else self.rules == REAL

    def command(self, *args, launcher=False, tool=None, address=True):
        tool = tool or self.tool
        if launcher and self.real_launcher():
            start = os.path.join(tool, START)
            if launcher == "old" or not os.path.exists(start):
                start = os.path.join(tool, OLD_START)
            head = [start] if WINDOWS else ["sh", start]
        else:
            head = ps_file(os.path.join(tool, "upload.ps1"))
        where = ["-State", self.state, "-StartupDir", self.startup] if self.windows else ["-System", self.rules]
        return head + list(args) + (["-Endpoint", self.url, "-Field", FIELD] if address else []) + where + ["-Look", self.top]

    def env(self, launcher=False):   # a temporary folder of its own: the one the tests live in is temporary too
        e = env(TEMP=self.at("temp"), TMP=self.at("temp"), TMPDIR=self.at("temp"), **self.more)
        if launcher:
            if not self.real_launcher():
                e["JLG_LAUNCHER"] = "1" if launcher == "old" else "2"   # what a start file tells the script: by its old name, by its new one
            elif not WINDOWS:             # the start file looks for "pwsh" itself: it finds the one these tests use
                e["PATH"] = os.path.dirname(powershell()) + os.pathsep + e.get("PATH", "")
        return e

    def run(self, *args, said=None, launcher=False, **kw):
        Form.seen[:] = []
        # one run writes to a window's input: a pipe that is read like a keyboard; all others get none
        feed = {"stdin": subprocess.DEVNULL} if said is None else {"input": said}
        r = subprocess.run(self.command(*args, launcher=launcher, **kw), capture_output=True, encoding="utf-8", errors="replace",
                           timeout=600, env=self.env(launcher), **feed)
        check_runs(self.runs, self.top)
        out = (r.stdout or "") + (r.stderr or "")
        if not self.windows:
            # (in the list of the start files by their old names the two for Windows are named too: they lie there)
            words = re.sub(r"(?m)^  (?:Send my data|Automatic sending on or off)\.cmd", "", out.replace(self.top, ""))
            for word in WINDOWS_WORDS:
                assert word not in words, "the window of a %s says %r:\n%s" % (self.rules, word, out)
        return r.returncode, out, list(Form.seen)

    def remembered(self):
        for i in range(100):
            try:
                return dict(l.split("=", 1) for l in io.open(self.state, encoding="utf-8").read().splitlines() if "=" in l)
            except FileNotFoundError:
                if i >= 2: return {}
            except PermissionError:   # the program is putting a new one in its place at this moment
                pass
            time.sleep(0.05)
        raise AssertionError("the state file cannot be read")

    def remember(self, **kw):
        self.write(self.notes + "/uploader.txt", "".join("%s=%s\r\n" % (k.replace("__", "."), v) for k, v in kw.items()))

    def calls(self):
        """What was asked of the system's tools so far, a list of words each: ["launchctl", "bootstrap", ...]."""
        try:
            return [json.loads(l) for l in io.open(self.at("tools.log"), encoding="utf-8").read().splitlines() if l]
        except OSError:
            return []

    def system(self, what, *args):
        """Asks the stand-ins themselves: "login" (a sign-in), "state" (what the system has running), or one of the
        tools by its name."""
        r = subprocess.run([sys.executable, os.path.join(HERE, "stand_ins.py"), what, self.top] + list(args), capture_output=True,
                           encoding="utf-8", errors="replace", timeout=300, env=self.env(), stdin=subprocess.DEVNULL)
        assert r.returncode == 0 or what not in ("login", "state"), "the stand-in for the system (%s) failed:\n%s%s" % (what, r.stdout, r.stderr)
        return json.loads(r.stdout) if what == "state" else r.returncode

    def fail(self, *lines):
        """Makes calls of the system's tools fail from now on: "<tool> <first words>|<exit status>|<what it writes>". None: all work again."""
        self.write("tools/fail.txt", "".join(l + "\n" for l in lines))

    def shortcut(self):
        q = self.lnk.replace("'", "''")
        return ps_command("(New-Object -ComObject WScript.Shell).CreateShortcut('%s').TargetPath" % q) if os.path.exists(self.lnk) else None

    def make_shortcut(self, target):
        q = [s.replace("'", "''") for s in (self.lnk, target)]
        ps_command("$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s'); $s.TargetPath = '%s'; $s.Save()" % tuple(q))
        assert os.path.normcase(self.shortcut() or "") == os.path.normcase(target), "the test could not make its shortcut"


def own_folder(top):
    """Gives the folder back when it is one of the tests' own: it lies in this computer's temporary folder, under a
    folder whose name begins with "jlg-" (every folder the tests make there does). Anything else is refused.
    What runs is looked for, and ended, only by such a folder in its command line (started_here, end_all). So no
    test can find a program of this computer's own, such as the uploader a player uses, let alone end it: that
    one's command line names no such folder."""
    root = os.path.normcase(os.path.realpath(tempfile.gettempdir()))
    full = os.path.normcase(os.path.realpath(top)) if top and os.path.isabs(top) else ""
    below = full[len(root):].lstrip("\\/") if full.startswith(root.rstrip("\\/") + os.sep) else ""
    first = re.split(r"[\\/]", below)[0]
    assert first.startswith("jlg-") and len(first) > len("jlg-"), \
        "the tests look for what runs only in a folder of their own (in %s, under a folder named jlg-...), not in %r" % (root, top)
    return top


def started_here(top, lines=False):
    """The numbers of the PowerShells that run with this folder in their command line: what a test started there.
    With lines=True each comes with its command line ("number line")."""
    top = own_folder(top)
    if WINDOWS:
        q = top.replace("'", "''").replace("[", "`[").replace("]", "`]")
        out = ps_command("Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.Name -match '^(powershell|pwsh)' -and "
                         "$_.CommandLine -like '*%s*' } | ForEach-Object { [string]$_.ProcessId + ' ' + $_.CommandLine }" % q)
        found = [l for l in out.splitlines() if l.split(" ")[0].isdigit()]
    else:
        found = [l for l in listed() if top in l and ("pwsh" in l or "upload.ps1" in l)]
    return found if lines else [l.split(" ")[0] for l in found]


def listed(*more, whole=False):
    """A Mac and Linux: what runs, as "ps" lists it. A line each: the number, what else was asked for (more: "ppid"),
    and the whole command line. With whole=True: (the lines, everything "ps" wrote, as it wrote it).

    Each column is asked for with an -o of its own. "-o pid=,args=" is not the same to every "ps": to Linux' it can
    be one column, pid, under the heading ",args=", and then no line has a command line (its manual: several -o
    "when in doubt"). And "-ww" asks for the whole line: without a terminal a Mac's "ps" cuts every line at 79
    letters, and a command line that names a temporary folder is longer than that. Either way a list came back,
    and nothing in it was ever found: 1.4.0's first run on GitHub's machines asked in the old way."""
    words = ["ps", "-A", "-ww", "-o", "pid="]
    for m in more:
        words += ["-o", m + "="]
    r = subprocess.run(words + ["-o", "args="], capture_output=True, encoding="utf-8", errors="replace")
    lines = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    return (lines, "%s\n%s" % (r.stdout or "", r.stderr or "")) if whole else lines


def check_listing():
    """A Mac and Linux: the system's list of what runs names a program with its whole command line, however long it
    is. started_here and end_all rest on that: were the command line left out or cut short, every check that
    nothing still runs would pass whatever runs, and nothing that a failed test left behind would be ended."""
    if WINDOWS:
        return
    # (the folder is never made: it is a word on a command line, as long as a temporary folder's name on a Mac)
    top = os.path.join(tempfile.gettempdir(), "jlg-listed-%d" % os.getpid(), "-".join(["a folder with a long name"] * 6))
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", os.path.join(top, "upload.ps1")],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if started_here(top) == [str(child.pid)]:
                return
            time.sleep(0.1)
        lines, wrote = listed(whole=True)
        its = [l for l in lines if l.split(" ")[0] == str(child.pid)]
        raise AssertionError(
            "the system's list of what runs (ps -A -ww -o pid= -o args=) does not name a program with its whole command line. The tests started "
            "process %d with a command line that ends in %s, and looked for it for 10 s.\n  found by that folder: %s\n  the list's line for that "
            "process: %s\n  the list has %d lines; what \"ps\" wrote begins:\n%s"
            % (child.pid, os.path.join(top, "upload.ps1"), started_here(top, lines=True) or "nothing", its or "none", len(lines), wrote[:1500]))
    finally:
        child.kill()
        child.wait()


LATE = []   # what end_all found only when it looked again: started while the others were being ended


def end_all(top):
    """Ends what a test left running in its folder (nothing, when all went well), and waits until it is gone: a
    program that was ended by force still stands in the system's list for a moment. Gives what it ended: a line
    each, the number and the command line."""
    ended, known = [], set()
    for again in range(20):
        left = started_here(top, lines=True)
        if not left:
            break
        for l in left:
            n = l.split(" ")[0]
            subprocess.run(["taskkill", "/F", "/PID", n] if WINDOWS else ["kill", "-9", n], capture_output=True)
            if n not in known:
                known.add(n)
                ended.append(l)
                if again:
                    LATE.append(l)
        time.sleep(0.5)
    return ended
