#!/bin/sh
# Jartin's Leveling Guide: send my data, on a Mac and on Linux.
#
# The program itself is upload.ps1 in this folder, the same script that runs on Windows. It is written in
# PowerShell, so this file finds PowerShell 7 and starts upload.ps1 with it. What is sent, and what is not, is
# written at the top of upload.ps1 and in README.txt, both in this folder.
#
# PowerShell 7 is Microsoft's own program, and free. If it is on this computer, this file uses it. If it is not,
# this file offers to fetch it from Microsoft's releases on github.com into this folder, and nowhere else. It
# asks first. It checks what arrived against the fingerprints below before it unpacks or starts anything of it.
# It asks for no password and installs nothing: delete this folder and all of it is gone.
#
# "Mac - Send my data.command" (a Mac starts it with a double-click) and "Linux - Send my data.sh" (for Linux)
# are the same file under two names.

PS_VERSION=7.7.1
# The SHA-256 fingerprints of Microsoft's four archives of that version, as "hashes.sha256" among the files of
# the release lists them: https://github.com/PowerShell/PowerShell/releases/tag/v7.7.1
SUM_osx_arm64=3f52dfa9246041c054f5014f43662e0823c25ad4a0e61401c878ad15b7863e27
SUM_osx_x64=d81d48109194f69b072c2bb518d6adabb5d9b5e7e29df81f1356ab426fb84d90
SUM_linux_x64=a65a8c81e51dbc4d4f492c737b0a0c635444107748bfb470b04819932dde79eb
SUM_linux_arm64=e406d329edfec0a7c14b97acfce69c58365a4c709c8b682f1b4f71c0988d8ea1
SIZE="about 70 MB, and about 200 MB once it is unpacked"

# PowerShell 7 tells Microsoft that it was started, and looks for a newer version of itself, unless it is told
# not to. It is told not to.
POWERSHELL_TELEMETRY_OPTOUT=1
POWERSHELL_UPDATECHECK=Off
JLG_LAUNCHER=2   # upload.ps1 sees by this that a start file by its new name started it (up to version 1.4.1 it was 1)
export POWERSHELL_TELEMETRY_OPTOUT POWERSHELL_UPDATECHECK JLG_LAUNCHER

sys=
chip=
where="this computer"
case "$(uname -s 2>/dev/null)" in
  Darwin) sys=osx; where="this Mac" ;;
  Linux) sys=linux ;;
esac
case "$(uname -m 2>/dev/null)" in
  arm64 | aarch64) chip=arm64 ;;
  x86_64 | amd64) chip=x64 ;;
esac
# A Mac with Apple's chip answers "x86_64" to a program that was itself built for Intel's.
if [ "$sys" = osx ] && [ "$chip" = x64 ] && [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then chip=arm64; fi

# The end of every way through this file. A window that a double-click opened stays to be read.
finish() {
  if [ -t 0 ] && [ -t 1 ]; then
    echo
    if [ "$sys" = osx ]; then
      echo "You can close this window now."
    else
      printf 'Press Enter to end. '
      read answer || true
    fi
  fi
  exit "$1"
}

how_yourself() {
  echo "To install PowerShell 7 yourself, follow Microsoft's own page:"
  if [ "$sys" = osx ]; then
    echo "  https://learn.microsoft.com/powershell/scripting/install/install-powershell-on-macos"
  else
    echo "  https://learn.microsoft.com/powershell/scripting/install/linux-overview"
  fi
  echo "Then start this file again."
}

# The SHA-256 of a file in small letters, or nothing when this computer has no program to work it out with.
fingerprint() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum < "$1"
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 < "$1"
  elif command -v openssl >/dev/null 2>&1; then
    openssl dgst -sha256 -r < "$1"
  fi | sed 's/[^0-9A-Fa-f].*$//' | tr 'A-F' 'a-f'
}

if [ -z "$sys" ]; then
  echo "This file is for a Mac and for Linux. On Windows, start \"Windows - Send my data.cmd\" in this folder."
  finish 2
fi
here=$(cd "$(dirname "$0")" 2>/dev/null && pwd)
if [ -z "$here" ] || [ ! -f "$here/upload.ps1" ]; then
  echo "This file cannot work alone: upload.ps1 has to be beside it. Nothing was sent."
  echo "Unpack the whole zip into a folder, and start this file in that folder."
  finish 2
fi

# PowerShell 7: one that is installed comes first, also in the usual places when the system's list of places for
# programs does not name them; then the one this file fetched into this folder earlier.
root=${JLG_TEST_ROOT:-}   # for the tests: a folder that plays the top of the disk
ps=$(command -v pwsh 2>/dev/null)
if [ -z "$ps" ] || [ ! -x "$ps" ]; then
  ps=
  for p in "$root/usr/local/bin/pwsh" "$root/opt/homebrew/bin/pwsh" "$root/usr/local/microsoft/powershell/7/pwsh" \
    "$root/usr/bin/pwsh" "$root/opt/microsoft/powershell/7/pwsh" "$root/snap/bin/pwsh" "$HOME/.dotnet/tools/pwsh" \
    "$here/powershell-$PS_VERSION/pwsh" "$here"/powershell-*/pwsh; do
    case "$p" in
      *.new/pwsh) continue ;;   # what a fetch that broke off left half unpacked
    esac
    if [ -f "$p" ] && [ -x "$p" ]; then
      ps=$p
      break
    fi
  done
fi

if [ -z "$ps" ]; then
  echo "This program needs PowerShell 7, and it was not found on $where."
  if [ -z "$chip" ]; then
    echo "For this kind of computer ($(uname -m 2>/dev/null)) this file has nothing it could fetch."
    how_yourself
    finish 2
  fi
  if [ ! -w "$here" ]; then
    echo "This folder cannot be written to, so PowerShell cannot be fetched into it."
    how_yourself
    finish 2
  fi
  file="powershell-$PS_VERSION-$sys-$chip.tar.gz"
  url="https://github.com/PowerShell/PowerShell/releases/download/v$PS_VERSION/$file"
  dir="$here/powershell-$PS_VERSION"
  eval "want=\$SUM_${sys}_${chip}"
  echo "PowerShell 7 is Microsoft's own program, and free. This file can fetch it for you:"
  echo "  What:   $file ($SIZE)"
  echo "  From:   $url"
  echo "  Where:  $dir"
  echo "It goes into this folder and nowhere else. Nothing is installed, and no password is asked for. Deleting"
  echo "this folder removes it again. What arrives is checked against a fingerprint before it is unpacked."
  printf 'Fetch PowerShell 7 now? (y/n) '
  answer=
  read answer || answer=n
  case "$answer" in
    [yY]*) ;;
    *)
      echo "Nothing was fetched, and nothing was changed."
      how_yourself
      finish 2
      ;;
  esac

  part="$here/$file.part"
  rm -f "$part"
  echo
  echo "Fetching $file ..."
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --proto '=https' --proto-redir '=https' --progress-bar --output "$part" "$url"
    fetched=$?
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$part" "$url"
    fetched=$?
  else
    echo "Neither curl nor wget is on $where, so this file cannot fetch anything."
    how_yourself
    finish 2
  fi
  if [ "$fetched" -ne 0 ] || [ ! -s "$part" ]; then
    rm -f "$part"
    echo "It could not be fetched (is the internet working?). Nothing was changed."
    how_yourself
    finish 2
  fi

  got=$(fingerprint "$part")
  if [ -z "$got" ]; then
    rm -f "$part"
    echo "$where has no program to work out a fingerprint with (sha256sum, shasum or openssl), so what was fetched"
    echo "cannot be checked. It was deleted, and nothing of it was unpacked or started."
    how_yourself
    finish 2
  fi
  if [ "${#want}" -ne 64 ] || [ "$got" != "$want" ]; then
    rm -f "$part"
    echo "What arrived is NOT what Microsoft published. Its fingerprint is"
    echo "  $got"
    echo "and should be"
    echo "  $want"
    echo "It was deleted, and nothing of it was unpacked or started. Try again later. If it happens again, please"
    echo "tell the guide's author: https://github.com/Jartin47/JartinsLevelingGuide-Uploader/issues"
    finish 2
  fi

  rm -rf "$dir.new" "$dir"
  if mkdir "$dir.new" && tar -xzf "$part" -C "$dir.new" && [ -f "$dir.new/pwsh" ] && chmod +x "$dir.new/pwsh" && mv "$dir.new" "$dir"; then
    rm -f "$part"
    ps="$dir/pwsh"
    echo "PowerShell $PS_VERSION is in this folder now, and it is what Microsoft published."
    echo
  else
    rm -rf "$dir.new"
    rm -f "$part"
    echo "It could not be unpacked into this folder (is the disk full?). Nothing was started."
    how_yourself
    finish 2
  fi
fi

# upload.ps1 is told which PowerShell this is, by the name it was found under: what it sets up for automatic
# sending then starts the same one.
JLG_PWSH=$ps
export JLG_PWSH
"$ps" -NoProfile -File "$here/upload.ps1" "$@"
status=$?
case "$status" in
  126 | 127 | 132 | 133 | 134 | 135 | 136 | 139)
    echo
    echo "PowerShell ($ps) did not start, or broke off. Nothing more was done."
    if [ "$sys" = linux ]; then
      echo "On Linux it needs a few of the system's own libraries, ICU (libicu) among them. Most systems have them;"
      echo "where one is missing, the lines above name it, and the system's own way of installing programs adds it."
    fi
    ;;
esac
finish "$status"
