"""Test the restore and workspace contract without downloading or loading models."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import sys
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
import unittest
from unittest.mock import patch

from prepare_runtime import Asset, assets, checked_copy, gpu_preflight, main, restore, run_evaluation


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

    def test_public_restore_replaces_only_a_bad_cache_candidate_not_the_source(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            cached = root / "cache" / "asset"
            cached.parent.mkdir()
            cached.write_bytes(b"incomplete")
            target = root / "target"
            asset = Asset(Path("asset"), digest(b"pinned"), url="https://public.invalid/asset")
            with (patch("prepare_runtime.assets", return_value=[asset]),
                  patch("prepare_runtime.urlopen", return_value=io.BytesIO(b"pinned")) as fetch,
                  redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO())):
                self.assertTrue(restore(target, cached.parent, True, False))
                fetch.assert_called_once_with(asset.url, timeout=120)
                self.assertEqual(cached.read_bytes(), b"incomplete")
                self.assertEqual((target / "asset").read_bytes(), b"pinned")
                (target / "asset").write_bytes(b"changed")
                self.assertFalse(restore(target, cached.parent, True, False))
                self.assertEqual((target / "asset").read_bytes(), b"changed")
                self.assertEqual(fetch.call_count, 1)

    def test_public_restore_retries_transient_errors_but_never_publishes_wrong_bytes(self):
        with TemporaryDirectory() as directory:
            target = Path(directory)
            asset = Asset(Path("asset"), digest(b"pinned"), url="https://public.invalid/asset")
            temporary_error = HTTPError(asset.url, 503, "unavailable", {}, None)
            with (patch("prepare_runtime.assets", return_value=[asset]),
                  patch("prepare_runtime.urlopen", side_effect=[temporary_error, io.BytesIO(b"wrong")]) as fetch,
                  patch("prepare_runtime.sleep"), redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO())):
                self.assertFalse(restore(target, None, True, False))
                self.assertEqual(fetch.call_count, 2)
                self.assertEqual(list(target.iterdir()), [])

    def test_historical_evaluation_uses_isolated_home_and_runtime(self):
        with TemporaryDirectory() as directory:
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
            self.assertTrue((runtime / "SCHOOL_GAME.py").is_file())

    def test_historical_evaluation_rejects_changed_runtime(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            output = home / "new-evaluation"
            with patch("prepare_runtime.subprocess.call", return_value=0) as run:
                self.assertEqual(run_evaluation(home, output), 0)
                target = home / "v07-game" / "game_runtime" / "SCHOOL_GAME.py"
                target.write_bytes(b"stale")
                run.reset_mock()
                with self.assertRaisesRegex(ValueError, "source files differ"):
                    run_evaluation(home, output)
                run.assert_not_called()
                self.assertEqual(target.read_bytes(), b"stale")
                self.assertFalse(output.exists())

    def test_historical_evaluation_rejects_changed_manifest(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            output = home / "new-evaluation"
            with patch("prepare_runtime.subprocess.call", return_value=0) as run:
                self.assertEqual(run_evaluation(home, output), 0)
                manifest = home / "v07-game" / "MANIFEST.json"
                manifest.write_bytes(b"{}")
                run.reset_mock()
                with self.assertRaisesRegex(ValueError, "different revision"):
                    run_evaluation(home, output)
                run.assert_not_called()
                self.assertEqual(manifest.read_bytes(), b"{}")

    def test_v10_preflight_rejects_cuda_without_bf16(self):
        fake = SimpleNamespace(cuda=SimpleNamespace(
            is_available=lambda: True, is_bf16_supported=lambda: False))
        with (patch.dict(sys.modules, {"torch": fake}),
              patch("prepare_runtime.importlib.import_module") as imports,
              redirect_stderr(io.StringIO()) as err):
            self.assertFalse(gpu_preflight(require_bf16=True))
            self.assertIn("BF16", err.getvalue())
            imports.assert_not_called()

    def test_default_preflight_requires_bf16(self):
        with patch("prepare_runtime.gpu_preflight", return_value=True) as preflight:
            self.assertEqual(main(["preflight"]), 0)
            preflight.assert_called_once_with(require_bf16=True)

    def test_default_actions_route_to_v10(self):
        with TemporaryDirectory() as directory, patch("prepare_v10_preview.run_preview", return_value=0) as preview:
            work = Path(directory).resolve()
            for command, action in (("restore", "prepare"), ("check", "check"), ("launch", "launch")):
                with self.subTest(command=command):
                    self.assertEqual(main([command, "--workspace", str(work)]), 0)
                    preview.assert_called_with(action, work, None, False)


if __name__ == "__main__":
    unittest.main()
