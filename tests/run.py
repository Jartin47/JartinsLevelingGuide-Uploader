"""Runs the tests of the uploader.

    python tests/run.py                  everything that can be run here
    python tests/run.py start combat     only these parts

The parts: start (the start files for a Mac and Linux, with stand-ins, in every shell that is here), and the parts
of tests/uploader_tests.py, which run the real script: files, sending, finding, combat, places, background, systems,
auto, names.
"background" is automatic sending on Windows, as players use it today, and can be run alone:
    python tests/run.py background
"auto" is automatic sending on a Mac and on Linux, with stand-ins for the system's own tools (tests/stand_ins.py).
"places" also runs the program as it was released before (1.4.0), and "background" and "auto" update version 1.4.1 to
this one. git has to give those from this repository's own history, and the old start files for "names" too: in a copy
without that history (a zip of the files, a shallow clone) these parts fail and say so.
Two more parts are never run unless they are named, and are for GitHub's machines: real-fetch (tests/real_fetch.py),
which fetches PowerShell from Microsoft's release on github.com, and real-auto (tests/real_auto.py), which has the
system's own launchd or systemd start the part that stays, for the user who runs it.

A part that fails says which part, which system's rules, which PowerShell on which system, which step, and what the
program wrote. The first failure ends the run. Only where the environment says JLG_TESTS_GO_ON=1 (GitHub's workflow
does) the run goes on after a failure: what comes after a failed part is run as well, the run still ends as failed,
and its last lines name every failure. Where JLG_TESTS_FAILURES names a file, such a run writes those names into it
too, so that the workflow's last step can say them for all of its steps together.

The PowerShell that runs the script is named by the environment variable JLG_POWERSHELL (a name or a whole path);
without it, it is Windows PowerShell on Windows and "pwsh" elsewhere. On Windows the tests are meant to be run
twice, once with each: the script has to be the same program under both.

Nothing here reaches the internet (real-fetch aside), reads this computer's own game or leaves a program running,
and nothing but real-auto touches anything outside the tests' own temporary folders.
"""
import io, os, sys, time, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness, start_file_tests, uploader_tests


def main(argv):
    only = [a.lower() for a in argv]
    known = ("start", "real-fetch", "real-auto") + uploader_tests.PARTS
    if [a for a in only if a not in known]:
        print("The parts are: " + ", ".join(known))
        return 2
    began = time.time()
    say = lambda text: print(text, flush=True)
    failed = []   # in a run that goes on after a failure: the name of each, a line

    def stage(name, run):
        """One part of the whole. Where the run does not go on after a failure this is nothing but run()."""
        if not harness.go_on():
            return run()
        try:
            return run()
        except harness.Failed as e:   # the part went on after its own failures, and names each
            say(str(e))
            failed.extend(e.names)
        except AssertionError as e:
            say("FAILED in %s:\n%s" % (name, e))
            failed.append("%s (%s): %s" % (name, harness.place(e.__traceback__), (str(e).strip().splitlines() or [""])[0][:300]))
        except Exception as e:
            say("FAILED in %s: the test itself stopped:\n%s" % (name, traceback.format_exc().rstrip()))
            failed.append("%s (%s): the test itself stopped: %s: %s" % (name, harness.place(e.__traceback__), type(e).__name__, str(e)[:300]))
        say("  The run goes on (JLG_TESTS_GO_ON=1).")
        return None

    if not only or "start" in only:
        stage("the start files' tests", lambda: say(start_file_tests.check()))
    if "real-fetch" in only:
        import real_fetch
        stage("real-fetch", lambda: say(real_fetch.check()))
    if "real-auto" in only:
        import real_auto
        stage("real-auto", lambda: say(real_auto.check(say=say)))
    rest = [a for a in only if a in uploader_tests.PARTS]
    if not only or rest:
        if not harness.powershell():
            print("NOT RUN: there is no PowerShell here (%s). Install it, or name one with JLG_POWERSHELL."
                  % (os.environ.get("JLG_POWERSHELL") or ("powershell.exe" if harness.WINDOWS else "pwsh")))
            return 1
        print("The script is run by %s (%s %s)." % ((harness.powershell(),) + harness.edition()), flush=True)
        stage("the uploader's tests", lambda: print(uploader_tests.check(only=rest or None, say=say).text))
    print("All of it took %d s." % (time.time() - began))
    if failed:
        print("\nFAILED: %d failure(s) in this run (python tests/run.py %s). It went on after each; what each one said stands above.\n%s"
              % (len(failed), " ".join(only), "\n".join("  %d. %s" % (i + 1, f) for i, f in enumerate(failed))), flush=True)
        told = os.environ.get("JLG_TESTS_FAILURES")
        if told:
            with io.open(told, "a", encoding="utf-8") as f:
                f.write("".join("python tests/run.py %s: %s\n" % (" ".join(only), x) for x in failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
