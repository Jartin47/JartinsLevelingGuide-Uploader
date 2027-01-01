"""Runs the tests of the uploader.

    python tests/run.py                  everything that can be run here
    python tests/run.py start combat     only these parts

The parts: start (the start file for a Mac and Linux, with stand-ins, in every shell that is here), and the parts
of tests/uploader_tests.py, which run the real script: files, sending, finding, combat, background, systems.
One more part is never run unless it is named: real-fetch (tests/real_fetch.py), which fetches PowerShell from
Microsoft's release on github.com. It is for GitHub's machines.

The PowerShell that runs the script is named by the environment variable JLG_POWERSHELL (a name or a whole path);
without it, it is Windows PowerShell on Windows and "pwsh" elsewhere. On Windows the tests are meant to be run
twice, once with each: the script has to be the same program under both.

Nothing here reaches the internet (real-fetch aside), reads this computer's own game or leaves a program running.
"""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness, start_file_tests, uploader_tests


def main(argv):
    only = [a.lower() for a in argv]
    known = ("start", "real-fetch") + uploader_tests.PARTS
    if [a for a in only if a not in known]:
        print("The parts are: " + ", ".join(known))
        return 2
    began = time.time()
    if not only or "start" in only:
        print(start_file_tests.check(), flush=True)
    if "real-fetch" in only:
        import real_fetch
        print(real_fetch.check(), flush=True)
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
