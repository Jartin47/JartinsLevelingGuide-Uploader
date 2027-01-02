"""Makes the zip of a release from a commit, and reads it back.

    python tests/release_zip.py <folder to write it into> [commit]      (the commit: HEAD when none is named)

The zip has to be made by git ("git archive"), not by a zip program on Windows: a Mac and Linux start "Mac - Send
my data.command", "Linux - Send my data.sh" and the two "Automatic sending on or off" files beside them only when they are
marked as programs, and only git's zip carries that mark out of the repository. It also keeps every file's line ends byte for byte, as .gitattributes tells it.
The zip is named JartinsLevelingGuide-Uploader-<version>.zip and holds one folder, JartinsLevelingGuide-Uploader.
Nothing is published by this: it writes one file and says what is in it.
"""
import io, os, re, subprocess, sys, zipfile

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = "JartinsLevelingGuide-Uploader/"
START_FILES = ("Mac - Send my data.command", "Linux - Send my data.sh", "Mac - Automatic sending on or off.command", "Linux - Automatic sending on or off.sh")
FILES = ("Windows - Send my data.cmd", "Windows - Automatic sending on or off.cmd") + START_FILES + ("upload.ps1", "README.txt", "LICENSE")


def make(out, commit="HEAD"):
    def git(*args):
        r = subprocess.run(["git", "-C", SRC] + list(args), capture_output=True)
        assert r.returncode == 0, "git %s: %s" % (" ".join(args), r.stderr.decode("utf-8", "replace"))
        return r.stdout

    version = re.search(r"(?m)^\$Version = '(\d+\.\d+\.\d+)'", git("show", commit + ":upload.ps1").decode("ascii")).group(1)
    path = os.path.join(out, "JartinsLevelingGuide-Uploader-%s.zip" % version)
    # (every file as it is in the commit, whatever this computer's git is set to do with line ends)
    data = git("-c", "core.autocrlf=false", "archive", "--format=zip", "--prefix=" + FOLDER, commit, "--", *FILES)
    lines = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [i.filename for i in z.infolist() if not i.filename.endswith("/")]
        assert sorted(names) == sorted(FOLDER + f for f in FILES), "the zip holds %s" % names
        for f in FILES:
            info = z.getinfo(FOLDER + f)
            text, program = z.read(info), (info.external_attr >> 16) & 0o111 == 0o111
            assert text == git("show", "%s:%s" % (commit, f)), f + " is not in the zip byte for byte"
            if f in START_FILES:
                assert b"\r" not in text and info.create_system == 3 and program, f + " needs Unix line ends and the mark of a program"
            elif f != "LICENSE":
                assert b"\n" not in text.replace(b"\r\n", b""), f + " needs Windows line ends"
            lines.append("  %-41s %7d bytes, %s line ends%s" % (f, len(text), "Windows" if b"\r\n" in text else "Unix", ", marked as a program" if program else ""))
        first = z.read(FOLDER + "README.txt").decode("ascii").splitlines()[0]
        assert first.endswith("version " + version), "README.txt names another version than upload.ps1: " + first
    io.open(path, "wb").write(data)
    return path, version, lines


if __name__ == "__main__":
    if len(sys.argv) < 2 or not os.path.isdir(sys.argv[1]):
        sys.exit(__doc__)
    path, version, lines = make(sys.argv[1], *sys.argv[2:3])
    print("Version %s: %s" % (version, path))
    print("\n".join(lines))
