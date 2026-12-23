#!/usr/bin/env bash
# Publishes a GitHub release when the integration's manifest has a new version: HACS shows that name, and a commit without one.
# An app version that leaves the integration alone gets none, or HACS would ask for a restart of Home Assistant for nothing.
set -euo pipefail

notes() { awk -v heading="## $1" '/^## /{on = $0 == heading; next} on' kindle_household/CHANGELOG.md; }

if [ "${1:-}" = notes ]; then notes "$2"; exit; fi

version=$(python3 -c "import json; print(json.load(open('custom_components/kindle_household/manifest.json'))['version'])")
if git rev-parse -q --verify "refs/tags/$version" >/dev/null; then
  git diff --quiet "$version" HEAD -- custom_components || { echo "::error::The integration changed after $version. Give its manifest the app's new version, or HACS will not offer the change."; exit 1; }
  echo "$version is released already"; exit
fi
notes "$version" | gh release create "$version" --target "$(git rev-parse HEAD)" --title "$version" --notes-file -
