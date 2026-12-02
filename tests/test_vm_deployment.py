import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

OPS = Path(__file__).resolve().parents[1] / "ops"


@unittest.skipUnless(os.name == "posix" and shutil.which("flock") and OPS.is_dir(),
                     "Linux deployment tooling is required")
class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.install = self.root / "install"
        self.state = self.root / "state"
        self.bin = self.root / "bin"
        for path in [self.install / "releases", self.state, self.bin]:
            path.mkdir(parents=True)
        (self.state / "acquisition.lock").touch()
        self.uv = self.bin / "uv"
        self.uv.write_text('#!/bin/sh\n'
                           'printf "%s\\n" "$*" >> "$TEST_UV_LOG"\n'
                           'printf "%s" "$UV_PYTHON_INSTALL_DIR" > "$TEST_UV_LOG.python-dir"\n'
                           'exit "${TEST_UV_EXIT:-0}"\n')
        self.uv.chmod(0o755)
        sudo = self.bin / "sudo"
        sudo.write_text('#!/bin/sh\nexit "${TEST_INSTALL_EXIT:-0}"\n')
        sudo.chmod(0o755)
        self.env = {**os.environ, "BUSBAR_ROOT": str(self.install), "BUSBAR_STATE": str(self.state),
                    "UV_BIN": str(self.uv), "TEST_UV_LOG": str(self.root / "uv.log"),
                    "PATH": str(self.bin) + os.pathsep + os.environ["PATH"]}
        self.source = self.root / "source"
        subprocess.run(["git", "init", "-q", str(self.source)], check=True)
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        (self.source / "version").write_text("tested")
        self.git("add", "version")
        self.git("commit", "-qm", "tested commit")
        self.sha = self.git("rev-parse", "HEAD").stdout.strip()
        (self.source / "version").write_text("newer")
        self.git("commit", "-qam", "newer commit")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.source), *args], check=True,
                              capture_output=True, text=True)

    def deploy(self, **env):
        return subprocess.run(["bash", str(OPS / "deploy.sh"), str(self.source), self.sha],
                              env={**self.env, **env}, capture_output=True, text=True, timeout=15)

    def test_deploys_tested_sha_to_independent_checkout(self):
        result = self.deploy()
        self.assertEqual(result.returncode, 0, result.stderr)
        current = self.install / "current"
        sync_args = (self.root / "uv.log").read_text().splitlines()[0].split()
        self.assertEqual(sync_args[0], "sync")
        self.assertIn("--managed-python", sync_args)
        self.assertEqual((self.root / "uv.log.python-dir").read_text(), str(self.install / "python"))
        self.assertEqual((current / "version").read_text(), "tested")
        self.assertEqual(subprocess.check_output(["git", "-C", str(current), "rev-parse", "HEAD"],
                                                text=True).strip(), self.sha)
        shutil.rmtree(self.source)
        self.assertEqual((current / "version").read_text(), "tested")
        self.assertEqual(current.resolve().stat().st_mode & 0o777, 0o750)

    def test_failed_environment_preparation_keeps_current_release(self):
        self.assertEqual(self.deploy().returncode, 0)
        old = (self.install / "current").resolve()
        self.assertNotEqual(self.deploy(TEST_UV_EXIT="1").returncode, 0)
        self.assertEqual((self.install / "current").resolve(), old)

    def test_failed_unit_installation_rolls_back_current(self):
        self.assertEqual(self.deploy().returncode, 0)
        old = (self.install / "current").resolve()
        self.assertNotEqual(self.deploy(TEST_INSTALL_EXIT="1").returncode, 0)
        self.assertEqual((self.install / "current").resolve(), old)

    def test_acquisition_does_not_run_during_deployment_or_other_acquisition(self):
        with (self.state / "acquisition.lock").open("r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = subprocess.run(["bash", str(OPS / "run-catalogues.sh")], env=self.env,
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 75)
            self.assertFalse((self.root / "uv.log").exists())

    def test_deployment_waits_until_acquisition_releases_lock(self):
        with (self.state / "acquisition.lock").open("r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            process = subprocess.Popen(["bash", str(OPS / "deploy.sh"), str(self.source), self.sha],
                                       env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                time.sleep(0.2)
                self.assertIsNone(process.poll())
                self.assertFalse((self.install / "current").exists())
                fcntl.flock(lock, fcntl.LOCK_UN)
                _, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 0, stderr)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate()

    def test_launcher_keeps_lock_and_provenance_config_across_uv(self):
        release = self.install / "releases" / "selected"
        release.mkdir()
        (self.install / "current").symlink_to(release)
        self.uv.write_text('#!/bin/sh\n'
                           'printf "%s" "$GIT_CONFIG_VALUE_0" > "$TEST_UV_LOG"\n'
                           'while [ ! -f "$BUSBAR_STATE/finish" ]; do sleep 0.05; done\n')
        process = subprocess.Popen(["bash", str(OPS / "run-catalogues.sh")], env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 5
            while not (self.root / "uv.log").exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual((self.root / "uv.log").read_text(), str(release))
            with (self.state / "acquisition.lock").open("r+") as lock:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            (self.state / "finish").touch()
            _, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 0, stderr)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
