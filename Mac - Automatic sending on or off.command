#!/bin/sh
# Jartin's Leveling Guide: automatic sending and the combat numbers, on or off, on a Mac and on Linux.
#
# It asks whether to send new data by itself after you play, and whether to send numbers from the combat log
# too, and sets both. A no ends what is running in the background at once, and takes away again what was set up
# to start it at sign-in.
#
# This file does none of that itself. It starts "Send my data" in this folder and tells it to ask those two
# questions (-Setup). What is sent, and what is set up where, is written in README.txt and at the top of
# upload.ps1, both in this folder.
#
# "Mac - Automatic sending on or off.command" (a Mac starts it with a double-click) and
# "Linux - Automatic sending on or off.sh" (for Linux) are the same file under two names.

here=$(cd "$(dirname "$0")" 2>/dev/null && pwd)
if [ -n "$here" ] && [ -f "$here/upload.ps1" ]; then
  for start in "Mac - Send my data.command" "Linux - Send my data.sh"; do
    if [ -f "$here/$start" ]; then
      exec /bin/sh "$here/$start" -Setup
    fi
  done
fi

echo "This file cannot work alone: upload.ps1 and \"Send my data\" have to be beside it. Nothing was changed."
echo "Unpack the whole zip into a folder, and start this file in that folder."
if [ -t 0 ] && [ -t 1 ]; then
  echo
  if [ "$(uname -s 2>/dev/null)" = Darwin ]; then
    echo "You can close this window now."
  else
    printf 'Press Enter to end. '
    read answer || true
  fi
fi
exit 2
