"""Test the restore and workspace contract without downloading or loading models."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prepare_runtime import Asset, checked_copy, restore, run_from_workspace


def digest(data):
    return hashlib.sha256(data).hexdigest()


class RuntimeTests(unittest.TestCase):
    def test_copy_publishes_verified_bytes_and_never_overwrites(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "subdir" / "asset"
            checked_copy(io.BytesIO(b"original"), path, digest(b"original"))
            with self.assertRaises(ValueError):
                checked_copy(io.BytesIO(b"wrong"), path, digest(b"expected"))
            with self.assertRaises(FileExistsError):
                checked_copy(io.BytesIO(b"updated"), path, digest(b"updated"))
            self.assertEqual(path.read_bytes(), b"original")
            self.assertEqual(list(path.parent.glob(".restore-*")), [])

    def test_offline_source_and_read_only_check(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source" / "asset"
            source.parent.mkdir()
            source.write_bytes(b"verified")
            target = root / "target"
            asset = Asset(Path("asset"), digest(b"verified"), url="https://unused.invalid")
            with (patch("prepare_runtime.assets", return_value=[asset]),
                  patch("prepare_runtime.urlopen") as download,
                  redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO())):
                self.assertFalse(restore(target, None, False, True))
                self.assertFalse(target.exists())
                self.assertTrue(restore(target, source.parent, False, False))
                self.assertTrue(restore(target, None, False, True))
                download.assert_not_called()

    def test_launch_and_evaluation_use_isolated_home_and_runtime(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            runtime = home / "v07-game" / "game_runtime"
            output = home / "new-evaluation"
            source = self.make_stage(home)
            with patch("prepare_runtime.STAGE", source):
                for action in ("launch", "evaluate"):
                    with patch("prepare_runtime.subprocess.call", return_value=0) as run:
                        self.assertEqual(run_from_workspace(action, home, output), 0)
                        args = run.call_args
                        self.assertEqual(args.kwargs["env"]["HOME"], str(home))
                        self.assertEqual(args.kwargs["env"]["USERPROFILE"], str(home))
                        self.assertEqual(args.kwargs["cwd"], runtime.parent)
                        command = args.args[0]
                        if action == "evaluate":
                            self.assertEqual(command[-4:], ["--runtime", str(runtime), "--output", str(output)])
                        else:
                            self.assertEqual(command[-3:], [str(runtime / "SCHOOL_GAME.py"), "--model", "step19_7"])

    def make_stage(self, home):
        source = home / "source-stage"
        script = source / "game_runtime" / "SCHOOL_GAME.py"
        script.parent.mkdir(parents=True)
        script.write_bytes(b"# pinned")
        (source / "MANIFEST.json").write_text(
            json.dumps({"game_runtime/SCHOOL_GAME.py": digest(b"# pinned")}), encoding="utf-8")
        return source

    def test_reused_stage_with_old_manifest_is_not_launched_or_overwritten(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            source = self.make_stage(home)
            staged = home / "v07-game"
            staged.mkdir()
            manifest = staged / "MANIFEST.json"
            manifest.write_bytes(b"{}")
            with patch("prepare_runtime.STAGE", source), patch("prepare_runtime.subprocess.call") as run:
                with self.assertRaisesRegex(ValueError, "manifest differs"):
                    run_from_workspace("launch", home)
                run.assert_not_called()
            self.assertEqual(manifest.read_bytes(), b"{}")

    def test_reused_stage_with_changed_file_is_not_evaluated(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            source = self.make_stage(home)
            with patch("prepare_runtime.STAGE", source), patch("prepare_runtime.subprocess.call") as run:
                run.return_value = 0
                run_from_workspace("launch", home)
                (home / "v07-game/game_runtime/SCHOOL_GAME.py").write_bytes(b"# changed")
                run.reset_mock()
                with self.assertRaisesRegex(ValueError, "file missing or changed"):
                    run_from_workspace("evaluate", home, home / "new-evaluation")
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
