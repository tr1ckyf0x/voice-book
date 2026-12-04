# Casting the dialogue

Goal: for every paragraph marked `*` in `chapters/NNN.txt`, the name of the person who speaks it. Voices come
later, in `characters.json`.

## How to split the work

A 600 thousand character novel has about 2000 speech paragraphs. Up to three chapters: cast them yourself. A
whole book: 3 or 4 agents in parallel on a mid-size model, with consecutive chapters each, about two minutes of
work. Before that, read the first chapter and write down for them who tells the story and the names,
nicknames and real names of the main characters.

## Brief for an agent

Fill in the brackets:

> Work fast: the user is waiting. Decide who speaks each dialogue line in chapters of a Russian novel ([title]),
> for a private text-to-speech reading.
>
> Input: `[WORK]/chapters/NNN.txt` for NNN = [list]. Read them in order, each in full. Each line is one
> paragraph: `[index]* — speech…` (the `*` marks a paragraph that starts with a dialogue dash) or
> `[index]  narration`. [Who tells the story, in which person, and where the narrator changes; names and nicknames:
> "Анна (also Аня, Анна Сергеевна), the doctor".] Author remarks inside a speech paragraph are handled elsewhere: name
> only who SPEAKS the paragraph.
>
> Write one file per chapter, `[WORK]/cast/NNN.json`:
> `{"speakers": {"<index>": "<name>"}, "fused": {"<index>": "<first 2-4 words>"}, "loud": ["<index>"]}`
> - `speakers` holds every `*` paragraph. Use one canonical name per person, taken from this list: [names]. For
>   anyone else use the name or a short label from the text, the same one every time ("первый бандит").
> - `fused` is for paragraphs where narration is glued to the end of the speech with no dash, an e-book defect:
>   `— Как там? И тут взгляд поймал что-то…`. Copy the first words of that narration exactly.
> - `loud` lists lines that are shouted.
> - A paragraph without `*` that is clearly speech (a chapter often opens with one that lost its dash) also gets a speaker.
> - Report every paragraph that holds the lines of two people, `— Вы первый? — Да.`, with the index and both names.
>
> Keep helper scripts in your own files; other agents share the folder. At the end run `scripts/check_cast.py [WORK] [list]` of
> the skill and fix what it calls MISSING; look at every "doubtful" line. Report in under 120 words: the people you met with sex,
> age and manner in two or three words each, other names of the same person, and the lines you were unsure of.

When one hero tells the story under a false name or the narrator changes, two agents can name the same person differently. Compare
their reports before anything else; a book where the heroes lost their memory was once cast with the two main voices swapped in one chapter.

## From names to voices

Split the paragraphs the agents reported (`scripts/split.py`). Collect all names
(`jq -r '.speakers[]' cast/*.json | sort | uniq -c | sort -rn`), merge spellings of one person, then write
`characters.json`: `{"Анна": "woman", "Илья Львович": "old", …}`. The voices and what they suit are in
`~/.config/voice-book/voices/<PACK>.json`.

- People who talk to each other a lot need different voices; that matters more than a perfect match.
- A first-person narrator speaks his own lines in a voice close to `author`, but not one that another main character
  of the book already has.
- Voices that end in `_loud` are chosen by `loud`, do not map anyone to them.
- A pack made from one narrator acts with manner more than with pitch, so the voices differ less than their
  descriptions suggest.
- If a main character fits none of the voices, add a reference clip (see `voice-pack.md`).
