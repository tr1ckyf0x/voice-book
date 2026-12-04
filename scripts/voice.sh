#!/bin/bash
# Control the voicing host. Settings: ~/.config/voice-book/config (see README.md).
#   voice.sh deploy                                      copy the engine to the host, install it when it is missing, fetch voice descriptions
#   voice.sh stress WORK_DIR                             words whose stress or ё the engine guesses, with the stress it will use
#   voice.sh start WORK_DIR SLUG [--at HH:MM [--from YYYY-MM-DD]] [ID...]
#                                                        send a built book and start it now, or every night at HH:MM until it is done, not before the date
#   voice.sh now SLUG                                    start a scheduled book at once; its timer stays in case the run is cut short
#   voice.sh queue [WORK_DIR SLUG]                       add a built book to the end of the queue and run the queue; without arguments show it
#                                                        books are voiced strictly in order; "queue" also works as a SLUG for now and stop
#   voice.sh status SLUG                                 progress, next start and suspicious phrases
#   voice.sh stop SLUG                                   stop it and remove the timer; finished chapters are kept
#   voice.sh fetch SLUG DEST_DIR                         copy finished M4B files here and compare checksums
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd); ROOT=book-voices; cmd=$1; shift || true
get() { PYTHONPATH="$HERE/scripts" PYTHONDONTWRITEBYTECODE=1 python3 -c "import sys; from settings import setting; print(setting(sys.argv[1], ''))" "$1"; }
HOST=$(get VOICE_HOST); BACKUP=$(get VOICE_BACKUP); HOST=${HOST:-local}

on() { if [ "$HOST" = local ]; then (cd && bash -c "$1" < /dev/null); else ssh -n -o BatchMode=yes -o ConnectTimeout=10 "$HOST" "bash -c $(printf %q "$1")"; fi; }
put() { local last=${!#}; if [ "$HOST" = local ]; then rsync -rt "${@:1:$#-1}" "$HOME/$last"; else rsync -rt "${@:1:$#-1}" "$HOST:$last"; fi; }
slug_ok() { [[ $1 =~ ^[a-z0-9-]+$ ]] || { echo "the slug may hold only a-z, 0-9 and -"; exit 1; }; }
built() { [ -d "$1/phrases" ] || { echo "no phrases/ in $1, run build.py first"; exit 1; }; }
USERD='export XDG_RUNTIME_DIR=/run/user/$(id -u)'
send() { on "mkdir -p $ROOT/books/$2"; shopt -s nullglob; put --delete "$1/phrases" "$1/book.json" "$1"/cover.* "$ROOT/books/$2/"; }
nightly() {  # NAME HH:MM COMMAND [CONDITION]: unit files on disk survive a shutdown of the host; the timer fires every night until the work is done, then switches itself off
  local U; U=$(mktemp -d)
  printf '%s\n' "[Unit]" "Description=Voice: $1" "[Service]" "Type=oneshot" "TimeoutStartSec=infinity" ${4:+"$4"} "ExecStart=%h/$ROOT/engine/$3" "ExecStartPost=/usr/bin/systemctl --user disable --now voice-$1.timer" > "$U/voice-$1.service"
  printf '%s\n' "[Unit]" "Description=Start voice-$1 every night at $2 until it is done" "[Timer]" "OnCalendar=*-*-* $2:00" "AccuracySec=10s" "[Install]" "WantedBy=timers.target" > "$U/voice-$1.timer"
  on "mkdir -p .config/systemd/user"; put "$U/voice-$1.service" "$U/voice-$1.timer" .config/systemd/user/; rm -rf "$U"
  on "$USERD; systemctl --user daemon-reload; systemctl --user enable --now voice-$1.timer; systemctl --user list-timers voice-$1.timer --no-pager | sed -n '2s/^/next start: /p'; loginctl show-user \$USER -p Linger | grep -q yes || echo 'WARNING: the timer dies at logout, run on the host: loginctl enable-linger'"
}

case $cmd in
deploy)
  on "mkdir -p $ROOT/engine $ROOT/voices $ROOT/books"
  put --exclude __pycache__ "$HERE/engine/" "$HERE/scripts/booktext.py" "$ROOT/engine/"
  on "chmod +x $ROOT/engine/*.sh; [ -x $ROOT/engine/venv/bin/python ] || $ROOT/engine/setup.sh"
  mkdir -p ~/.config/voice-book/voices
  for v in $(on "ls $ROOT/voices"); do on "cat $ROOT/voices/$v/descriptions.json" > ~/.config/voice-book/voices/"$v.json" && echo "voice pack $v"; done ;;
stress)
  work=${1%/}; built "$work"; d=stress-check/$(basename "$(cd "$work" && pwd)" | tr -cd 'A-Za-z0-9_-'); on "mkdir -p $ROOT/$d"; put --delete "$work/phrases" "$ROOT/$d/"
  on "cd $ROOT/engine && HF_HOME=\$PWD/hf nice -n 19 venv/bin/python stress.py ../$d/phrases 2> ../$d/errors.txt || { tail -5 ../$d/errors.txt; exit 1; }" ;;
start)
  work=${1%/}; slug=$2; shift 2; slug_ok "$slug"; built "$work"; at=""; [ "$1" = --at ] && { at=$2; shift 2; }
  from=""; [ "$1" = --from ] && { from=$2; shift 2; }
  send "$work" "$slug"
  if [ -z "$at" ]; then
    on "$USERD; systemctl --user disable --now voice-$slug.timer 2> /dev/null; systemctl --user reset-failed voice-$slug-now.service 2> /dev/null; systemd-run --user --unit=voice-$slug-now --setenv=PATH=\$PATH --setenv=HOME=\$HOME \$HOME/$ROOT/engine/book.sh $slug $*"
  else
    [[ $at =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || { echo "--at needs HH:MM"; exit 1; }
    cond=""; if [ -n "$from" ]; then
      [[ $from =~ ^20[0-9][0-9]-(0[1-9]|1[0-2])-([0-2][0-9]|3[01])$ ]] || { echo "--from needs YYYY-MM-DD"; exit 1; }
      cond="ExecCondition=/bin/sh -c 'test \$\$(date +%%Y%%m%%d) -ge ${from//-/}'"   # an earlier night is skipped, the timer stays
    fi
    nightly "$slug" "$at" "book.sh $slug $*" "$cond"; [ -z "$from" ] || echo "nights before $from are skipped"
  fi ;;
queue)
  if [ $# -gt 0 ]; then
    work=${1%/}; slug=$2; slug_ok "$slug"; built "$work"; send "$work" "$slug"
    on "cd $ROOT; touch queue.txt; flock queue.txt sh -c 'grep -qx $slug queue.txt || echo $slug >> queue.txt'"
    nightly queue 00:01 queue.sh; on "$USERD; systemctl --user start --no-block voice-queue.service"
  fi
  on "$USERD; cd $ROOT; echo \"queue: \$(systemctl --user is-active voice-queue.service)\"; shopt -s nullglob; while read -r s; do p=(books/\$s/phrases/*.json); v=(books/\$s/out/*/log.json); echo \"\$s: \${#v[@]} of \${#p[@]} chapters, \$(tail -qn1 books/\$s/status.txt 2> /dev/null || echo waiting)\"; done < <(cat queue.txt 2> /dev/null)" ;;
now)
  slug_ok "$1"; on "$USERD; systemctl --user start --no-block voice-$1.service; sleep 5; systemctl --user is-active voice-$1.service; tail -2 $ROOT/books/$1/status.txt" ;;
status)
  slug_ok "$1"; on "$(cat <<X
cd $ROOT/books/$1 || exit 1; $USERD; shopt -s nullglob; date; cat status.txt 2> /dev/null || echo 'not started yet'
p=(phrases/*.json); v=(out/*/log.json); w=(out/[0-9][0-9][0-9].wav); echo "chapters voiced: \${#v[@]} of \${#p[@]}, assembled: \${#w[@]}"
echo "running: \$(systemctl --user is-active voice-$1.service voice-$1-now.service voice-queue.service | paste -sd/)"; systemctl --user list-timers voice-$1.timer --no-pager | sed -n '2s/^\\(.\\)/next start: \\1/p'; sed -n 's/.*-ge \\([0-9]*\\).*/not before \\1/p' ~/.config/systemd/user/voice-$1.service 2> /dev/null
r=(out/*.report.txt); [ \${#r[@]} -gt 0 ] && grep -H '^[0-9]*:[0-9]' "\${r[@]}" | sed 's#out/##; s#.report.txt##' | head -60
m=(result/*.m4b); [ \${#m[@]} -gt 0 ] && ls -lh "\${m[@]}"; exit 0
X
)" ;;
stop)
  slug_ok "$1"  # a queued book leaves the queue, and the queue goes on with the next one; "stop queue" keeps the list
  on "$USERD; cd $ROOT; grep -qsx $1 queue.txt && flock queue.txt sed -i '/^$1\$/d' queue.txt && systemctl --user try-restart --no-block voice-queue.service; true"
  on "$USERD; systemctl --user disable --now voice-$1.timer 2> /dev/null; systemctl --user stop voice-$1.service voice-$1-now.service 2> /dev/null; rm -f .config/systemd/user/voice-$1.service .config/systemd/user/voice-$1.timer; systemctl --user daemon-reload; echo 'stopped, finished chapters are kept'" ;;
fetch)
  slug_ok "$1"; mkdir -p "$2"; dir=$ROOT/books/$1/result
  if on true 2> /dev/null; then
    if [ "$HOST" = local ]; then rsync -rt "$HOME/$dir/" "$2/"; else rsync -rt "$HOST:$dir/" "$2/"; fi; sums=$(on "cd $dir && sha256sum *.m4b")
  elif [ -n "$BACKUP" ]; then
    echo "$HOST is off, taking the copy from $BACKUP"; rsync -rt "$BACKUP/books/$1/" "$2/"
    if [[ $BACKUP == *:* ]]; then sums=$(ssh -n -o BatchMode=yes "${BACKUP%%:*}" "cd '${BACKUP#*:}/books/$1' && sha256sum *.m4b"); else sums=$(cd "$BACKUP/books/$1" && sha256sum *.m4b); fi
  else echo "$HOST is off"; exit 1; fi
  sha() { if command -v sha256sum > /dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
  while read -r sum f; do if [ "$(sha "$2/$f")" = "$sum" ]; then echo "OK $2/$f"; else echo "DAMAGED $2/$f"; fi; done <<< "$sums" ;;
*) sed -n 2,13p "$0"; exit 1 ;;
esac
