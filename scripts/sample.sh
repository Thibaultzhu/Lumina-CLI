#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
if [ ! -s .local/mock.mp4 ]; then
ffmpeg -v error -f lavfi -i 'testsrc2=size=640x360:rate=24:duration=3' -an -c:v libx264 -pix_fmt yuv420p -movflags +faststart .local/mock.mp4
fi
