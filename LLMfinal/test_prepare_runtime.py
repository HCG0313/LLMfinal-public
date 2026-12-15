"""Test the restore and workspace contract without downloading or loading models."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prepare_runtime import Asset, assets, checked_copy, main, restore, run_evaluation


def digest(data):
    return hashlib.sha256(data).hexdigest()


class RuntimeTests(unittest.TestCase):
    def test_v10_runtime_needs_no_v04_or_v5_files(self):
        legacy = list(assets())
        current = list(assets(include_legacy=False))
        self.assertTrue(any(asset.source for asset in legacy))
        self.assertTrue(current)
        self.assertTrue(all(asset.url and asset.source is None for asset in current))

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

    def test_historical_evaluation_uses_isolated_home_and_runtime(self):
        with TemporaryDirectory() as directory, patch("prepare_runtime.shutil.copytree"):
            home = Path(directory)
            runtime = home / "v07-game" / "game_runtime"
            output = home / "new-evaluation"
            with patch("prepare_runtime.subprocess.call", return_value=0) as run:
                self.assertEqual(run_evaluation(home, output), 0)
            args = run.call_args
            self.assertEqual(args.kwargs["env"]["HOME"], str(home))
            self.assertEqual(args.kwargs["env"]["USERPROFILE"], str(home))
            self.assertEqual(args.kwargs["cwd"], runtime.parent)
            self.assertEqual(args.args[0][-4:], ["--runtime", str(runtime), "--output", str(output)])

    def test_default_actions_route_to_v10(self):
        with TemporaryDirectory() as directory, patch("prepare_v10_preview.run_preview", return_value=0) as preview:
            work = Path(directory).resolve()
            for command, action in (("restore", "prepare"), ("check", "check"), ("launch", "launch")):
                with self.subTest(command=command):
                    self.assertEqual(main([command, "--workspace", str(work)]), 0)
                    preview.assert_called_with(action, work, None, False)


if __name__ == "__main__":
    unittest.main()
