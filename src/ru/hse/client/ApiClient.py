import re
import shutil

# Used only for validated ICMP invocation, never a shell.
import subprocess  # nosec B404

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse as R


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str):
        self.connection_uri = url

    def _post(self, path: str, body: dict[str, str | int | float]) -> R:
        try:
            response = requests.post(
                f"{self.connection_uri}{path}", json=body, timeout=5
            )
            response.raise_for_status()
        except (requests.ConnectionError, requests.Timeout) as error:
            return R(R.CONNECTION_ERROR, str(error))
        except requests.RequestException as error:
            return R(R.UNDEFINED_ERROR, str(error))
        return R.from_string(response.text)

    def withdraw(self, login: str, session: int, balance: float) -> R:
        return self._post(
            "/account/withdraw", {"login": login, "session": session, "amount": balance}
        )

    def deposit(self, login: str, session: int, balance: float) -> R:
        return self._post(
            "/account/deposit", {"login": login, "session": session, "amount": balance}
        )

    def get_balance(self, login: str, session: int) -> R:
        return self._post("/account/balance", {"login": login, "session": session})

    def register(self, login: str, password: str) -> R:
        return self._post("/register", {"login": login, "password": password})

    def login(self, login: str, password: str) -> R:
        return self._post("/login", {"login": login, "password": password})

    def logout(self, login: str, active_session: int) -> R:
        return self._post(
            "/account/logout", {"login": login, "session": active_session}
        )

    def ping(self, host: str, retry_count: int) -> bool:
        executable = shutil.which("ping")
        if executable is None or not re.fullmatch(
            r"[A-Za-z0-9:.][A-Za-z0-9:.-]{0,252}", host
        ):
            return False
        return any(
            self._ping_once(executable, host) for _ in range(max(1, retry_count))
        )

    @staticmethod
    def _ping_once(executable: str, host: str) -> bool:
        try:
            # Executable is resolved by which(); host is validated by ping().
            result = subprocess.run(  # nosec B603
                [executable, "-c", "1", host],
                timeout=3,
                capture_output=True,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        return result.returncode == 0
