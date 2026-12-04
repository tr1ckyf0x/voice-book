# voice-book

A [Claude Code](https://claude.com/claude-code) skill that turns a Russian e-book into an audiobook: one M4B with chapters and cover, read by a narrator voice that acts the characters out. You ask for a book; Claude prepares the text and casts the dialogue, your GPU host voices it, overnight if you like.

What it takes care of:

- chapters, parts, covers and scanning defects of epub files;
- numbers, abbreviations and foreign words written out as they are spoken;
- who says each line, and which voice that character gets;
- stress marks (RUAccent) with a list of every guessed word to check;
- tempo and pauses of the narrator;
- every phrase recognised by Whisper and compared with the text, bad ones voiced again;
- jobs that survive a closed laptop and a host that is switched off in between.

**No voice comes with it.** You need a voice pack: F5-TTS weights and reference clips, described in [references/voice-pack.md](references/voice-pack.md). Use your own voice, a consenting speaker, or what private use allows where you live. Do not publish a cloned voice of someone who did not agree, and do not present the result as a recording.

## Requirements

- This computer: macOS or Linux, Python 3.10+, `rsync`, `ssh`, Claude Code.
- GPU host: Linux with systemd, an NVIDIA card with 8 GB or more and a CUDA 13 driver, `ffmpeg`, `python3`. It may be the same computer. Tested on an RTX 4070 SUPER: 13 hours of audio in about 4 hours.
- On the host, a Python environment with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and the `large-v3` model already downloaded: `~/asr/venv`, plus `~/asr/env.sh` that exports what it needs (`HF_HOME`, `LD_LIBRARY_PATH`). Another place: `ASR_ENV`.

## Install

```bash
git clone https://github.com/tr1ckyf0x/voice-book ~/.claude/skills/voice-book
```

Write the settings of this computer to `~/.config/voice-book/config`:

```
VOICE_HOST=gpu-box
VOICE_NAME=MyNarrator
VOICE_BACKUP=nas:backups/book-voices
BOOK_LIBRARY=https://books.example.org
```

| Key | Meaning |
|---|---|
| `VOICE_HOST` | SSH name of the GPU host, or `local` when it is this computer. Key login is required |
| `VOICE_NAME` | Default voice pack, a folder in `~/book-voices/voices` on the host |
| `VOICE_BACKUP` | Optional `host:folder` for a copy of every finished book. The GPU host reads it from its own config. On the backup host itself write the plain absolute path |
| `BOOK_LIBRARY` | Optional home library server with `/?q=QUERY` and `/download/ID.epub` |

Put your voice pack into `~/book-voices/voices/<NAME>` on the host and install the engine (about 8 GB):

```bash
~/.claude/skills/voice-book/scripts/voice.sh deploy
```

Then ask Claude: «озвучь первую главу этой книги», «поставь книгу на ночь», «что там с озвучкой?».

## Layout

| Path | What |
|---|---|
| `SKILL.md`, `references/` | Instructions for Claude |
| `scripts/` | Text side, runs on your computer: `library.py`, `extract.py`, `check_cast.py`, `split.py`, `build.py`, `voice.sh` |
| `engine/` | Speech side, copied to the GPU host |
| `tests/` | `python3 -m unittest discover -s tests` |

## License

MIT for this repository. The tools it runs keep their own licenses, among them [F5-TTS](https://github.com/SWivid/F5-TTS) (code MIT, published weights CC-BY-NC-4.0), [RUAccent](https://github.com/Den4ikAI/ruaccent), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [WeSpeaker](https://github.com/wenet-e2e/wespeaker). A voice made from non-commercial weights stays non-commercial.
