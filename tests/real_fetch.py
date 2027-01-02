"""The start file for a Mac and for Linux, for real: it fetches PowerShell 7 from Microsoft's release on github.com,
checks it against the fingerprint it carries, unpacks it and starts it. Then the tests of the script are run once
more, with the PowerShell that was just fetched. On a machine that has no PowerShell of its own, automatic sending
with the system's own tools (tests/real_auto.py) is run with the fetched one too.

    python3 tests/run.py real-fetch

This is the one test that reaches the internet (github.com, about 70 MB), so it is never run unless it is named.
It is meant for GitHub's machines, which run it at every push: on a Mac with Apple's chip, a Mac with Intel's,
Linux on x64 and Linux on arm64, so each of the four fingerprints in the start file is tried against the real file.
Everything it fetches goes into a temporary folder that is deleted at the end. It needs a Mac or Linux.
"""
import io, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
VERSION = "7.7.1"
# what the start file may call, and nothing else: so a PowerShell this machine has is not found, and one is fetched
TOOLS = ("uname", "sysctl", "dirname", "sed", "tr", "rm", "mkdir", "mv", "chmod", "tar", "gzip", "curl", "wget", "sha256sum", "shasum", "openssl", "perl")
STAND_IN = """# stands in for upload.ps1: says which PowerShell runs it and how it was started, and looks at nothing
Write-Host ('edition=' + [string]$PSVersionTable.PSEdition)
Write-Host ('version=' + [string]$PSVersionTable.PSVersion)
Write-Host ('telemetry=' + $env:POWERSHELL_TELEMETRY_OPTOUT)
Write-Host ('update=' + $env:POWERSHELL_UPDATECHECK)
Write-Host ('launcher=' + $env:JLG_LAUNCHER)
Write-Host ('told=' + $env:JLG_PWSH)
Write-Host ('args=' + ($args -join '|'))
exit 7
"""


def listing(top):
    out = set()
    for d, dirs, files in os.walk(top):
        out.update(os.path.relpath(os.path.join(d, f), top) for f in files + dirs)
    return out


def size(top):
    return sum(os.path.getsize(os.path.join(d, f)) for d, dirs, files in os.walk(top) for f in files if not os.path.islink(os.path.join(d, f)))


def check():
    assert os.name != "nt", "the real fetch needs a Mac or Linux (the start file is for those)"
    mac = sys.platform == "darwin"
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="jlg-fetch-"))
    try:
        tool = os.path.join(tmp, "Jartin's Uploader (new)")
        os.makedirs(tool)
        for d in ("farm", "root", "home", "elsewhere"):
            os.makedirs(os.path.join(tmp, d))
        for n in ("Linux - Send my data.sh", "Mac - Send my data.command"):
            shutil.copy2(os.path.join(SRC, n), os.path.join(tool, n))
        io.open(os.path.join(tool, "upload.ps1"), "w", encoding="ascii", newline="\n").write(STAND_IN)
        for n in TOOLS:
            if shutil.which(n):
                os.symlink(shutil.which(n), os.path.join(tmp, "farm", n))
        e = {k: v for k, v in os.environ.items() if k in ("TMPDIR", "LANG", "LC_ALL")}
        e.update(PATH=os.path.join(tmp, "farm"), HOME=os.path.join(tmp, "home"), JLG_TEST_ROOT=os.path.join(tmp, "root"))
        # a Mac starts the .command by its first line, as a double-click does; Linux is told "sh"
        start = [os.path.join(tool, "Mac - Send my data.command")] if mac else ["/bin/sh", os.path.join(tool, "Linux - Send my data.sh")]

        def run(said, env=e):
            r = subprocess.run(start + ["one", "two words"], input=said, capture_output=True, encoding="utf-8", errors="replace",
                               timeout=1800, env=env, cwd=os.path.join(tmp, "elsewhere"))
            return r.returncode, (r.stdout or "") + (r.stderr or "")

        def ran(out, what):
            for line in ("edition=Core", "version=" + VERSION, "telemetry=1", "update=Off", "launcher=2", "args=one|two words",
                         "told=" + os.path.join(tool, "powershell-" + VERSION, "pwsh")):   # the start file says which PowerShell it started
                assert line in out.splitlines(), "%s: PowerShell did not say %r:\n%s" % (what, line, out)

        # a no: nothing is fetched and nothing is changed
        before = listing(tmp)
        code, out = run("n\n")
        assert code == 2 and "Nothing was fetched, and nothing was changed." in out and listing(tmp) == before, "a no: %d\n%s" % (code, out)
        # a yes: fetched, checked, unpacked into the start file's own folder, and started
        code, out = run("y\n")
        assert code == 7 and "is in this folder now, and it is what Microsoft published." in out, "the fetch: ended with %d\n%s" % (code, out)
        ran(out, "the fetch")
        kind = [l for l in out.splitlines() if l.startswith("  What:   ")][0].split()[1]
        home = os.path.join(tool, "powershell-" + VERSION)
        assert os.access(os.path.join(home, "pwsh"), os.X_OK), "pwsh is not there, or is not marked as a program"
        inside = {n.split(os.sep)[0] for n in listing(tool)}
        assert inside == {"Linux - Send my data.sh", "Mac - Send my data.command", "upload.ps1", "powershell-" + VERSION}, "what is in the folder afterwards: %s" % sorted(inside)
        for d in ("root", "elsewhere", "farm"):
            assert not [n for n in listing(os.path.join(tmp, d)) if d != "farm" or n not in TOOLS], "something was written into " + d
        unpacked = size(home) / 1e6
        # (the start file says "about 200 MB once it is unpacked" before it asks)
        assert 120 < unpacked < 320, "PowerShell takes %d MB unpacked: the start file and README.txt say about 200 MB" % unpacked
        # PowerShell keeps small files of its own in the home folder. They are listed here so that the README can name them.
        own = sorted(n for n in listing(os.path.join(tmp, "home")) if os.path.isfile(os.path.join(tmp, "home", n)))
        # the next start asks nothing and needs no internet: without curl and wget it still runs
        for n in ("curl", "wget"):
            if os.path.lexists(os.path.join(tmp, "farm", n)):
                os.remove(os.path.join(tmp, "farm", n))
        code, out = run("")
        assert code == 7 and "Fetch" not in out, "the next start: %d\n%s" % (code, out)
        ran(out, "the next start")

        # the tests of the script itself, with this PowerShell
        parts = ["files", "sending", "combat", "places", "systems", "auto"]
        if not shutil.which("pwsh"):   # this machine has no PowerShell of its own: the system's own tools start the fetched one
            parts.append("real-auto")
        again = subprocess.run([sys.executable, os.path.join(HERE, "run.py")] + parts,
                               capture_output=True, encoding="utf-8", errors="replace", timeout=3600,
                               env=dict(os.environ, JLG_POWERSHELL=os.path.join(home, "pwsh")))
        text = (again.stdout or "") + (again.stderr or "")
        assert again.returncode == 0, "FAILED: the tests with the PowerShell that was fetched (%s):\n%s" % (" ".join(parts), text)
        return ("real fetch passed: %s fetched from Microsoft's release, checked, unpacked (%d MB) and started by the start file; "
                "files PowerShell left in the home folder: %s\n%s" % (kind, unpacked, ", ".join(own) or "none", text.rstrip()))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    print(check())
