import os
import shutil
import socket
import time
from pathlib import Path
from subprocess import PIPE, Popen, TimeoutExpired  # nosec B404
from uuid import uuid4

import pytest

from ru.hse.client.Client import Client


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_port(process: Popen, port: int, timeout: float = 15) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"Local Java fixture did not start on port {port}")


class TestServerClientSystem:
    @pytest.fixture(scope="module")
    def server_url(self, tmp_path_factory):
        if server_url := os.getenv("SERVER_URL"):
            yield server_url
            return

        java = shutil.which("java")
        if java is None:
            pytest.fail("Java 21 is required to run the system tests")
        server_dir = Path(__file__).resolve().parents[4] / "server"
        jar = server_dir / "HomeTask04Java.jar"
        port = _free_port()
        log_path = tmp_path_factory.mktemp("java-server") / "server.log"
        with log_path.open("w") as log:
            # The fixture runs the checked-in JAR, a fixed command and no shell.
            process = Popen(  # nosec B603
                [java, "-jar", str(jar), str(port)],
                cwd=log_path.parent,
                stdin=PIPE,
                stdout=log,
                stderr=log,
                text=True,
            )
            try:
                try:
                    _wait_port(process, port)
                except RuntimeError as error:
                    pytest.fail(f"{error}. Java log: {log_path}")
                yield f"http://127.0.0.1:{port}"
            finally:
                if process.poll() is None and process.stdin is not None:
                    try:
                        process.communicate("stop\n", timeout=5)
                    except (BrokenPipeError, OSError):
                        process.terminate()
                    except TimeoutExpired:
                        process.kill()
                    finally:
                        if process.poll() is None:
                            process.kill()
                        process.wait()

    def test_client_register_success(self, server_url):
        client = Client(server_url, None)
        login = f"loginRegisterCorrect_{uuid4().hex[:12]}"

        account = client.register(login, "somePassword")

        assert account is not None
        assert account.active_session is not None
        client.logout(account)

    def test_client_login_success(self, server_url):
        client = Client(server_url, None)
        login = f"loginCorrectForRelogin_{uuid4().hex[:12]}"
        account = client.register(login, "somePassword")
        client.logout(account)

        account = client.login(login, "somePassword")

        assert account is not None
        assert account.active_session is not None
        client.logout(account)
