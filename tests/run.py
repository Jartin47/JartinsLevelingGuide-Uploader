"""Runs the tests of the uploader.

    python tests/run.py                  everything that can be run here
    python tests/run.py start combat     only these parts

The parts: start (the start files for a Mac and Linux, with stand-ins, in every shell that is here), and the parts
of tests/uploader_tests.py, which run the real script: files, sending, finding, combat, background, systems, auto.
"background" is automatic sending on Windows, as players use it today, and can be run alone:
    python tests/run.py background
"auto" is automatic sending on a Mac and on Linux, with stand-ins for the system's own tools (tests/stand_ins.py).
Two more parts are never run unless they are named, and are for GitHub's machines: real-fetch (tests/real_fetch.py),
which fetches PowerShell from Microsoft's release on github.com, and real-auto (tests/real_auto.py), which has the
system's own launchd or systemd start the part that stays, for the user who runs it.

A part that fails says which part, which system's rules, which PowerShell on which system, which step, and what the
program wrote.

The PowerShell that runs the script is named by the environment variable JLG_POWERSHELL (a name or a whole path);
without it, it is Windows PowerShell on Windows and "pwsh" elsewhere. On Windows the tests are meant to be run
twice, once with each: the script has to be the same program under both.

Nothing here reaches the internet (real-fetch aside), reads this computer's own game or leaves a program running,
and nothing but real-auto touches anything outside the tests' own temporary folders.
"""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness, start_file_tests, uploader_tests


def main(argv):
    only = [a.lower() for a in argv]
    known = ("start", "real-fetch", "real-auto") + uploader_tests.PARTS
    if [a for a in only if a not in known]:
        print("The parts are: " + ", ".join(known))
        return 2
    began = time.time()
    if not only or "start" in only:
        print(start_file_tests.check(), flush=True)
    if "real-fetch" in only:
        import real_fetch
        print(real_fetch.check(), flush=True)
    if "real-auto" in only:
        import real_auto
        print(real_auto.check(say=lambda text: print(text, flush=True)), flush=True)
    rest = [a for a in only if a in uploader_tests.PARTS]
    if not only or rest:
        if not harness.powershell():
            print("NOT RUN: there is no PowerShell here (%s). Install it, or name one with JLG_POWERSHELL."
                  % (os.environ.get("JLG_POWERSHELL") or ("powershell.exe" if harness.WINDOWS else "pwsh")))
            return 1
        print("The script is run by %s (%s %s)." % ((harness.powershell(),) + harness.edition()), flush=True)
        print(uploader_tests.check(only=rest or None, say=lambda text: print(text, flush=True)).text)
    print("All of it took %d s." % (time.time() - began))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
