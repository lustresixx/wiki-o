import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class CLIOptionsTests(unittest.TestCase):
    def test_build_accepts_env_file_and_profile_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = tmp_path / "source"
            output = tmp_path / "output"
            env_file = tmp_path / ".env"
            source.mkdir()
            (source / "syntax.md").write_text("# 模板语法\n\n语法格式：{{ context.user.name }}", encoding="utf-8")
            env_file.write_text("WIKIO_DEFAULT_PROFILE_MODE=heuristic\n", encoding="utf-8")
            env = os.environ.copy()
            env["PYTHONPATH"] = str(SRC)

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "wiki_o.cli",
                    "build",
                    "--source",
                    str(source),
                    "--output",
                    str(output),
                    "--env-file",
                    str(env_file),
                    "--profile-mode",
                    "heuristic",
                ],
                cwd=str(ROOT),
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((output / "agent-index" / "routes.json").exists())
            self.assertIn("Profiler: heuristic", result.stdout)

    def test_parser_accepts_auto_profile_mode(self):
        from wiki_o.cli import build_parser

        parser = build_parser()
        args = parser.parse_args([
            "build",
            "--source",
            "source",
            "--output",
            "output",
            "--profile-mode",
            "auto",
        ])

        self.assertEqual(args.profile_mode, "auto")


if __name__ == "__main__":
    unittest.main()