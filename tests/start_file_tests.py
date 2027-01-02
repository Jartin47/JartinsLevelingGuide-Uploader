"""The tests of the start files for a Mac and for Linux: "Mac - Send my data.command" and "Linux - Send my data.sh",
one file under two names; "Mac - Automatic sending on or off.command" and "Linux - Automatic sending on or off.sh",
one file under two names as well; and the one line the system runs at sign-in when automatic sending is on (upload.ps1
has it as $EntryLine).

Each is run as it is, by every shell that is here (sh, and dash and bash where they are), with stand-ins in the
place of the programs it calls: "uname" says which system and chip this is, "curl" and "wget" hand over what the
test put "on the internet", and "pwsh" is a few lines that note how they were started. So nothing is fetched from
the internet here, and no PowerShell is needed. (tests/real_fetch.py does it for real, on GitHub's machines.)

What has to hold: PowerShell 7 that is installed is used, wherever it is; nothing is fetched without a yes; what is
fetched is checked against the fingerprint in the file before anything of it is unpacked or started; and nothing is
ever written outside the folder the file lies in. "Automatic sending on or off" starts "Send my data" beside it with
-Setup and does nothing else. The line starts PowerShell on the program, and takes its own file away when the
program is gone.
"""
import hashlib, io, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
WINDOWS = os.name == "nt"
NAMES = ("Linux - Send my data.sh", "Mac - Send my data.command")
SWITCH = ("Linux - Automatic sending on or off.sh", "Mac - Automatic sending on or off.command")
VERSION = "7.7.1"
# The fingerprints of Microsoft's four archives of PowerShell 7.7.1, from "hashes.sha256" among the files of its
# release (github.com/PowerShell/PowerShell/releases/tag/v7.7.1). The start file has to carry the same four.
PINNED = {"osx_arm64": "3f52dfa9246041c054f5014f43662e0823c25ad4a0e61401c878ad15b7863e27",
          "osx_x64": "d81d48109194f69b072c2bb518d6adabb5d9b5e7e29df81f1356ab426fb84d90",
          "linux_x64": "a65a8c81e51dbc4d4f492c737b0a0c635444107748bfb470b04819932dde79eb",
          "linux_arm64": "e406d329edfec0a7c14b97acfce69c58365a4c709c8b682f1b4f71c0988d8ea1"}
BASIC = ("dirname", "basename", "sed", "tr", "rm", "mkdir", "mv", "cp", "cat", "tar", "gzip", "chmod")
HASHERS = ("sha256sum", "shasum", "openssl")
USUAL = ("usr/local/bin", "opt/homebrew/bin", "usr/local/microsoft/powershell/7", "usr/bin", "opt/microsoft/powershell/7", "snap/bin")
# (what "uname -s" and "uname -m" say, what a Mac says about Apple's chip) -> the archive's name
MACHINES = ((("Darwin", "arm64", ""), "osx-arm64"), (("Darwin", "x86_64", ""), "osx-x64"), (("Darwin", "x86_64", "1"), "osx-arm64"),
            (("Darwin", "x86_64", "0"), "osx-x64"), (("Linux", "x86_64", ""), "linux-x64"), (("Linux", "amd64", ""), "linux-x64"),
            (("Linux", "aarch64", ""), "linux-arm64"), (("Linux", "arm64", ""), "linux-arm64"))

UNAME = """#!/bin/sh
case "$1" in
  -m) echo "$JLG_FAKE_M" ;;
  *) echo "$JLG_FAKE_S" ;;
esac
"""
SYSCTL = """#!/bin/sh
if [ "$2" = hw.optional.arm64 ] && [ -n "$JLG_FAKE_ARM" ]; then echo "$JLG_FAKE_ARM"; fi
"""
CURL = """#!/bin/sh
# notes how it was called, then hands over what the test put "on the internet", or fails as the test says
out=
prev=
url=
for a in "$@"; do
  if [ "$prev" = --output ]; then out=$a; fi
  prev=$a
  url=$a
done
printf '%s\\n' "$*" >> "$JLG_FAKE_LOG/curl.txt"
if [ -n "$JLG_FAKE_FAIL" ]; then exit 22; fi
cp "$JLG_FAKE_NET/$(basename "$url")" "$out"
"""
WGET = """#!/bin/sh
printf '%s\\n' "$*" >> "$JLG_FAKE_LOG/wget.txt"
cp "$JLG_FAKE_NET/$(basename "$3")" "$2"
"""
PWSH = """#!/bin/sh
# stands in for PowerShell: notes which one it is and how it was started
{
  echo "which=WHICH"
  echo "telemetry=$POWERSHELL_TELEMETRY_OPTOUT"
  echo "update=$POWERSHELL_UPDATECHECK"
  echo "launcher=$JLG_LAUNCHER"
  echo "told=$JLG_PWSH"
  echo "self=$0"
  for a in "$@"; do echo "arg=$a"; done
  if [ "$2" = -File ] && [ -f "$3" ]; then sed -n 's/^# marker: /marker=/p' "$3"; fi
} >> "$JLG_FAKE_LOG/pwsh.txt"
echo "the stand-in for PowerShell ran"
exit "${JLG_FAKE_EXIT:-0}"
"""


def git_tool(name):
    """On Windows: a program of Git's own Unix tools (sh, dash, tar ...), or None."""
    tops = [os.environ.get("JLG_GIT")]
    git = shutil.which("git")
    if git:
        tops.append(os.path.dirname(os.path.dirname(os.path.abspath(git))))
    tops += [os.path.join(os.environ.get(v, ""), "Git") for v in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA")]
    for top in tops:
        for d in ("usr/bin", "../usr/bin"):
            for ext in (".exe", ""):
                p = os.path.normpath(os.path.join(top or "", d, name + ext))
                if top and os.path.isfile(p):
                    return p
    return None


def tool(name):
    return git_tool(name) if WINDOWS else shutil.which(name)


def shells():
    found = [(n, tool(n)) for n in ("sh", "dash", "bash")]
    return [(n, p) for n, p in found if p]


def unix(path):
    return path.replace("\\", "/")


def script(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, "w", encoding="ascii", newline="\n").write(text)
    os.chmod(path, mode)
    return path


def listing(top):
    out = {}
    for d, dirs, files in os.walk(top):
        for f in files:
            p = os.path.join(d, f)
            out[os.path.relpath(p, top)] = hashlib.sha256(io.open(p, "rb").read()).hexdigest()
        for f in dirs:
            out[os.path.relpath(os.path.join(d, f), top) + os.sep] = ""
    return out


class Case:
    """A folder with the start file in it, and everything around it that a run could touch."""
    count = 0

    def __init__(self, tmp, shell, machine=("Linux", "x86_64", ""), hashers=HASHERS, fetchers=("curl",), name=NAMES[0], ps1=True, also=()):
        Case.count += 1
        self.top = os.path.join(tmp, "c%d" % Case.count)
        self.shell, self.machine, self.name = shell, machine, name
        # the folder's name has everything in it that trips a careless script
        self.tool = os.path.join(self.top, "Jartin's Uploader (new) & more")
        for d in ("bin", "farm", "root", "home", "log", "net", "elsewhere"):
            os.makedirs(os.path.join(self.top, d))
        os.makedirs(self.tool)
        for n in NAMES + tuple(also):
            shutil.copy2(os.path.join(SRC, n), os.path.join(self.tool, n))
        self.marker = "case %d" % Case.count
        if ps1:
            script(os.path.join(self.tool, "upload.ps1"), "# marker: %s\n" % self.marker, 0o644)
        script(os.path.join(self.top, "bin", "uname"), UNAME)
        script(os.path.join(self.top, "bin", "sysctl"), SYSCTL)
        for f in fetchers:
            script(os.path.join(self.top, "bin", f), {"curl": CURL, "wget": WGET}[f])
        for n in BASIC + tuple(hashers):
            real = tool(n)
            if not real:
                continue
            if WINDOWS:   # (no links there: a line that calls Git's own tool)
                script(os.path.join(self.top, "farm", n), '#!/bin/sh\nexec /usr/bin/%s "$@"\n' % n)
            else:
                os.symlink(real, os.path.join(self.top, "farm", n))
        self.extra = {}

    def at(self, *parts):
        return os.path.join(self.top, *parts)

    def pwsh(self, where, which):
        """Puts a stand-in for PowerShell into a folder. "which" is what it notes about itself."""
        return script(os.path.join(where, "pwsh"), PWSH.replace("WHICH", which))

    def archive(self, system=None, which="fetched", good=True):
        """Puts an archive "on the internet" as Microsoft's would lie there, and gives its fingerprint. With good=True
        the copy of the start file in this case is told that fingerprint (the real file knows Microsoft's only)."""
        system = system or dict(MACHINES)[self.machine]
        build = self.at("build")
        shutil.rmtree(build, ignore_errors=True)
        self.pwsh(build, which)
        script(os.path.join(build, "Modules", "about.txt"), "a file of the archive\n", 0o644)
        path = self.at("net", "powershell-%s-%s.tar.gz" % (VERSION, system))
        with tarfile.open(path, "w:gz") as t:
            for n in ("pwsh", "Modules/about.txt"):
                info = t.gettarinfo(os.path.join(build, *n.split("/")), n)
                info.mode = 0o644   # Microsoft's archive does not mark "pwsh" as a program either: the start file does
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with io.open(os.path.join(build, *n.split("/")), "rb") as f:
                    t.addfile(info, f)
        shutil.rmtree(build)
        digest = hashlib.sha256(io.open(path, "rb").read()).hexdigest()
        if good:
            for n in NAMES:
                f = os.path.join(self.tool, n)
                text = io.open(f, encoding="ascii", newline="").read()
                text, k = re.subn(r"(?m)^SUM_%s=[0-9a-f]{64}$" % system.replace("-", "_"), "SUM_%s=%s" % (system.replace("-", "_"), digest), text)
                assert k == 1, "the start file has no fingerprint line for " + system
                io.open(f, "w", encoding="ascii", newline="").write(text)
        return digest

    def run(self, *args, said="", direct=False, cwd=None, **more):
        """Starts the file. Gives its exit status, what it said, and what the stand-ins for PowerShell noted."""
        for f in ("pwsh.txt",):
            if os.path.exists(self.at("log", f)):
                os.remove(self.at("log", f))
        keep = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
        e = {k: v for k, v in os.environ.items() if k.upper() in keep}
        e.update(PATH=self.at("bin") + os.pathsep + self.at("farm"), HOME=unix(self.at("home")), JLG_TEST_ROOT=unix(self.at("root")),
                 JLG_FAKE_S=self.machine[0], JLG_FAKE_M=self.machine[1], JLG_FAKE_ARM=self.machine[2],
                 JLG_FAKE_LOG=unix(self.at("log")), JLG_FAKE_NET=unix(self.at("net")))
        e.update(self.extra)
        e.update(more)
        start = unix(os.path.join(self.tool, self.name))
        head = [start] if direct else [self.shell, start]
        r = subprocess.run(head + list(args), input=said, capture_output=True, encoding="utf-8", errors="replace", timeout=300, env=e,
                           cwd=cwd or self.at("elsewhere"))
        noted = io.open(self.at("log", "pwsh.txt"), encoding="utf-8").read().splitlines() if os.path.exists(self.at("log", "pwsh.txt")) else []
        return r.returncode, (r.stdout or "") + (r.stderr or ""), noted

    def fetched(self):
        f = self.at("log", "curl.txt")
        return io.open(f, encoding="utf-8").read().splitlines() if os.path.exists(f) else []

    def around(self):
        """Everything a run could touch outside the start file's own folder."""
        return {d: listing(self.at(d)) for d in ("root", "home", "net", "elsewhere", "bin", "farm")}


def started(noted, c, which, *args):
    """The stand-in for PowerShell was started once, the right one, on this case's upload.ps1, quietly, with these arguments."""
    assert noted.count("which=" + which) == 1 and len([l for l in noted if l.startswith("which=")]) == 1, "PowerShell (%s) was not started once: %s" % (which, noted)
    assert "telemetry=1" in noted and "update=Off" in noted and "launcher=1" in noted, "PowerShell was not told to keep quiet: %s" % noted
    told, own = [l[5:] for l in noted if l.startswith("told=")], [l[5:] for l in noted if l.startswith("self=")]
    assert told == own and len(told) == 1 and told[0], "the start file did not say which PowerShell it started: %s, and it started %s" % (told, own)
    got = [l[4:] for l in noted if l.startswith("arg=")]
    assert got[:2] == ["-NoProfile", "-File"] and got[2].endswith("/upload.ps1") and got[3:] == list(args), "how PowerShell was started: %s" % got
    assert "marker=" + c.marker in noted, "PowerShell was not given the upload.ps1 beside the start file: %s" % noted


def check_shell(tmp, name, shell):
    n = [0]

    def case(**kw):
        n[0] += 1
        return Case(tmp, shell, **kw)

    url = "https://github.com/PowerShell/PowerShell/releases/download/v%s/powershell-%s-%%s.tar.gz" % (VERSION, VERSION)

    # 1. PowerShell 7 is installed: it is started, on the upload.ps1 beside the file, with what the file was given,
    #    told not to report to Microsoft; its exit status is the file's; nothing is asked and nothing fetched
    for start in NAMES:
        c = case(name=start)
        c.pwsh(c.at("bin"), "installed")
        before = listing(c.tool), c.around()
        # (on Windows the test's own way into Git's shell eats a quote mark, so none is given there)
        odd = "it;s $HOME" if WINDOWS else "it's $HOME"
        code, out, noted = c.run("-Setup", "two words", odd)
        assert code == 0 and "the stand-in for PowerShell ran" in out and "Fetch" not in out, "%s: %d %s" % (start, code, out)
        started(noted, c, "installed", "-Setup", "two words", odd)
        code, out, noted = c.run(JLG_FAKE_EXIT="3")
        assert code == 3 and not c.fetched(), "the exit status of PowerShell is not the file's: %d" % code
        assert (listing(c.tool), c.around()) == before, "a plain start changed something"
        code, out, noted = c.run(cwd=c.tool)   # ... and from its own folder
        started(noted, c, "installed")
    # ... in each of the usual places, when the list of places for programs does not name it
    for place in USUAL + ("home/.dotnet/tools",):
        c = case()
        c.pwsh(c.at("home/.dotnet/tools") if place.startswith("home") else c.at("root", *place.split("/")), place)
        code, out, noted = c.run()
        assert code == 0 and "Fetch" not in out, "PowerShell in %s: %d %s" % (place, code, out)
        started(noted, c, place)
    # ... and the one that was fetched into this folder before; an installed one comes first
    c = case()
    c.pwsh(os.path.join(c.tool, "powershell-" + VERSION), "fetched before")
    code, out, noted = c.run("-Setup")
    assert code == 0 and "Fetch" not in out and not c.fetched(), "the one in its own folder: %d %s" % (code, out)
    started(noted, c, "fetched before", "-Setup")
    c.pwsh(c.at("root/usr/bin"), "installed")
    started(c.run()[2], c, "installed")
    c = case()
    c.pwsh(os.path.join(c.tool, "powershell-7.6.0"), "an older one")   # (a later version of this file may name a newer PowerShell)
    started(c.run()[2], c, "an older one")

    # 2. none is there: it says what it would fetch, from where, how big and into which folder, for this system and chip.
    #    Without a yes nothing is fetched and nothing is changed, and it says how to install PowerShell oneself
    for machine, system in MACHINES:
        for said in ("n\n", "\n", "", "no thanks\n", "maybe\n"):
            c = case(machine=machine)
            c.archive(system)
            before = listing(c.tool), c.around()
            code, out, noted = c.run(said=said)
            what = "%s, answered %r" % (machine, said)
            assert code == 2 and not noted and not c.fetched(), "%s: %d %s" % (what, code, out)
            assert "needs PowerShell 7" in out and "What:   powershell-%s-%s.tar.gz (about 70 MB" % (VERSION, system) in out, "%s:\n%s" % (what, out)
            assert "From:   " + url % system in out and re.search(r"Where:  .*/powershell-%s\n" % re.escape(VERSION), out), "%s:\n%s" % (what, out)
            assert "no password" in out and "Nothing was fetched, and nothing was changed." in out, "%s:\n%s" % (what, out)
            page = "install-powershell-on-macos" if machine[0] == "Darwin" else "linux-overview"
            assert "https://learn.microsoft.com/powershell/scripting/install/" + page in out, "%s:\n%s" % (what, out)
            assert ("this Mac" in out) == (machine[0] == "Darwin"), "%s:\n%s" % (what, out)
            assert (listing(c.tool), c.around()) == before, what + ": a no changed something"
            if machine != MACHINES[0][0]:
                break   # (every answer on one machine, a plain no on all of them)

    # 3. a yes, and what arrives is not what Microsoft published (the real file knows Microsoft's fingerprints, and the
    #    test's archive is not Microsoft's): it is deleted, nothing of it is unpacked or started, and that is said
    for machine, system in MACHINES[:1] + MACHINES[4:5]:
        c = case(machine=machine)
        digest = c.archive(system, good=False)
        before = listing(c.tool), c.around()
        code, out, noted = c.run(said="y\n")
        assert code == 2 and not noted and len(c.fetched()) == 1, "a wrong file: %d %s" % (code, out)
        assert "NOT what Microsoft published" in out and digest in out and PINNED[system.replace("-", "_")] in out, "a wrong file:\n" + out
        assert "nothing of it was unpacked or started" in out and (listing(c.tool), c.around()) == before, "a wrong file left something behind:\n%s" % sorted(listing(c.tool))
    # ... nor a file that arrives empty, or not at all
    c = case()
    c.archive()
    io.open(c.at("net", "powershell-%s-linux-x64.tar.gz" % VERSION), "wb").close()
    before = listing(c.tool)
    code, out, noted = c.run(said="y\n")
    assert code == 2 and not noted and "could not be fetched" in out and listing(c.tool) == before, "an empty file: %d %s" % (code, out)
    code, out, noted = c.run(said="y\n", JLG_FAKE_FAIL="1")
    assert code == 2 and not noted and "could not be fetched" in out and listing(c.tool) == before, "no internet: %d %s" % (code, out)

    # 4. a yes, and the right file: unpacked into this folder and nowhere else, "pwsh" made a program, started; the
    #    next start asks nothing and fetches nothing
    for machine, system in MACHINES:
        for said in ("y\n", "Y\n", "yes\n"):
            c = case(machine=machine)
            c.archive(system)
            around = c.around()
            code, out, noted = c.run("-Setup", said=said)
            what = "%s, answered %r" % (machine, said)
            assert code == 0 and "is in this folder now" in out, "%s: %d %s" % (what, code, out)
            started(noted, c, "fetched", "-Setup")
            line = c.fetched()
            assert len(line) == 1 and line[0].endswith(" " + url % system) and "--fail" in line[0] and "--proto =https" in line[0] and "--proto-redir =https" in line[0], "%s: how curl was called: %s" % (what, line)
            inside = listing(c.tool)
            want = {"powershell-%s%s" % (VERSION, os.sep), os.path.join("powershell-" + VERSION, "pwsh"), os.path.join("powershell-" + VERSION, "Modules") + os.sep,
                    os.path.join("powershell-" + VERSION, "Modules", "about.txt"), "upload.ps1"} | set(NAMES)
            assert set(inside) == want, "%s: what is in the folder afterwards: %s" % (what, sorted(inside))
            assert c.around() == around, what + ": something was written outside the start file's own folder"
            if not WINDOWS:
                assert os.access(os.path.join(c.tool, "powershell-" + VERSION, "pwsh"), os.X_OK), "pwsh was not made a program"
            code, out, noted = c.run()
            assert code == 0 and "Fetch" not in out and len(c.fetched()) == 1, "%s, the next start: %d %s" % (what, code, out)
            started(noted, c, "fetched")
            if machine != MACHINES[4][0]:
                break   # (every yes on one machine, a plain y on all of them)
    # ... what an earlier try left lying about is cleared away first
    c = case()
    c.archive()
    script(os.path.join(c.tool, "powershell-%s.new" % VERSION, "junk.txt"), "left over\n", 0o644)
    c.pwsh(os.path.join(c.tool, "powershell-%s.new" % VERSION), "half unpacked")   # never started: nobody knows how much of it is there
    script(os.path.join(c.tool, "powershell-%s" % VERSION, "half.txt"), "left over\n", 0o644)
    script(os.path.join(c.tool, "powershell-%s-linux-x64.tar.gz.part" % VERSION), "left over\n", 0o644)
    code, out, noted = c.run(said="y\n")
    assert code == 0 and "needs PowerShell 7" in out, "after a try that broke off: %d %s" % (code, out)
    started(noted, c, "fetched")
    assert not [f for f in listing(c.tool) if "junk" in f or "half" in f or ".part" in f or ".new" in f], sorted(listing(c.tool))
    # ... with wget where there is no curl, and with each program that can work out a fingerprint, alone
    c = case(fetchers=("wget",))
    c.archive()
    code, out, noted = c.run(said="y\n")
    assert code == 0 and os.path.exists(c.at("log", "wget.txt")), "with wget: %d %s" % (code, out)
    started(noted, c, "fetched")
    alone = [h for h in HASHERS if tool(h)]
    assert alone, "this computer has none of %s: the tests cannot fetch anything" % (HASHERS,)
    for h in alone:
        c = case(hashers=(h,))
        c.archive()
        code, out, noted = c.run(said="y\n")
        assert code == 0, "with %s alone: %d %s" % (h, code, out)
        started(noted, c, "fetched")
        c = case(hashers=(h,))
        c.archive(good=False)
        code, out, noted = c.run(said="y\n")
        assert code == 2 and not noted and "NOT what Microsoft published" in out, "a wrong file, with %s alone: %d %s" % (h, code, out)

    # 5. what it cannot do: no program to fetch with, none to check with, a chip Microsoft has no archive for
    c = case(fetchers=())
    c.archive()
    before = listing(c.tool)
    code, out, noted = c.run(said="y\n")
    assert code == 2 and not noted and "Neither curl nor wget" in out and listing(c.tool) == before, "nothing to fetch with: %d %s" % (code, out)
    c = case(hashers=())
    c.archive()
    before = listing(c.tool)
    code, out, noted = c.run(said="y\n")
    assert code == 2 and not noted and "cannot be checked" in out and "nothing of it was unpacked or started" in out and listing(c.tool) == before, "nothing to check with: %d %s" % (code, out)
    for machine in (("Linux", "riscv64", ""), ("Darwin", "ppc", "")):
        c = case(machine=machine)
        before = listing(c.tool)
        code, out, noted = c.run(said="y\n")
        assert code == 2 and not noted and not c.fetched() and "nothing it could fetch" in out and "learn.microsoft.com" in out and listing(c.tool) == before, "%s: %d %s" % (machine, code, out)

    # 6. another system altogether, and the file without the program beside it: it says so, and starts nothing
    c = case(machine=("MINGW64_NT-10.0-26100", "x86_64", ""))
    c.pwsh(c.at("bin"), "installed")
    code, out, noted = c.run()
    assert code == 2 and not noted and "This file is for a Mac and for Linux" in out, "another system: %d %s" % (code, out)
    c = case(ps1=False)
    c.pwsh(c.at("bin"), "installed")
    code, out, noted = c.run()
    assert code == 2 and not noted and "upload.ps1 has to be beside it" in out, "the file alone: %d %s" % (code, out)

    # 7. PowerShell that does not start: said, with what it usually is on Linux
    for machine, icu in ((("Linux", "x86_64", ""), True), (("Darwin", "arm64", ""), False)):
        c = case(machine=machine)
        c.pwsh(c.at("bin"), "installed")
        code, out, noted = c.run(JLG_FAKE_EXIT="127")
        assert code == 127 and "did not start, or broke off" in out and ("libicu" in out) == icu, "PowerShell that does not start: %d %s" % (code, out)

    if not WINDOWS:
        # 8. as a double-click starts it: the file itself, by its first line
        c = case()
        c.pwsh(c.at("bin"), "installed")
        code, out, noted = c.run("-Setup", direct=True)
        assert code == 0, "started by its first line: %d %s" % (code, out)
        started(noted, c, "installed", "-Setup")
        # 9. a folder that cannot be written to: said before anything is asked
        if os.geteuid() != 0:
            c = case()
            c.archive()
            os.chmod(c.tool, 0o555)
            try:
                code, out, noted = c.run(said="y\n")
            finally:
                os.chmod(c.tool, 0o755)
            assert code == 2 and not noted and not c.fetched() and "cannot be written to" in out, "a folder that cannot be written to: %d %s" % (code, out)
        # 10. in a window (a terminal): it stays to be read. On Linux it waits for Enter, which ends it; a Mac's window
        #     says it can be closed, and the file ends by itself
        for machine, words in ((("Linux", "x86_64", ""), "Press Enter to end."), (("Darwin", "arm64", ""), "You can close this window now.")):
            c = case(machine=machine)
            c.pwsh(c.at("bin"), "installed")
            out = in_a_window(c, waits=machine[0] != "Darwin")
            assert "the stand-in for PowerShell ran" in out and words in out, "in a window, %s:\n%s" % (machine[0], out)
    return n[0]


def check_switch_files(tmp, shell):
    """ "Automatic sending on or off": it starts "Send my data" beside it with -Setup, and does nothing else."""
    n = [0]

    def case(**kw):
        n[0] += 1
        return Case(tmp, shell, also=SWITCH, **kw)

    # 11. under each of its two names: PowerShell is started once, on the upload.ps1 beside it, with -Setup and nothing
    #     else, whatever the file itself was given; its exit status is the file's; nothing is changed
    for start in SWITCH:
        c = case(name=start)
        c.pwsh(c.at("bin"), "installed")
        before = listing(c.tool), c.around()
        code, out, noted = c.run()
        assert code == 0 and "the stand-in for PowerShell ran" in out and "Fetch" not in out, "%s: %d %s" % (start, code, out)
        started(noted, c, "installed", "-Setup")
        code, out, noted = c.run("-Auto", "-Watch", "more words")
        started(noted, c, "installed", "-Setup")
        code, out, noted = c.run(JLG_FAKE_EXIT="3")
        assert code == 3, "%s: the exit status of PowerShell is not the file's: %d" % (start, code)
        assert (listing(c.tool), c.around()) == before, start + ": a plain start changed something"
        code, out, noted = c.run(cwd=c.tool)   # ... and from its own folder
        started(noted, c, "installed", "-Setup")
    # 12. with only one of the two "Send my data" files beside it: that one is used
    for only in NAMES:
        c = case(name=SWITCH[0])
        os.remove(os.path.join(c.tool, [x for x in NAMES if x != only][0]))
        c.pwsh(c.at("bin"), "installed")
        started(c.run()[2], c, "installed", "-Setup")
    #     ... and with a "Send my data" file of version 1.4.1 or older beside them, as when this version was unzipped over
    #     that one's folder: a file by its old name is not what is started, and alone with upload.ps1 it is not enough
    old = ("Send my data.command", "Send my data.sh")
    for there in (True, False):
        c = case(name=SWITCH[0])
        for x in old:
            script(os.path.join(c.tool, x), "#!/bin/sh\necho \"the old file was started\"\nexit 9\n")
        if not there:
            for x in NAMES:
                os.remove(os.path.join(c.tool, x))
        c.pwsh(c.at("bin"), "installed")
        before = listing(c.tool), c.around()
        code, out, noted = c.run()
        assert "the old file was started" not in out and (listing(c.tool), c.around()) == before, "old and new names side by side: %d %s" % (code, out)
        if there:
            started(noted, c, "installed", "-Setup")
        else:
            assert code == 2 and not noted and "cannot work alone" in out, "the old names alone: %d %s" % (code, out)
    # 13. alone, as when it is started inside the zip: it says so, starts nothing and changes nothing
    for ps1, starts in ((False, True), (True, False)):
        c = case(name=SWITCH[0], ps1=ps1)
        if not starts:
            for x in NAMES:
                os.remove(os.path.join(c.tool, x))
        c.pwsh(c.at("bin"), "installed")
        before = listing(c.tool), c.around()
        code, out, noted = c.run()
        assert code == 2 and not noted and "cannot work alone" in out and "Nothing was changed." in out, "the file alone: %d %s" % (code, out)
        assert (listing(c.tool), c.around()) == before, "the file alone changed something"
    # 14. no PowerShell here: "Send my data" asks whether to fetch it, as ever; a no changes nothing
    c = case(name=SWITCH[0])
    c.archive()
    before = listing(c.tool), c.around()
    code, out, noted = c.run(said="n\n")
    assert code == 2 and not noted and not c.fetched() and "needs PowerShell 7" in out and "Nothing was fetched, and nothing was changed." in out, "no PowerShell: %d %s" % (code, out)
    assert (listing(c.tool), c.around()) == before, "a no changed something"
    if not WINDOWS:
        # 15. as a double-click starts it: the file itself, by its first line; and in a window, which stays to be read
        c = case(name=SWITCH[1])
        c.pwsh(c.at("bin"), "installed")
        code, out, noted = c.run(direct=True)
        assert code == 0, "started by its first line: %d %s" % (code, out)
        started(noted, c, "installed", "-Setup")
        for machine, words in ((("Linux", "x86_64", ""), "Press Enter to end."), (("Darwin", "arm64", ""), "You can close this window now.")):
            c = case(machine=machine, name=SWITCH[0])
            c.pwsh(c.at("bin"), "installed")
            out = in_a_window(c, waits=machine[0] != "Darwin")
            assert "the stand-in for PowerShell ran" in out and words in out, "in a window, %s:\n%s" % (machine[0], out)
            c = case(machine=machine, name=SWITCH[0], ps1=False)
            out = in_a_window(c, waits=machine[0] != "Darwin")
            assert "cannot work alone" in out and words in out, "alone in a window, %s:\n%s" % (machine[0], out)
    return n[0]


def check_line(tmp, shell):
    """The one line the system runs at sign-in when automatic sending is on. Its words: the program, PowerShell, the
    file that starts it, that file's link, and then what the part that stays is told."""
    line = re.search(r"(?m)^\$EntryLine = '([^']+)'\r?$", io.open(os.path.join(SRC, "upload.ps1"), encoding="ascii", newline="").read()).group(1)
    # (on Windows the test's own way into Git's shell eats a quote mark, so none is given there)
    top = os.path.join(tmp, "the line & more (x)" if WINDOWS else "the line & 'more' (x)")
    log = os.path.join(top, "log")
    os.makedirs(log)
    disk = os.path.join(top, "a disk")   # the folder the program's folder lies in
    f, p = os.path.join(disk, "the program", "upload.ps1"), os.path.join(top, "power shell", "pwsh")
    a, b = os.path.join(top, "set up", "one.plist"), os.path.join(top, "set up", "wants", "two")

    def lay():
        script(f, "# marker: the line\n", 0o644)
        script(p, PWSH.replace("WHICH", "the line's"))
        script(a, "a\n", 0o644)
        script(b, "b\n", 0o644)
        if os.path.exists(os.path.join(log, "pwsh.txt")):
            os.remove(os.path.join(log, "pwsh.txt"))

    def run():
        keep = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR")
        e = {k: v for k, v in os.environ.items() if k.upper() in keep}   # the system starts it without a window's settings
        e.update(PATH=os.path.dirname(tool("rm")) if WINDOWS else "/usr/bin:/bin", JLG_FAKE_LOG=unix(log), JLG_FAKE_EXIT="7")
        words = ["-State", "some where/notes of mine.txt", "-Pace", "1,1,2,6,3"]
        r = subprocess.run([shell, "-c", line, "sh", unix(f), unix(p), unix(a), unix(b)] + words, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=300, env=e, cwd=top, stdin=subprocess.DEVNULL)
        noted = io.open(os.path.join(log, "pwsh.txt"), encoding="utf-8").read().splitlines() if os.path.exists(os.path.join(log, "pwsh.txt")) else []
        return r.returncode, (r.stdout or "") + (r.stderr or ""), noted, words

    # the program is there: PowerShell is started on it with -Watch and what the line was given, told not to report to
    # Microsoft, and not told that a start file started it; its exit status is the line's; nothing is taken away
    lay()
    code, out, noted, words = run()
    got = [l[4:] for l in noted if l.startswith("arg=")]
    assert code == 7 and got == ["-NoProfile", "-File", unix(f), "-Watch"] + words, "the line, with the program there: %d %s\n%s" % (code, got, out)
    assert "telemetry=1" in noted and "update=Off" in noted and "launcher=" in noted and "marker=the line" in noted, "the line, what PowerShell was told: %s" % noted
    assert os.path.exists(a) and os.path.exists(b), "the line took its file away although the program is there"
    # the program is gone: the file that started the line goes, and its link; nothing is started
    lay()
    os.remove(f)
    code, out, noted, words = run()
    assert code == 0 and not noted and not os.path.exists(a) and not os.path.exists(b) and os.path.exists(p), "the line, with the program gone: %d %s %s" % (code, noted, out)
    # the program's folder is gone (deleted, or moved away), and the folder it lay in holds something else: the same
    lay()
    shutil.rmtree(os.path.dirname(f))
    script(os.path.join(disk, "something else.txt"), "else\n", 0o644)
    code, out, noted, words = run()
    assert code == 0 and not noted and not os.path.exists(a) and not os.path.exists(b), "the line, with the program's folder gone: %d %s %s" % (code, noted, out)
    # the disk the program lies on is away, and the folder it is hung into is there, empty: nothing is started and
    # nothing is taken away, so that the next sign-in, with the disk there, starts it again
    shutil.rmtree(disk)
    lay()
    shutil.rmtree(os.path.dirname(f))
    assert os.listdir(disk) == [], "the test's own folder is not empty"
    code, out, noted, words = run()
    assert code == 0 and not noted and os.path.exists(a) and os.path.exists(b), "the line, with the disk away and its folder empty: %d %s %s" % (code, noted, out)
    # ... and the same when nothing of the disk is there, not even that folder
    os.rmdir(disk)
    code, out, noted, words = run()
    assert code == 0 and not noted and os.path.exists(a) and os.path.exists(b), "the line, with the disk away: %d %s %s" % (code, noted, out)
    # the disk is there again: started as before
    lay()
    code, out, noted, words = run()
    assert code == 7 and "marker=the line" in noted and os.path.exists(a) and os.path.exists(b), "the line, with the disk there again: %d %s %s" % (code, noted, out)
    # only PowerShell is gone: nothing is started and nothing is taken away
    lay()
    os.remove(p)
    code, out, noted, words = run()
    assert code != 0 and not noted and os.path.exists(a) and os.path.exists(b), "the line, with PowerShell gone: %d %s %s" % (code, noted, out)
    shutil.rmtree(top)


def in_a_window(c, waits):
    """Starts the file with a terminal as its input and output, and gives what the terminal showed.
    waits=True, as on Linux, where a window that a double-click opened closes with the program: the file says "Press
    Enter" and has to wait for it. A second after it said so it must still be running; then Enter is pressed, and it
    has to end. waits=False, as on a Mac, whose Terminal keeps the window: the file says that the window can be
    closed, and has to end by itself. No key is pressed there.
    (Until 1.4.0's second round on GitHub, Enter was pressed after a Mac's words too. A file that has said those is
    done, and a Mac answers a key for a terminal that nobody holds any more with "Input/output error". Whether the
    file had ended by then was a matter of a moment; on the Mac with Intel's chip it had, once.)"""
    import pty, select, time
    keep = ("TMPDIR", "LANG", "LC_ALL")
    e = {k: v for k, v in os.environ.items() if k in keep}
    e.update(PATH=c.at("bin") + os.pathsep + c.at("farm"), HOME=c.at("home"), JLG_TEST_ROOT=c.at("root"), JLG_FAKE_S=c.machine[0],
             JLG_FAKE_M=c.machine[1], JLG_FAKE_ARM=c.machine[2], JLG_FAKE_LOG=c.at("log"), JLG_FAKE_NET=c.at("net"))
    master, slave = pty.openpty()
    p = subprocess.Popen([c.shell, os.path.join(c.tool, c.name)], stdin=slave, stdout=slave, stderr=slave, env=e, cwd=c.at("elsewhere"), close_fds=True)
    os.close(slave)
    out, said, pressed, end = b"", None, False, time.time() + 120
    shown = lambda: out.decode("utf-8", "replace")
    try:
        while time.time() < end:
            ready = select.select([master], [], [], 0.2)[0]
            if ready:
                try:
                    data = os.read(master, 4096)
                except OSError:
                    data = b""
                if not data:
                    break   # nobody holds the terminal any more: the file has ended
                out += data
            if waits and not pressed and b"Press Enter" in out:
                if said is None:
                    said = time.time()
                elif time.time() - said >= 1:   # it waits: a second later it is still there, and takes the key
                    assert p.poll() is None, "the file said \"Press Enter\" and ended by itself, without waiting for the key:\n" + shown()
                    try:
                        os.write(master, b"\n")
                    except OSError as x:
                        raise AssertionError("the file said \"Press Enter\", and a second later nobody held the terminal to take the key (%s): it did not wait:\n%s" % (x, shown()))
                    pressed = True
            if p.poll() is not None and not ready:
                break
        try:
            p.wait(timeout=10)
            ended = True
        except subprocess.TimeoutExpired:
            ended = False
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
        os.close(master)
    if waits:
        assert pressed or b"Press Enter" not in out, "the file said \"Press Enter\" and ended by itself, without waiting for the key:\n" + shown()
        assert ended, "the file did not end within two minutes%s:\n%s" % (" though Enter was pressed" if pressed else ", and never said \"Press Enter\"", shown())
    else:
        assert ended, "the file did not end by itself within two minutes (no key is pressed here: a Mac's window is only said to be closable):\n" + shown()
    return shown()


def check():
    """Runs the tests with every shell that is here. Gives one line that says what was run."""
    start = io.open(os.path.join(SRC, NAMES[0]), "rb").read()
    assert start == io.open(os.path.join(SRC, NAMES[1]), "rb").read(), "the two start files are not the same file"
    assert b"\r" not in start and start.startswith(b"#!/bin/sh\n"), "a start file needs Unix line ends and #!/bin/sh as its first line"
    text = start.decode("ascii")
    assert dict(re.findall(r"(?m)^SUM_(\w+)=([0-9a-f]{64})$", text)) == PINNED, "the start file's four fingerprints are not Microsoft's for PowerShell " + VERSION
    assert re.search(r"(?m)^PS_VERSION=%s$" % re.escape(VERSION), text), "the start file names another PowerShell than " + VERSION
    for word in ("sudo", "su -", "/etc/", "chown"):   # it asks for no password and changes nothing of the system
        assert word not in text, "the start file says %r" % word
    switch = io.open(os.path.join(SRC, SWITCH[0]), "rb").read()
    assert switch == io.open(os.path.join(SRC, SWITCH[1]), "rb").read(), "the two \"Automatic sending on or off\" files are not the same file"
    assert b"\r" not in switch and switch.startswith(b"#!/bin/sh\n") and all(c < 128 for c in switch), "\"Automatic sending on or off\" needs Unix line ends, plain ASCII and #!/bin/sh as its first line"
    for word in ("sudo", "su -", "/etc/", "chown", "curl", "wget", "rm "):   # it starts "Send my data" and does nothing else
        assert word not in switch.decode("ascii"), "\"Automatic sending on or off\" says %r" % word
    found = shells()
    if not found:
        return "start file: its text checked; NOT RUN: no sh here (on Windows, Git's own is used)"
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="jlg-start-"))
    try:
        counts = []
        for name, shell in found:
            for file in (NAMES[0], SWITCH[0]):
                r = subprocess.run([shell, "-n", os.path.join(SRC, file)], capture_output=True, text=True)
                assert r.returncode == 0, "%s cannot read \"%s\":\n%s" % (name, file, r.stderr)
            try:
                folders = check_shell(os.path.join(tmp, name), name, shell) + check_switch_files(os.path.join(tmp, name), shell)
                check_line(os.path.join(tmp, name), shell)
            except AssertionError as e:   # said once more with where it was
                raise AssertionError("FAILED in the part \"start\", with the shell %s (%s) on %s:\n%s" % (name, shell, sys.platform, e))
            except Exception:   # the test itself stopped: said with the shell too, which the error alone does not name
                raise AssertionError("FAILED in the part \"start\", with the shell %s (%s) on %s: the test itself stopped:\n%s"
                                     % (name, shell, sys.platform, traceback.format_exc().rstrip()))
            counts.append("%d folders with %s" % (folders, name))
        return ("start file tests passed: %s (\"Send my data\", \"Automatic sending on or off\" and the line the system runs at sign-in; "
                "stand-ins for uname, curl, wget and PowerShell; nothing fetched)" % ", ".join(counts))
    finally:
        for d, dirs, files in os.walk(tmp):   # (a folder a test shut may be left shut when it failed)
            try:
                os.chmod(d, 0o755)
            except OSError:
                pass
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    print(check())
