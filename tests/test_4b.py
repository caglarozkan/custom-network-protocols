"""Loopback integration tests for all four modes using an isolated temporary copy."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "project-4b"
MODES = ("default", "secure", "obfs", "secure-obfs")


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name) / "project-4b"
        shutil.copytree(SOURCE, cls.root, ignore=shutil.ignore_patterns(
            "aes.key", "server.key", "server.crt", "received", "__pycache__", ".venv"
        ))
        subprocess.run([sys.executable, "setup_demo.py"], cwd=cls.root,
                       check=True, capture_output=True, timeout=20)
        sys.path.insert(0, str(cls.root))

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(cls.root))
        cls.temp.cleanup()

    def exchange(self, mode, client_file, server_file):
        env = dict(os.environ, PYTHONUTF8="1")
        server = subprocess.Popen(
            [sys.executable, "-u", "server.py", "--mode", mode],
            cwd=self.root, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8",
        )
        prefix = []
        try:
            while True:
                line = server.stdout.readline()
                if not line:
                    self.fail("Server did not start: " + "".join(prefix))
                prefix.append(line)
                if "Listening" in line:
                    break
            server.stdin.write(f"Hello client\n/file {server_file}\n")
            server.stdin.flush()
            client = subprocess.run(
                [sys.executable, "-u", "client.py", "--mode", mode],
                cwd=self.root, env=env,
                input=f"Hello server\n/file {client_file}\n/quit\n",
                text=True, encoding="utf-8", capture_output=True, timeout=30,
            )
            rest, _ = server.communicate(timeout=15)
            server_log = "".join(prefix) + rest
            client_log = client.stdout + client.stderr
            self.assertEqual(client.returncode, 0, client_log)
            self.assertEqual(server.returncode, 0, server_log)
            for log in (server_log, client_log):
                self.assertNotIn("[ERROR]", log)
                self.assertIn("[MATCH]", log)
                self.assertIn("CLOSED", log)
                if "secure" in mode:
                    self.assertIn("AES-GCM ENCRYPTED", log)
                    self.assertIn("AES-GCM DECRYPTED", log)
            self.assertIn("[RECEIVED TEXT] Hello server", server_log)
            self.assertIn("[RECEIVED TEXT] Hello client", client_log)
            if "obfs" in mode:
                self.assertIn("[HTTPS] POST /message", server_log)
                self.assertIn("[HTTPS] TLS verified:", client_log)
                self.assertIn("[HTTPS] 200 OK", client_log)
            for file, role in ((client_file, "server"), (server_file, "client")):
                received = self.root / "received" / role / mode / file
                self.assertEqual((self.root / file).read_bytes(), received.read_bytes())
        finally:
            if server.poll() is None:
                server.kill()
                server.wait()
            for stream in (server.stdin, server.stdout):
                if stream is not None:
                    stream.close()

    def test_all_modes(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.exchange(mode, "client_file.txt", "server_file.txt")

    def test_max_file_size(self):
        (self.root / "client.bin").write_bytes(bytes(range(256)) * 1024)
        (self.root / "server.bin").write_bytes(bytes(reversed(range(256))) * 1024)
        self.exchange("secure-obfs", "client.bin", "server.bin")

    def test_wrong_key(self):
        from encryption import encode_data, decode_data
        payload = encode_data(b"test", "secure", key=b"A" * 32)
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            decode_data(payload, "secure", key=b"B" * 32)

    def test_oversize_file(self):
        from message import file_message
        path = self.root / "oversize.bin"
        path.write_bytes(b"x" * (256 * 1024 + 1))
        with self.assertRaises(ValueError):
            file_message(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
