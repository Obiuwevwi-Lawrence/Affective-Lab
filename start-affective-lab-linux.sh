#!/bin/bash
# Run this file to set up and start Affective Lab.
cd "$(dirname "$0")" || exit 1
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js is not installed. Install the LTS version from https://nodejs.org/en/download"
  echo "(or with your package manager), then run this file again."
  exit 1
fi
exec node scripts/launch.js "$@"
