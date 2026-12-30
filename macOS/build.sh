#!/bin/sh
# Build an ad-hoc signed app in a new directory. No BLE access or firmware writes.
set -eu
cd "$(dirname "$0")/.."
dest=build/Transfer.app/Contents
mkdir -p build
mkdir build/Transfer.app
mkdir -p "$dest/MacOS"
cp macOS/Info.plist "$dest/"
xcrun swiftc -O macOS/Transfer.swift -o "$dest/MacOS/Transfer"
codesign --force --sign - build/Transfer.app
codesign --verify --strict build/Transfer.app
printf '%s\n' 'Ready: build/Transfer.app'
