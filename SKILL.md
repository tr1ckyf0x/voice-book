---
name: voice-book
description: Turn a Russian e-book (an epub, or just its title when a home library is set up) into an audiobook read by a narrator voice from a voice pack - characters acted with different voices, numbers and foreign words written out, scanning defects repaired, every phrase checked by speech recognition, one M4B with chapters and cover for Apple Books. Runs an F5-TTS engine on the user's GPU host, now or overnight. Use whenever someone wants a book, a chapter or any long Russian text voiced, narrated or made into an audiobook, or asks about a voicing already running, even if they name neither the voice nor the format. Triggers include «озвучь книгу», «озвучь главу», «сделай аудиокнигу», «тем же голосом», «поставь книгу на ночь», «что там с озвучкой», "voice this book", "make an audiobook".
---

# Voicing a book

The speech model is the easy part. What makes a reading sound right is the preparation: who says each
line, how "ВОГ-25" is spoken, where a chapter starts. Do that carefully, then let the host work alone
for hours.

You cannot hear the result. You have recognition errors and voice similarity, not taste: say so, and ask
the user to listen before a whole night is spent on a new kind of book.

A voice pack may hold the voice of a real person. Voice books only for what the user has the right to do,
normally private listening; do not publish the audio or the pack. The packer labels files as synthesised:
"(ИИ)" in the file name and in the title that players show, and a note in the tags. Keep the mark when you rename or copy a file.

## Where things are

- Settings of this machine: `~/.config/voice-book/config`. `VOICE_HOST` is the GPU host (`local` when it is
  this machine), `VOICE_NAME` the default voice pack, `VOICE_BACKUP` an always-on host for copies,
  `BOOK_LIBRARY` a home library. Read it first. If it does not exist, follow `README.md`.
- This skill: `scripts/` run here, `engine/` is copied to the host by `voice.sh deploy`, which also brings the
  descriptions of the voices to `~/.config/voice-book/voices/<PACK>.json`.
- On the host: `~/book-voices/engine`, `voices/<PACK>`, `books/<slug>`.
- Work folder here: one per book, for example `./work/<slug>`. Keep it out of the skill.

If the host does not answer, ask the user to turn it on. Extracting, casting and building need no host.

## Decide up front

Ask only what the user has not said:

- **Which chapters.** For a first book of an author offer one chapter first: about 10 minutes of work, and wrong
  casting or names show up at once. "The first chapter" of a book with a prologue is ambiguous: voice both.
- **When.** One chapter: now. A whole book takes about a third of its length (13 hours of audio: 4 hours). Offer the
  night if the user has not said; the GPU is free and electricity is often cheaper.
- **Where.** `~/Downloads` by default.

## Steps

1. **Get the epub.** A file from the user, or `scripts/library.py search "Автор Название"` and
   `scripts/library.py get ID work/<slug>/book.epub`. When nothing is found, search the title alone: libraries
   disagree about authors. An fb2 is no better when the epub was made from it.

2. **Extract.** `scripts/extract.py BOOK.epub WORK` writes `book.json`, the cover, `chapters/NNN.txt` and
   `to_say.txt`. Read the chapter list in `book.json` and correct it by hand: `author` as "Имя Фамилия",
   `title`, `series`, `say` (what is spoken before the chapter) and `title` of each chapter. Delete chapters nobody
   wants to hear, such as book lists and adverts, from `chapters`; the ids of the others stay.

3. **Write out what cannot be read.** `to_say.txt` lists digits, Latin letters, abbreviations and words that look
   broken by a line break, with their context. Put each into `spoken.json` as
   `{"text in the book": "Russian words"}`, in the right case and gender:
   `"1986 года": "тысяча девятьсот восемьдесят шестого года"`, `"«ВОГ-25»": "«вог двадцать пять»"`,
   `"Don't shoot": "Доунт шут"`. Spell abbreviations as they are said: `"СВД": "эс-вэ-дэ"`. Keys are plain text,
   match whole words and apply to the whole book. Write capitals for emphasis in lower case.

4. **Cast the dialogue.** Read `references/casting.md`. Each chapter gets `cast/NNN.json` with the *name* of the
   speaker of every paragraph marked `*`. Only then map names to voices in `characters.json`, once for the whole
   book, using the descriptions of the pack. Names first is what keeps a character in one voice when several
   agents work in parallel.

5. **Build.** `scripts/build.py WORK [ID...]` refuses to write anything while a line has no speaker, a speaker has
   no voice, or digits and Latin letters are left. Fix what it lists and run it again. Do not get round a message
   by editing `phrases/`.

6. **Check the stresses.** `scripts/voice.sh stress WORK` lists the words the engine has to guess (3 minutes for a
   novel): `?` is not in the dictionary, `ё` was chosen by context. Read the whole list. It is also the best finder of
   scanning errors, because a misspelt word is in no dictionary. Correct through `spoken.json` with `+` before the
   stressed vowel (`"замок в двери": "зам+ок в двери"`) or with `ё`, then build again. Names are wrong most often;
   when you do not know how a name is stressed, ask the user.

7. **Start.** `scripts/voice.sh deploy` (safe to repeat), then
   `scripts/voice.sh start WORK <slug> [--at 00:01 [--from YYYY-MM-DD]] [ID...]`. It runs under systemd on the host: this computer may
   sleep or go away. With `--at` the host may also be switched off in between: the timer is a file on disk and fires
   every night at that time until the book is done, then removes itself. A night cut short continues with the
   unfinished chapter the next night. Nothing starts by day by itself, because someone may be using the GPU. The host
   must be on at that time, so say it to the user.
   `voice.sh now <slug>` starts a scheduled book at once and keeps its timer as a safety net; `voice.sh stop <slug>` cancels.
   For a whole book by day prefer `start … --at 00:01` followed by `now`: a plain `start` does not continue after a shutdown.
   A chapter voiced earlier is kept, so a full run after a trial chapter does not repeat it. To voice a chapter again,
   for example after a change of casting, first delete `books/<slug>/out/NNN` and `out/NNN.wav` on the host.

   **Several books:** `voice.sh queue WORK <slug>` for each, in the order they should be voiced. The queue starts at once, by day
   too, and goes on every night at 00:01 after a shutdown. A book may be added while another is voiced, so prepare the next ones
   meanwhile. `voice.sh queue` shows the list, `stop <slug>` takes a book out, `stop queue` pauses it, `now queue` continues.

8. **Report while it runs.** `scripts/voice.sh status <slug>` shows the steps, the number of finished chapters and the
   suspicious phrases. Tell the user what is done, what runs now and when the file is expected.

9. **Deliver.** `scripts/voice.sh fetch <slug> ~/Downloads` copies the M4B and compares checksums. When the host is off
   it takes the copy from `VOICE_BACKUP`. Report the length, the number of chapters and the suspicious phrases with
   their times. `status` leaves out phrases where Whisper only wrote a number in digits; judge the rest by comparing the
   written and the heard text: one changed letter in a short cry is nothing, a different second half of a sentence is a
   defect.

## Repairs

- **Garbled phrase:** long sentences are split before voicing and bad phrases are voiced again in pieces. If one
  still survives, reword its punctuation through `spoken.json` and voice the chapter again.
- **Lines of two people in one paragraph** (`— Вы первый? — Да.`): `scripts/split.py`.
- **Speech that lost its dash,** usually the first paragraph of a chapter: give it a speaker in `cast/NNN.json`
  although it has no `*`; the builder restores the dash.
- **A failed run:** `status` names the step, `out/*.log` on the host the reason. Start the same command again.
- **Out of video memory:** something else uses the GPU. The engine needs about 6 GB, and its queue lock only knows
  about other books. Check `nvidia-smi`, and do not start recognition or training next to it.
- **Never rename or move a folder on the host while a job runs in it.** That once cut a 13 hour book at the ninth hour
  while ffmpeg reported success. `pack_m4b.py` now checks the length.

## Voices

`references/voice-pack.md` describes a pack, how to add a reference clip for a character and what is known about
training a new narrator. `voices/<PACK>/README.md` on the host says how that pack was made.
