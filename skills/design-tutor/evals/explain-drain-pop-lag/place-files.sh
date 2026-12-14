#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
fixture="$(cd "$here/../files" && pwd)"
cp -R "$fixture/." .
