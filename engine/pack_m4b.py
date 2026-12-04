"""Join chapter wavs into one M4B with chapters and cover, then check its length. pack_m4b.py BOOK_DIR [CHAPTER...]"""
import json, os, re, subprocess, sys
import soundfile as sf

d, only = sys.argv[1], sys.argv[2:]; book = json.load(open(f"{d}/book.json", encoding="utf-8"))
chapters = [c for c in book["chapters"] if not only or c["id"] in only]; lost = [c["id"] for c in chapters if not os.path.exists(f"{d}/out/{c['id']}.wav")]
if lost: sys.exit(f"MISSING CHAPTERS: {lost}")
name = re.sub(r'[/:*?"<>|]', " ", book["title"]) + (f" - {only[0]}" if len(only) == 1 else f" - {only[0]}-{only[-1]}" if only else "")
MARK = " (ИИ)"  # in the file name and in the title that players show: tells it from a human recording
series = f"Серия «{book['series']}». " if book.get("series") else ""; t = 0
meta = [";FFMETADATA1", f"title={name}{MARK}", f"album={book['title']}{MARK}", f"artist={book['author']}", f"album_artist={book['author']}", f"composer=Синтезированный голос {book['voice']}",
        "genre=Audiobook", f"date={book.get('year', '')}", f"comment={series}Озвучено нейросетью для личного прослушивания."]
for c in chapters:
    i = sf.info(f"{d}/out/{c['id']}.wav"); ms = round(i.frames / i.samplerate * 1000)
    meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={t}", f"END={t + ms}", "title=" + re.sub(r"([=;#\\])", r"\\\1", c["title"])]; t += ms
open(f"{d}/out/meta.txt", "w", encoding="utf-8").write("\n".join(meta) + "\n")
open(f"{d}/out/list.txt", "w").write("".join(f"file '{os.path.abspath(d)}/out/{c['id']}.wav'\n" for c in chapters))
os.makedirs(f"{d}/result", exist_ok=True); out, tmp = f"{d}/result/{name}{MARK}.m4b", f"{d}/result/.building.m4b"
cover = ["-i", f"{d}/{book['cover']}"] if book.get("cover") else []; m = 2 if cover else 1
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{d}/out/list.txt", *cover, "-i", f"{d}/out/meta.txt", "-map", "0:a",
                *(["-map", "1:v", "-c:v", "copy", "-disposition:v", "attached_pic"] if cover else []), "-map_metadata", str(m), "-map_chapters", str(m),
                "-af", "volume=3dB,alimiter=limit=0.89:level=false", "-ar", "44100", "-ac", "1", "-c:a", "aac", "-b:a", "80k", "-metadata", "media_type=2",
                "-movflags", "+faststart", "-f", "ipod", tmp], check=True)
got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", tmp], stdout=subprocess.PIPE, text=True, check=True).stdout)
if abs(got - t / 1000) > 5: sys.exit(f"TRUNCATED: {got / 3600:.2f} h instead of {t / 3600000:.2f} h")  # ffmpeg exits with 0 even when it lost an input halfway
os.replace(tmp, out); print(f"{out} | {t / 3600000:.2f} h | {len(chapters)} chapters | {os.path.getsize(out) / 1e6:.0f} MB")
