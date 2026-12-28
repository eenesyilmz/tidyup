import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tidyup


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.home, self.folder = root / "home", root / "folder"
        self.home.mkdir()
        self.folder.mkdir()
        env = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        tidyup.lang = "en"
        for stream in (contextlib.redirect_stdout, contextlib.redirect_stderr):
            context = stream(io.StringIO())
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)

    def make(self, name, text="x"):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return path

    def files(self):
        return sorted(
            str(p.relative_to(self.folder))
            for p in self.folder.rglob("*")
            if p.is_file() and not p.name.startswith(".")
        )


class Rules(Base):
    def test_default_rules(self):
        self.assertEqual(tidyup.target_for("FOTO.JPG"), "Images")
        self.assertEqual(tidyup.target_for("Ekran Resmi 1.png"), "Screenshots")
        self.assertIsNone(tidyup.target_for("a.xyz"))

    def test_custom_rule_wins_and_can_be_removed(self):
        self.assertTrue(tidyup.add_rule("Books", ["epub", ".PDF"]))
        custom = tidyup.load_rules()
        self.assertEqual(tidyup.target_for("a.pdf", custom), "Books")
        self.assertTrue(tidyup.remove_rule("Books"))
        self.assertEqual(tidyup.load_rules(), {})

    def test_bad_rules_are_rejected(self):
        for folder, exts in [("../x", [".a"]), (".hidden", [".a"]), ("Ok", []), ("Ok", [".tar.gz"])]:
            self.assertFalse(tidyup.add_rule(folder, exts))

    def test_tampered_rules_file_cannot_escape_folder(self):
        tidyup.rules_path().parent.mkdir()
        tidyup.rules_path().write_text('{"../out": [".pdf"]}')
        with self.assertRaises(tidyup.RulesError):
            tidyup.plan(self.folder)


class MoveAndUndo(Base):
    def test_move_never_overwrites_and_undo_restores(self):
        self.make("a.pdf", "new")
        self.make("Documents/a.pdf", "old")
        tidyup.move(self.folder, tidyup.plan(self.folder)[0])
        self.assertEqual(self.files(), ["Documents/a (1).pdf", "Documents/a.pdf"])
        self.make("a.pdf", "newer")
        tidyup.back(self.folder)
        self.assertEqual((self.folder / "a.pdf").read_text(), "newer")
        self.assertEqual((self.folder / "a (1).pdf").read_text(), "new")
        self.assertEqual((self.folder / "Documents/a.pdf").read_text(), "old")

    def test_symlinked_target_is_refused(self):
        self.make("a.pdf")
        (self.folder / "Documents").symlink_to(self.home)
        self.assertEqual(tidyup.move(self.folder, tidyup.plan(self.folder)[0]), 1)
        self.assertTrue((self.folder / "a.pdf").exists())

    def test_preview_touches_nothing(self):
        self.make("a.pdf")
        self.assertEqual(tidyup.main([str(self.folder)]), 0)
        self.assertEqual(os.listdir(self.folder), ["a.pdf"])

    def test_corrupt_log_stops_the_move(self):
        self.make("a.pdf")
        self.make(tidyup.LOG_NAME, "{")
        with mock.patch("builtins.input", return_value="y"):
            self.assertEqual(tidyup.main([str(self.folder), "--move"]), 1)
        self.assertTrue((self.folder / "a.pdf").exists())


class Background(Base):
    def test_auto_moves_and_notifies(self):
        self.make("a.pdf")
        self.make("b.zip")
        self.make("c.mp4")
        self.make("c.mp4.part")
        with mock.patch.object(tidyup, "notify") as notify:
            tidyup.auto(self.folder, wait=0)
        self.assertEqual(self.files(), ["Archives/b.zip", "Documents/a.pdf", "c.mp4", "c.mp4.part"])
        self.assertIn("2", notify.call_args[0][0])

    def test_start_list_stop(self):
        with mock.patch.object(tidyup, "launchctl", return_value=True):
            tidyup.start(self.folder)
            self.assertEqual(tidyup.managed_folders(), [self.folder])
            self.assertTrue(tidyup.stop(self.folder))
        self.assertEqual(tidyup.managed_folders(), [])


class Launcher(Base):
    def test_launcher_is_named_tidyup_and_runs_the_script(self):
        script = self.make("echo.py", "import sys; print(sys.argv[1:])")
        command = tidyup.launcher(script)
        if len(command) != 1:
            self.skipTest("no compiler")
        self.assertEqual(Path(command[0]).name, "tidyup")
        result = subprocess.run([*command, "a b"], capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), "['a b']")


class Delay(Base):
    def run_at(self, now):
        with mock.patch.object(tidyup.time, "time", return_value=now), mock.patch.object(tidyup, "notify"):
            tidyup.auto(self.folder, wait=0, delay=3600)

    def test_file_moves_only_after_waiting(self):
        self.make("a.pdf")
        os.utime(self.folder / "a.pdf", (0, 0))
        self.run_at(1000)
        self.run_at(4599)
        self.assertEqual(self.files(), ["a.pdf"])
        self.run_at(4600)
        self.assertEqual(self.files(), ["Documents/a.pdf"])

    def test_replaced_file_starts_over(self):
        self.make("a.pdf")
        self.run_at(1000)
        self.make("new.tmp").replace(self.folder / "a.pdf")
        self.run_at(4700)
        self.assertEqual(self.files(), ["a.pdf"])

    def test_delay_is_stored_and_cleared(self):
        with mock.patch.object(tidyup, "launchctl", return_value=True):
            tidyup.start(self.folder, 86400)
            self.assertEqual(tidyup.delay_of(self.folder), 86400)
            self.assertEqual(tidyup.managed_folders(), [self.folder])
            self.make("a.pdf")
            self.run_at(1000)
            tidyup.stop(self.folder)
        self.assertFalse(tidyup.seen_path(self.folder).exists())


class Duplicates(Base):
    def test_finds_same_content_only(self):
        self.make("a.txt", "same")
        self.make("sub/b.txt", "same")
        self.make("c.txt", "diff")
        self.make("e1", "")
        self.make("e2", "")
        groups = tidyup.duplicates(self.folder)
        self.assertEqual([[p.name for p in g] for g in groups], [["a.txt", "b.txt"]])


class Version(Base):
    def test_version_flag(self):
        with self.assertRaises(SystemExit) as exit_info:
            tidyup.main(["--version"])
        self.assertEqual(exit_info.exception.code, 0)


class Languages(unittest.TestCase):
    def test_every_language_is_complete(self):
        for code, table in tidyup.TEXT.items():
            self.assertEqual(set(table), set(tidyup.TEXT["en"]), code)


if __name__ == "__main__":
    unittest.main()
