#!/usr/bin/env bash
set -euo pipefail

media="$(cd "$(dirname "$0")" && pwd)/media"
limit=20

for video in "$media"/demo-*.webm; do
  [ -e "$video" ] || continue
  name="${video%.webm}"
  duration=$(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$video")
  speed=$(awk -v d="$duration" -v l="$limit" 'BEGIN { s = d / l; printf "%.3f", (s < 1 ? 1 : s) }')
  width=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$video")
  scale=$(( width > 960 ? 960 : width ))
  filters="setpts=PTS/${speed},fps=12,scale=${scale}:-2:flags=lanczos"
  ffmpeg -y -v error -i "$video" -an -vf "$filters" -c:v libx264 -pix_fmt yuv420p -movflags +faststart "$name.mp4"
  ffmpeg -y -v error -i "$video" -vf "${filters},split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" "$name.gif"
  rm "$video"
  printf '%s.gif %s\n' "$(basename "$name")" "$(du -h "$name.gif" | cut -f1)"
done
