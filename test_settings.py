"""The .env file, soul files and per-task prompts. No network, only temporary folders."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import settings
import tasks
import web
from gateway import Stop, encode
from review import RULES

URL = "https://stub.invalid/v1"
FULL = URL+"/chat/completions"
KEY = "fake#key'for\"tests$1"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = self.home/".env"
        folder = self.home/"souls"
        folder.mkdir()
        (folder/"analyst.md").write_text("# 分析師\n先講結論。", encoding="utf-8")
        mock = patch("settings.SOULS", folder)
        mock.start()
        self.addCleanup(mock.stop)

    def start(self):
        self.app = web.App(self.home)
        return self.app

    def api(self, action, **p):
        return self.app.dispatch(action, {**p, "rev":self.app.rev})

    def configure(self, **p):
        return self.api("configure", **{**dict(url=URL, model="m", key=KEY), **p})


class EnvFile(Base):
    def test_values_survive_a_round_trip_and_other_lines_stay(self):
        self.env.write_text("# 我的註解\nOTHER=1\nexport HYBRID_MODEL = old # 舊的\nHYBRID_API_KEY=a\nHYBRID_API_KEY=b\n",
                            encoding="utf-8")
        settings.save(self.env, url=FULL, model="org/m:1", key=KEY, ca="my certs/a.crt", soul="有 空格.md", chat="", run="甲'乙")
        text = self.env.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# 我的註解\nOTHER=1\n"))
        self.assertEqual(text.count("HYBRID_API_KEY"), 1)
        self.assertEqual(settings.load(self.env),
                         dict(url=FULL, model="org/m:1", key=KEY, ca="my certs/a.crt", soul="有 空格.md", chat="", run="甲'乙"))
        self.assertEqual(self.env.stat().st_mode & 0o077, 0)
        with self.assertRaises(Stop):
            settings.save(self.env, soul="a\nHYBRID_URL=evil")

    def test_example_file_is_valid_and_contains_no_key(self):
        conf = settings.load(settings.ROOT/".env.example")
        self.assertEqual(conf["key"], "")
        for kind in ("chat", "run"):
            self.assertEqual(conf[kind], settings.DEFAULTS[kind])
            tasks.template(kind, conf[kind])

    def test_old_config_is_moved_without_adopting_a_stray_key(self):
        (self.home/"config.json").write_text(encode(dict(url=FULL, model="old")), encoding="utf-8")
        self.env.write_text("HYBRID_API_KEY=stray\n")
        app = self.start()
        self.assertEqual((app.url, app.model, app.key), (FULL, "old", ""))
        self.assertNotIn("stray", self.env.read_text())

    def test_bad_file_only_warns(self):
        self.env.write_text("HYBRID_URL=http://remote.example/v1\nHYBRID_MODEL=m\n")
        app = self.start()
        self.assertTrue(app.demo)
        self.assertIn("HTTPS", self.api("state")["warning"])

    def test_key_is_saved_only_on_request_and_never_follows_a_new_address(self):
        self.start()
        self.configure()
        self.assertNotIn("fake", self.env.read_text())
        self.configure(saveKey=True)
        self.assertEqual(self.start().key, KEY)
        state = encode(self.api("state"))
        self.assertNotIn(encode(KEY), state)
        self.assertIn('"keySaved":true', state)
        with self.assertRaises(Stop):
            self.configure(url="https://other.invalid/v1", key="", reuse=True, saveKey=True)
        self.configure(url="https://other.invalid/v1", key="", saveKey=True)
        self.assertEqual(settings.load(self.env)["key"], "")
        self.configure(saveKey=True)
        self.api("clear")
        self.assertEqual(self.start().key, "")


class SoulsAndPrompts(Base):
    def test_only_listed_regular_files_can_be_used(self):
        (self.home/"secret.md").write_text("outside")
        (settings.SOULS/"link.md").symlink_to(self.home/"secret.md")
        (settings.SOULS/"long.md").write_text("x"*8001)
        (settings.SOULS/"README.md").write_text("說明")
        self.assertEqual({s["name"]:bool(s["problem"]) for s in settings.souls()},
                         {"analyst.md":False, "link.md":True, "long.md":True})
        for name in ("../secret.md", "link.md", "long.md", "README.md", "", None, str(self.home/"secret.md")):
            with self.subTest(name), self.assertRaises(Stop):
                settings.soul(name)

    def test_bundled_souls_are_usable(self):
        with patch("settings.SOULS", settings.ROOT/"souls"):
            found = settings.souls()
            self.assertEqual(len([s for s in found if not s["name"].endswith(".local.md")]), 3)
            self.assertFalse(any(s["problem"] for s in found if not s["name"].endswith(".local.md")))

    def chat(self, **p):
        with patch("web.Gateway.chat", return_value="OK") as mock:
            uid = self.api("enqueue", kind="chat", text="問題", session=None, last=0, confirm=True, count=1, **p)["id"]
            self.app.worker.join(4)
        return mock.call_args.args[0], self.api("task", job=uid)

    def test_soul_is_sent_first_and_can_be_skipped(self):
        self.start()
        self.configure(soul="analyst.md")
        self.assertEqual(self.start().soul, "analyst.md")
        self.configure()
        messages, job = self.chat(soul="analyst.md")
        self.assertEqual(messages[0], dict(role="system", content="# 分析師\n先講結論。"))
        self.assertEqual((job["soul"], job["used"]), ("analyst.md", 0))
        messages, job = self.chat(soul="")
        self.assertEqual([m["role"] for m in messages], ["user"])
        self.assertEqual(self.app.extra, {})
        with self.assertRaises(Stop):
            self.chat(soul="missing.md")
        with self.assertRaises(Stop):
            self.configure(soul="missing.md")

    def test_queued_task_keeps_the_soul_it_was_confirmed_with(self):
        self.start()
        self.configure()
        self.api("pause", paused=True)
        with patch("web.Gateway.chat", return_value="OK") as mock:
            self.api("enqueue", kind="chat", text="q", session=None, last=0, confirm=True, count=1, soul="analyst.md")
            gone = self.api("enqueue", kind="chat", text="q2", session=None, last=0, confirm=True, count=1, soul="analyst.md")
            (settings.SOULS/"analyst.md").write_text("已改寫")
            self.api("cancel", job=gone["id"])
            self.api("pause", paused=False)
            self.app.worker.join(4)
        self.assertIn("先講結論", mock.call_args.args[0][0]["content"])
        self.assertEqual(self.app.extra, {})

    def test_note_prompt_is_added_without_replacing_the_format_rules(self):
        self.start()
        self.configure()
        rows = {"rows":[dict(id=1, label="支持", refs=[1])]}
        for n, prompt in enumerate(("數字與時間核對", "")):
            note = self.api("create", doc=dict(title=f"t{n}", sources=["a"], claims=["b"]), creative=False)["id"]
            with patch("web.Gateway.ask", return_value=rows) as mock:
                uid = self.api("enqueue", kind="run", id=note, confirm=True, count=1, prompt=prompt)["id"]
                self.app.worker.join(4)
            system = mock.call_args.args[0]
            self.assertTrue(system.startswith(RULES))
            self.assertEqual("補充要求" in system, bool(prompt))
            self.assertEqual(self.api("task", job=uid)["prompt"], prompt)
        with self.assertRaises(Stop):
            self.api("enqueue", kind="run", id=note, confirm=True, count=1, prompt="一般任務指令")


if __name__ == "__main__":
    unittest.main()
