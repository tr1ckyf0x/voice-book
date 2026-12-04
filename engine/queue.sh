#!/bin/bash
# queue.sh: voice the books named in queue.txt from top to bottom. A finished book leaves the list, a failed one is skipped until the next start.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
skip=()
while slug=$(grep -vxF -e '' "${skip[@]}" queue.txt 2> /dev/null | head -n 1) && [ -n "$slug" ]; do   # read again every time: books may be added while one is voiced
  if engine/book.sh "$slug"; then flock queue.txt sed -i "/^$slug\$/d" queue.txt; else skip+=(-e "$slug"); fi
done
[ ! -s queue.txt ]   # a failure here keeps the timer, so the next night tries again
