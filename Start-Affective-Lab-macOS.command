#!/bin/bash
# Double-click this file to set up and start Affective Lab.
cd "$(dirname "$0")" || exit 1
# Node.js installed from nodejs.org or Homebrew lives here
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js is not installed."
  echo "Please install the LTS version from nodejs.org, then double-click this file again."
  open "https://nodejs.org/en/download"
  read -r -p "Press Enter to close this window."
  exit 1
fi
node scripts/launch.js "$@"
read -r -p "Press Enter to close this window."
