import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_diff import _get_configs_for_single_dir


class TestRemovedLibraries(unittest.TestCase):
    def run_diff(self, root: Path, *paths: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().with_name("check_diff.py")),
                json.dumps(paths),
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )

    def test_removed_libraries_do_not_create_jobs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_diff(
                Path(tmp), "libs/cli/.gitignore", "libs/obsolete/src/foo.py"
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        jobs = dict(line.split("=", 1) for line in result.stdout.splitlines())
        self.assertIn("test", jobs)
        for job, configs in jobs.items():
            self.assertEqual(json.loads(configs), [], job)

    def test_existing_unknown_library_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, path in (("cli", ".gitignore"), ("new-project", "code.py")):
                with self.subTest(name=name):
                    (root / "libs" / name).mkdir(parents=True)
                    (root / "libs" / name / "code.py").touch()
                    result = self.run_diff(root, f"libs/{name}/{path}")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"Unknown lib: libs/{name}/", result.stderr)


class TestPythonVersions(unittest.TestCase):
    def test_core_runs_full_matrix(self) -> None:
        configs = _get_configs_for_single_dir("test", "libs/core")
        self.assertEqual(
            [config["python-version"] for config in configs],
            ["3.11", "3.12", "3.13", "3.14", "3.15"],
        )

    def test_chroma_runs_minimum_without_python_315(self) -> None:
        for job in ("test", "lint", "compile-integration-tests"):
            with self.subTest(job=job):
                configs = _get_configs_for_single_dir(job, "libs/partners/chroma")
                self.assertEqual(
                    [config["python-version"] for config in configs],
                    ["3.11", "3.14"],
                )

    def test_other_packages_run_min_and_max(self) -> None:
        for package in ("openai", "perplexity", "anthropic"):
            for job in ("test", "lint", "compile-integration-tests"):
                with self.subTest(package=package, job=job):
                    configs = _get_configs_for_single_dir(
                        job, f"libs/partners/{package}"
                    )
                    self.assertEqual(
                        [config["python-version"] for config in configs],
                        ["3.11", "3.15"],
                    )
