"""Tests of the text side, no GPU needed: python3 -m unittest discover -s tests"""
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SCRIPTS = os.path.join(ROOT, "scripts"); sys.path.insert(0, SCRIPTS)
from booktext import is_remark, pieces, roles, tidy
from check_cast import check
from extract import natural, ordinal, spoken_title


def write(path, text):
    with open(path, "w", encoding="utf-8") as f: f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f: return json.load(f)


def split(p): p = tidy(p); return [(r, p[a:b].strip()) for r, a, b in roles(p)]


class Tidy(unittest.TestCase):
    def test_mixed_alphabets(self):
        self.assertEqual(tidy("Высокая фигу\u0070\u0061, \u041cark и «\u0041\u041a\u041c»"), "Высокая фигура, Mark и «АКМ»")


class Cast(unittest.TestCase):
    def test_missing_and_doubtful(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f"{d}/chapters"); os.makedirs(f"{d}/cast")
            write(f"{d}/chapters/001.txt", "[0]* — Пора, — сказал Иван.\n[1]* — Куда? — спросила Анна.\n[2]  Все встали.\n[3]* — Домой.\n")
            write(f"{d}/cast/001.json", json.dumps({"speakers": {"0": "Анна", "1": "Анна", "9": "Иван"}}))
            missing, doubtful = check(d, ["001"])
            self.assertEqual([x.split("]")[0] for x in missing], ["001 [3", "001 [9"]); self.assertEqual(len(doubtful), 1); self.assertIn("[0]", doubtful[0])


class Roles(unittest.TestCase):
    def test_lower_case_remark(self):
        self.assertEqual(split("- Стой, - сказал он. - Кто это?"), [("s", "Стой,"), ("n", "сказал он."), ("s", "Кто это?")])

    def test_remark_with_a_capital(self):
        self.assertEqual(split("— Безоружный? — Усатый хмыкнул. — Посмотрим."), [("s", "Безоружный?"), ("n", "Усатый хмыкнул."), ("s", "Посмотрим.")])
        self.assertEqual(split("— Анна? — Врач замер в проходе."), [("s", "Анна?"), ("n", "Врач замер в проходе.")])
        self.assertEqual(split("— Но там, — Аркадий Семенович махнул рукой, — кто-то есть."),
                         [("s", "Но там,"), ("n", "Аркадий Семенович махнул рукой,"), ("s", "кто-то есть.")])
        self.assertEqual(split("— Говорю тебе, — Москва стоит."), [("s", "Говорю тебе, — Москва стоит.")])
        self.assertFalse(is_remark("Пригоршня сгорбился. Покосился на Химика,", ","))  # a whole sentence: not inside the speech

    def test_dash_inside_speech(self):
        self.assertEqual(split("— Я думал — ты ушел."), [("s", "Я думал — ты ушел.")])
        self.assertEqual(split("— Вы первый? — Да."), [("s", "Вы первый? — Да.")])

    def test_narration(self):
        self.assertEqual(split("Город - это люди."), [("n", "Город — это люди.")])


class Text(unittest.TestCase):
    def test_invisible_characters_and_notes(self):
        self.assertEqual(tidy("ка\u00adтил\u200b по дороге[1] [broken external link: file:///C:/x/note_1], да"), "катил по дороге, да")

    def test_apostrophes_of_an_accent(self):
        self.assertEqual(tidy("у м’еня, О'Нил"), "у меня, ОНил")

    def test_pieces_keep_the_text(self):
        t = "слово, " * 60 + "конец."; p = pieces(t)
        self.assertTrue(all(len(x) <= 180 for x in p)); self.assertEqual(" ".join(p).split(), t.split())

    def test_titles(self):
        self.assertEqual(spoken_title("Глава 21\nВЫБРОС"), "Глава двадцать первая. Выброс."); self.assertEqual(spoken_title("Часть IV"), "Часть четвёртая.")
        self.assertEqual(ordinal(40), "сороковая"); self.assertEqual(natural("Толстой Лев Николаевич"), "Лев Толстой")


class Build(unittest.TestCase):
    def build(self, par, cast, spoken):
        with tempfile.TemporaryDirectory() as home:
            w = f"{home}/w"; [os.makedirs(d) for d in (f"{w}/chapters", f"{w}/cast", f"{home}/.config/voice-book/voices")]
            dump = lambda p, d: write(p, json.dumps(d, ensure_ascii=False))
            dump(f"{home}/.config/voice-book/voices/T.json", {"author": "", "man": "", "man_loud": ""})
            dump(f"{w}/book.json", {"voice": "T", "chapters": [{"id": "001", "say": "Глава первая."}]}); dump(f"{w}/cast/001.json", cast)
            dump(f"{w}/characters.json", {"Иван": "man"}); dump(f"{w}/spoken.json", spoken); write(f"{w}/chapters/001.txt", par)
            r = subprocess.run([sys.executable, f"{SCRIPTS}/build.py", w], env={**os.environ, "HOME": home, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr, read(f"{w}/phrases/001.json") if r.returncode == 0 else None

    def test_voices_and_whole_words(self):
        code, out, p = self.build("[0]* — Беги! — крикнул он. — ОК!\n[1]  ПОТОК стих.\n", {"speakers": {"0": "Иван"}, "loud": ["0"]}, {"ОК": "окей"})
        self.assertEqual(code, 0, out); self.assertEqual([(x["voice"], x["text"]) for x in p[1:]], [("man_loud", "Беги!"), ("author", "крикнул он."), ("man_loud", "окей!"), ("author", "ПОТОК стих.")])

    def test_lost_dash(self):
        code, out, p = self.build("[0]  Слышь? — Иван сел.\n", {"speakers": {"0": "Иван"}}, {})
        self.assertEqual([(x["voice"], x["text"]) for x in p[1:]], [("man", "Слышь?"), ("author", "Иван сел.")])

    def test_scene_break_is_a_pause(self):
        code, out, p = self.build("[0]  Ушел.\n[1]  * * *\n[2]  Утро.\n", {"speakers": {}}, {}); self.assertEqual([(x["text"], x["gap"]) for x in p[1:2]], [("Ушел.", 1.6)]); self.assertEqual(len(p), 3)

    def test_refuses_unread_digits_and_missing_speakers(self):
        code, out, _ = self.build("[0]  Прошло 25 лет.\n", {"speakers": {}}, {}); self.assertNotEqual(code, 0); self.assertIn("'25'", out)
        code, out, _ = self.build("[0]  Отсчёт пошёл.\n[1]  20, 19…\n", {"speakers": {}}, {}); self.assertNotEqual(code, 0); self.assertIn("'20,'", out)
        code, out, _ = self.build("[0]* — Да.\n", {"speakers": {}}, {}); self.assertNotEqual(code, 0); self.assertIn("no speaker", out)


if __name__ == "__main__":
    unittest.main()
