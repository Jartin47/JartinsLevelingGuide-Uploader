"""Stand-ins for the system's own tools that automatic sending calls on a Mac and on Linux: launchctl, systemctl
and id. A made-up computer (tests/harness.py) has them in its "tools" folder, and on a made-up computer the script
calls nothing else.

    python stand_ins.py <tool> <top of the made-up computer> <the tool's own words ...>
    python stand_ins.py login <top>     what a sign-in does: whatever ran is gone, and the system starts what its
                                        files tell it to start
    python stand_ins.py state <top>     what runs, for a test to read

They do what the real tools do as far as the script relies on it, and no more:
    launchctl   bootstrap gui/<number> <file> | bootout gui/<number>/<name> | kickstart -k gui/<number>/<name>
    systemctl   --user show-environment | daemon-reload | enable | disable | start | restart [--no-block] | stop |
                is-enabled | is-active
    id          -u
Anything else ends with an error. Every call is written down (tools.log in the made-up computer), so a test sees
what was asked of the system: nothing but this, and never as an administrator. What was started is kept in
system.json there.

What the files tell the system to run is one line for /bin/sh (upload.ps1 has it as $EntryLine, and LINE below is
the same line: it is written twice so that one cannot change without the other being looked at). On a Mac and on
Linux the stand-in runs that line with the real /bin/sh, in a bare environment, as the real tools start it. Windows
has no /bin/sh: there the stand-in does in Python what the line says, after it has seen that the line is the one
it knows.
"""
import glob, io, json, os, plistlib, signal, subprocess, sys, time

WINDOWS = os.name == "nt"
UID = "501"   # the number of the made-up computer's one user
LABEL = "com.github.jartin47.jartinslevelingguide-uploader"
UNIT = "jartinslevelingguide-uploader.service"
LINE = ('f=$1; p=$2; a=$3; b=$4; shift 4; if [ -f "$f" ]; then POWERSHELL_TELEMETRY_OPTOUT=1; POWERSHELL_UPDATECHECK=Off; '
        'export POWERSHELL_TELEMETRY_OPTOUT POWERSHELL_UPDATECHECK; exec "$p" -NoProfile -File "$f" -Watch "$@"; fi; '
        'd=$(dirname "$f"); if [ -d "$d" ] || [ -n "$(ls -A "$(dirname "$d")" 2>/dev/null)" ]; then rm -f "$a" "$b"; fi')
# what the window of a run has and the system's own start has not
WINDOW_ONLY = ("WINEPREFIX", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "JLG_LAUNCHER", "JLG_TEST_ROOT")


class Said(Exception):
    """A tool's own way of failing: what it writes, and its exit status."""
    def __init__(self, status, text):
        Exception.__init__(self, text)
        self.status = status


def at(top, *parts):
    return os.path.join(top, *parts)


def agents(top):
    return at(top, "home", "Library", "LaunchAgents")


def units(top):
    config = os.environ.get("XDG_CONFIG_HOME") or ""
    if not (os.path.isabs(config) and os.path.realpath(config).startswith(os.path.realpath(top) + os.sep)):
        config = at(top, "home", ".config")
    return os.path.join(config, "systemd", "user")


def wants(top, unit):
    return os.path.join(units(top), "default.target.wants", unit)


class Kept:
    """system.json, held by one stand-in at a time."""
    def __init__(self, top):
        self.path, self.lock = at(top, "system.json"), at(top, "system.json.lock")

    def __enter__(self):
        for _ in range(600):
            try:
                os.close(os.open(self.lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except FileExistsError:
                try:   # (left behind by a stand-in that was ended in the middle of its work)
                    if time.time() - os.path.getmtime(self.lock) > 60:
                        os.remove(self.lock)
                except OSError:
                    pass
                time.sleep(0.05)
        else:
            raise Said(70, "the stand-in could not get its own file")
        try:
            self.data = json.load(io.open(self.path, encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {"jobs": {}, "units": {}}
        return self.data

    def __exit__(self, *exc):
        try:
            io.open(self.path, "w", encoding="utf-8").write(json.dumps(self.data, indent=1))
        finally:
            os.remove(self.lock)


def alive(pid):
    if not pid:
        return False
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", "PID eq %s" % pid, "/NH"], capture_output=True, text=True).stdout.lower()
        return "powershell" in out or "pwsh" in out
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    # (one that has ended and is still listed: its parent has not asked after it yet)
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


def end(pid):
    """Ends what was started, as the system does: it is told to end, and a moment later made to. On a Mac and on
    Linux whatever it started itself goes with it."""
    if not alive(pid):
        return
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    else:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(int(pid), sig)
            except OSError:
                try:
                    os.kill(int(pid), sig)
                except OSError:
                    pass
            for _ in range(50):
                if not alive(pid):
                    return
                time.sleep(0.1)
    for _ in range(100):
        if not alive(pid):
            return
        time.sleep(0.1)


def spawn(top, words):
    """Starts what a file tells the system to run. Gives the number of what then runs; None when it ended at once."""
    if words[:2] != ["/bin/sh", "-c"] or len(words) < 8 or words[3] != "sh":
        raise Said(78, "the stand-in starts only: /bin/sh -c <line> sh <script> <PowerShell> <file> <file> ...; it was given %r" % (words[:4],))
    line, rest = words[2], words[4:]
    out = open(at(top, "started.txt"), "ab")   # whatever the started program writes: nothing, when all is well
    bare = {k: v for k, v in os.environ.items() if k not in WINDOW_ONLY}
    if WINDOWS:
        if line != LINE:
            raise Said(78, "the line the system is to run is not the one this stand-in knows:\n" + line)
        script, shell, first, second = rest[:4]
        if not os.path.isfile(script):
            # The script is not there. Deleted or moved away (its folder is there without it, or the folder that one
            # lay in is there and holds something): the file that started this goes, and its link. Else the disk is
            # away (nothing is there, or only the empty folder it is hung into): nothing is taken away.
            folder = os.path.dirname(script)
            above = os.path.dirname(folder)
            if os.path.isdir(folder) or (os.path.isdir(above) and os.listdir(above)):
                for gone in (first, second):
                    if os.path.lexists(gone):
                        os.remove(gone)
            return None
        if not os.path.isfile(shell):    # only PowerShell is gone: nothing is started, and nothing is taken away
            return None
        child = subprocess.Popen([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-Watch"] + rest[4:],
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd=top, env=bare,
                                 # (apart from this stand-in, which it outlives, and with a console nobody sees:
                                 #  without any console PowerShell ends at once and has done nothing)
                                 creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
        return child.pid
    bare = {k: v for k, v in bare.items() if k in ("HOME", "USER", "LOGNAME", "TMPDIR", "LANG")}
    bare["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    child = subprocess.Popen(words, stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd="/", env=bare, start_new_session=True)
    try:
        child.wait(timeout=0.7)
        return None
    except subprocess.TimeoutExpired:
        return child.pid


# ---------------------------------------------------------------- launchctl
def read_agent(path):
    """What a launch agent's file says, looked at as launchd looks at it."""
    try:
        with open(path, "rb") as f:
            agent = plistlib.load(f)
    except Exception as e:
        raise Said(5, "Bootstrap failed: 5: Input/output error (the stand-in cannot read %s: %s)" % (path, e))
    label, words = agent.get("Label"), agent.get("ProgramArguments")
    good = isinstance(label, str) and isinstance(words, list) and words and all(isinstance(w, str) for w in words)
    if not good or os.path.basename(path) != label + ".plist":
        raise Said(5, "Bootstrap failed: 5: Input/output error (the stand-in: no Label, no ProgramArguments, or the file is not named after its Label)")
    if not WINDOWS and os.stat(path).st_mode & 0o022:
        raise Said(5, "Bootstrap failed: 5: Input/output error (the stand-in: launchd takes no file that others may write)")
    return label, words, agent


def bootstrap(top, kept, path):
    label, words, agent = read_agent(path)
    if label in kept["jobs"]:
        raise Said(5, "Bootstrap failed: 5: Input/output error")
    kept["jobs"][label] = {"file": path, "pid": spawn(top, words) if agent.get("RunAtLoad") is True else None}


def launchctl(top, args):
    domain = "gui/" + UID
    with Kept(top) as kept:
        if len(args) == 3 and args[0] == "bootstrap" and args[1] == domain:
            bootstrap(top, kept, args[2])
        elif len(args) == 2 and args[0] == "bootout" and args[1].startswith(domain + "/"):
            job = kept["jobs"].pop(args[1][len(domain) + 1:], None)
            if job is None:
                raise Said(3, "Boot-out failed: 3: No such process")
            end(job["pid"])
        elif len(args) == 3 and args[:2] == ["kickstart", "-k"] and args[2].startswith(domain + "/"):
            job = kept["jobs"].get(args[2][len(domain) + 1:])
            if job is None:
                raise Said(113, "Could not find service \"%s\" in domain for user gui: %s" % (args[2][len(domain) + 1:], UID))
            end(job["pid"])
            job["pid"] = spawn(top, read_agent(job["file"])[1])
        else:
            raise Said(64, "the stand-in for launchctl does not know: %s" % " ".join(args))


# ---------------------------------------------------------------- systemctl
def unit_words(text):
    """The words of a service's ExecStart line, split as systemd's own pages say it splits them (systemd.syntax,
    "Quoting", and systemd.service, "Command lines"): a quote opens only at a word's start and keeps the word
    together, after the closing quote comes a space or the line's end, and $$ stands for one $. What those pages
    read in another way (a backslash, a single $ or %) or do not speak of (a quote inside a word) is refused
    here, so that the program never writes it."""
    if "[Unit]" not in text or "[Service]" not in text or "[Install]" not in text or "\nWantedBy=default.target\n" not in text:
        raise Said(1, "Failed to start %s: Unit %s has a bad unit file setting. (the stand-in: [Unit], [Service], [Install] and WantedBy=default.target are looked for)" % (UNIT, UNIT))
    lines = [l for l in text.splitlines() if l.startswith("ExecStart=")]
    if len(lines) != 1:
        raise Said(1, "Failed to start %s: Unit %s has a bad unit file setting. (the stand-in: one ExecStart line is looked for)" % (UNIT, UNIT))
    s, words, i = lines[0][len("ExecStart="):], [], 0
    while i < len(s):
        if s[i].isspace():
            i += 1
            continue
        if s[i] in "'\"":
            j = s.find(s[i], i + 1)
            if j < 0:
                raise Said(1, "the stand-in: a quote that is not closed in ExecStart")
            if j + 1 < len(s) and not s[j + 1].isspace():
                raise Said(1, "the stand-in: in ExecStart a closing quote is followed by %r; systemd wants a space or the line's end there" % s[j + 1])
            word, i = s[i + 1:j], j + 1
        else:
            j = i
            while j < len(s) and not s[j].isspace():
                j += 1
            word, i = s[i:j], j
            if "'" in word or '"' in word:
                raise Said(1, "the stand-in: ExecStart holds a quote inside the word %r; systemd's pages know a quote only at a word's start" % word)
        rest = word.replace("$$", "").replace("%%", "")
        if "$" in rest or "%" in rest or (not WINDOWS and "\\" in rest):   # systemd would read these as something else
            raise Said(1, "the stand-in: ExecStart holds a letter systemd reads in its own way, in %r" % word)
        words.append(word.replace("$$", "$").replace("%%", "%"))
    return words


def systemctl(top, args):
    if args[:1] != ["--user"]:
        raise Said(64, "the stand-in for systemctl is only ever asked with --user; it was asked: %s" % " ".join(args))
    args = [a for a in args[1:] if a != "--no-block"]
    verb, unit = args[0] if args else "", args[1] if len(args) > 1 else ""
    path, link = os.path.join(units(top), unit), wants(top, unit)
    with Kept(top) as kept:
        known = kept["units"]
        if verb == "show-environment" and not unit:
            print("HOME=" + at(top, "home"))
            return
        if verb == "daemon-reload" and not unit:
            for f in glob.glob(os.path.join(units(top), "*.service")):
                known.setdefault(os.path.basename(f), {"pid": None})["text"] = io.open(f, encoding="utf-8", newline="").read()
            for name in [n for n in known if not os.path.isfile(os.path.join(units(top), n))]:
                if alive(known[name].get("pid")):
                    known[name].pop("text", None)   # it runs on until it ends; it cannot be started again
                else:
                    del known[name]
            return
        if not unit.endswith(".service") or len(args) != 2:
            raise Said(64, "the stand-in for systemctl does not know: %s" % " ".join(args))
        if verb == "enable":
            if not os.path.isfile(path):
                raise Said(1, "Failed to enable unit: Unit file %s does not exist." % unit)
            known.setdefault(unit, {"pid": None})["text"] = io.open(path, encoding="utf-8", newline="").read()   # (it reads the files anew, too)
            unit_words(known[unit]["text"])
            os.makedirs(os.path.dirname(link), exist_ok=True)
            if not os.path.lexists(link):
                if WINDOWS:   # (no links there without an administrator: a file that names what it leads to)
                    io.open(link, "w", encoding="utf-8").write(path)
                else:
                    os.symlink(path, link)
            sys.stderr.write("Created symlink %s -> %s.\n" % (link, path))
        elif verb == "disable":
            if not os.path.isfile(path) and not os.path.lexists(link):
                raise Said(1, "Failed to disable unit: Unit file %s does not exist." % unit)
            if os.path.lexists(link):
                os.remove(link)
                sys.stderr.write("Removed %s.\n" % link)
                try:
                    os.rmdir(os.path.dirname(link))
                except OSError:
                    pass
        elif verb in ("start", "restart"):
            if "text" not in known.get(unit, {}):   # systemd knows a file only once it was told to read the files anew
                raise Said(5, "Failed to %s %s: Unit %s not found." % (verb, unit, unit))
            if alive(known[unit].get("pid")):
                if verb == "start":
                    return
                end(known[unit]["pid"])
            known[unit]["pid"] = spawn(top, unit_words(known[unit]["text"]))
        elif verb == "stop":
            end(known.get(unit, {}).get("pid"))
        elif verb == "is-enabled":
            print("enabled" if os.path.lexists(link) else "disabled")
            if not os.path.lexists(link):
                raise Said(1, "")
        elif verb == "is-active":
            print("active" if alive(known.get(unit, {}).get("pid")) else "inactive")
            if not alive(known.get(unit, {}).get("pid")):
                raise Said(3, "")
        else:
            raise Said(64, "the stand-in for systemctl does not know: %s" % " ".join(args))


# ---------------------------------------------------------------- a sign-in
def login(top):
    """Whatever ran is gone (the user had signed out, or the computer was off), and the system starts what its files
    tell it to start: every launch agent in Library/LaunchAgents, every user service that is switched on."""
    with Kept(top) as kept:
        for job in list(kept["jobs"].values()) + list(kept["units"].values()):
            end(job.get("pid"))
        kept["jobs"].clear()
        kept["units"].clear()
        for f in sorted(glob.glob(os.path.join(agents(top), "*.plist"))):
            bootstrap(top, kept, f)
        for f in sorted(glob.glob(os.path.join(units(top), "*.service"))):
            unit = os.path.basename(f)
            kept["units"][unit] = {"pid": None, "text": io.open(f, encoding="utf-8", newline="").read()}
            if os.path.lexists(wants(top, unit)):
                kept["units"][unit]["pid"] = spawn(top, unit_words(kept["units"][unit]["text"]))


def state(top):
    """What the system has running: {"name": number} for what is alive."""
    with Kept(top) as kept:
        return {name: job["pid"] for name, job in list(kept["jobs"].items()) + list(kept["units"].items()) if alive(job.get("pid"))}


def planned(top, name, args):
    """A test can make a call fail: a line "<tool> <first words>|<exit status>|<what it writes>" in tools/fail.txt."""
    try:
        lines = io.open(at(top, "tools", "fail.txt"), encoding="utf-8").read().splitlines()
    except OSError:
        return
    said = " ".join([name] + args)
    for line in lines:
        parts = line.split("|")
        if len(parts) == 3 and (said + " ").startswith(parts[0] + " "):
            raise Said(int(parts[1]), parts[2])


def main(argv):
    if len(argv) < 2 or not os.path.isdir(argv[1]):
        sys.stderr.write(__doc__)
        return 64
    name, top, args = argv[0], argv[1], argv[2:]
    if not WINDOWS:
        try:   # apart from whoever called: the part that stays asks the system to end it, and that must not end the asking
            os.setsid()
        except OSError:
            pass
    try:
        if name == "login":
            login(top)
            return 0
        if name == "state":
            print(json.dumps(state(top)))
            return 0
        with io.open(at(top, "tools.log"), "a", encoding="utf-8") as log:
            log.write(json.dumps([name] + args) + "\n")
        planned(top, name, args)
        if name == "id" and args == ["-u"]:
            print(UID)
        elif name == "launchctl":
            launchctl(top, args)
        elif name == "systemctl":
            systemctl(top, args)
        else:
            raise Said(64, "the stand-in does not know: %s %s" % (name, " ".join(args)))
        return 0
    except Said as e:
        if str(e):
            sys.stderr.write(str(e) + "\n")
        return e.status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
