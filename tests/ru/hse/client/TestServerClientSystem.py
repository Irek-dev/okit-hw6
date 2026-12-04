import os
import shutil
import socket
import time
from pathlib import Path
from subprocess import PIPE, Popen, TimeoutExpired  # nosec B404
from uuid import uuid4

import pytest
import requests

from ru.hse.client.Client import Client


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_ready(process: Popen, port: int, log_path: Path, timeout: float = 30) -> None:
    url = f"http://127.0.0.1:{port}/"
    startup_message = f"Server is running on http://localhost:{port}"
    deadline = time.monotonic() + timeout
    status = "waiting for Javalin startup message"

    with requests.Session() as session:
        session.trust_env = False  # The readiness probe is always loopback.
        while time.monotonic() < deadline and process.poll() is None:
            output = log_path.read_text(encoding="utf-8", errors="replace")
            if startup_message in output:
                try:
                    response = session.get(url, timeout=0.5)
                    status = f"GET /: HTTP {response.status_code}"
                    if response.ok and response.text.startswith(
                        "Server is online. Possible routes are: /register, /login,"
                    ):
                        return
                except requests.RequestException as error:
                    status = str(error)
            time.sleep(0.1)

    output = log_path.read_text(encoding="utf-8", errors="replace")
    tail = "\n".join(output.splitlines()[-30:])
    raise RuntimeError(
        f"Local Java fixture not ready on port {port} "
        f"(process exit: {process.poll()}, last probe: {status})\n"
        f"Java output:\n{tail}"
    )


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
                    _wait_ready(process, port, log_path)
                except RuntimeError as error:
                    pytest.fail(str(error), pytrace=False)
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
