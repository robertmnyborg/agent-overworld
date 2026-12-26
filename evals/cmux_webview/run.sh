#!/usr/bin/env bash
# The phone page in a Mac copy of cmux's iPhone web view, with cmux's bars drawn in pink.
# Needs evals/test_server.py running. Usage: run.sh <folder for pictures> [steps.json]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; out="${1:?folder for pictures}"; mkdir -p "$out"
app="$out/Shell.app/Contents"; mkdir -p "$app/MacOS"; cp "$here/Info.plist" "$app/"
sdk="$(xcrun --sdk macosx --show-sdk-path)"; ios="$sdk/System/iOSSupport"
xcrun swiftc -swift-version 5 -target arm64-apple-ios17.0-macabi -sdk "$sdk" -Fsystem "$ios/System/Library/Frameworks" \
  -I "$ios/usr/lib/swift" -L "$ios/usr/lib/swift" "$here/main.swift" -o "$app/MacOS/Shell"
codesign -s - -f "$out/Shell.app" 2>/dev/null
URL="http://127.0.0.1:${PORT:-7718}/m" STEPS="${2:-$here/steps.json}" OUT="$out" "$app/MacOS/Shell"
