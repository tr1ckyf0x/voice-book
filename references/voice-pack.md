# Voice packs

A pack is one narrator, a folder `~/book-voices/voices/<PACK>` on the host:

| File | What |
|---|---|
| `voice.json` | `name`, `model` (path of the weights inside the pack) and notes on how the model was made |
| `descriptions.json` | `{"author": "the narrator himself", "woman": "any woman or girl"}`: voice ids and whom they suit. `author` must exist. `X_loud` is used for shouted lines of `X` |
| `model/*.safetensors` | F5-TTS v1 Base weights with the EMA copy (`ema_model.*`), fine-tuned for Russian with `+` stress marks |
| `data/vocab.txt` | Tokenizer of those weights |
| `data/voices.json` | `{"author": {"wavs": ["data/voices/author.wav"], "texts": ["exact text of the clip"], "role": "n"}}`; `role` is `n` for narration and `s` for speech and picks the tempo |
| `data/tempo.json` | `{"n": {"char", "comma", "stop", "base"}, "s": {…}}`: seconds per character, per comma, per sentence end and a constant, fitted on clips of the narrator. The length of a phrase comes from here |
| `README.md` | Where the pack comes from and what it may be used for |

The pause lengths in `scripts/build.py` (`PAUSE`) were measured on one narrator and suit a calm reading.

## Adding a voice for a character

F5-TTS copies the manner of the reference clip, so choose the clip by manner, not only by timbre: 5 to 12 seconds, one
person, one mood, no music, 24 kHz mono WAV, cut in pauses. Add it to `data/voices.json` with its exact text and to
`descriptions.json`, run `voice.sh deploy`, and voice a few lines before using it for a book.

## Training a new narrator

Use recordings only with the right to do so: your own voice, a consenting speaker, or what private use allows where you
live. What is known from one narrator on a 12 GB RTX 4070 SUPER:

- Start from Russian F5-TTS weights that know stress marks. Their license applies to the result.
- Clips need exact text. Align recognised words with the e-text of the same book, keep only clips where every word
  matched, cut in real pauses, 1 to 14 seconds, and one role per clip: narration and character speech apart, because the
  model learns to continue a clip in the manner of its beginning.
- Put stress marks on the training texts with the same tool as at synthesis (`Stress` in `booktext.py`).
- 7 hours of one book and 10 epochs (22 minutes) gave nearly everything: similarity to the narrator on unseen phrases
  rose from 0.80 to 0.85, where the narrator himself scores 0.90. 30 hours from five books added 0.005.
- Reset the EMA counter of the starting checkpoint (`step` = 0). With the counter of a long pretraining the EMA copy
  hardly moves, and the result sounds like the base model.
- Batch 4000 frames takes almost all 12 GB.
- Keep some chapters out of the training and compare versions on them with recognition errors and voice similarity.
