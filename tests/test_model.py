"""Проверки загрузчика в изолированном каталоге, без доступа к сети."""

import io
import os
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import analysis


class ModelFiles(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "Файлы модели" / "word2vec.model"
        self.data = b"fixture for loader"
        for mock in (
            patch.dict(os.environ, {"AUGUSTINE_MODEL": ""}),
            patch.object(analysis, "MODEL", self.file),
            patch("builtins.print"),
            patch.dict(analysis.HASH, {self.file.name: sha256(self.data).hexdigest()}),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def test_once(self):
        with patch.object(
            analysis, "urlopen", return_value=io.BytesIO(self.data)
        ) as request:
            self.assertEqual(analysis.ensure_model(), self.file)
            stamp = self.file.stat().st_mtime_ns
            self.assertEqual(analysis.ensure_model(), self.file)
            request.assert_called_once_with(analysis.URL, timeout=60)
            self.assertEqual(self.file.stat().st_mtime_ns, stamp)
            self.assertEqual(self.file.read_bytes(), self.data)
            self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_manual(self):
        self.file.parent.mkdir()
        self.file.write_bytes(self.data)
        with patch.object(analysis, "urlopen") as request:
            self.assertEqual(analysis.ensure_model(), self.file)
            self.assertEqual(analysis.verified(self.file, self.file.name), self.data)
            self.file.write_bytes(b"another version")
            with self.assertRaises(ValueError):
                analysis.load()
            self.assertEqual(self.file.read_bytes(), b"another version")
            request.assert_not_called()

    def test_invalid_download(self):
        with patch.object(analysis, "urlopen", return_value=io.BytesIO(b"partial")):
            with self.assertRaises(ValueError):
                analysis.load()
        with patch.object(analysis, "urlopen", side_effect=OSError("offline")):
            with self.assertRaises(RuntimeError):
                analysis.load()
        self.assertEqual(list(self.file.parent.iterdir()), [])

    def test_missing_explicit_file(self):
        with patch.object(analysis, "urlopen") as request:
            with self.assertRaises(FileNotFoundError):
                analysis.load(self.file)
            with patch.dict(os.environ, {"AUGUSTINE_MODEL": str(self.file)}):
                with self.assertRaises(FileNotFoundError):
                    analysis.load()
            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
