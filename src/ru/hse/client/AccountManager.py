from collections import deque
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse as R


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource | None,
        server_accounts_data: IAccountDataSource | None,
    ):
        self.server_auth_data: IAuthorizationSource | None = None
        self.server_accounts_data: IAccountDataSource | None = None
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if self.server_auth_data is not None or self.server_accounts_data is not None:
            raise OperationException(R(R.ALREADY_INITIATED))
        if auth_source is None or data_source is None:
            raise OperationException(R(R.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def register(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(login, password, register=True)

    def login(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(login, password, register=False)

    def _authenticate(
        self, login: str | None, password: str | None, *, register: bool
    ) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self.register_exception(OperationException(R(R.NULL_ARGUMENT)))
            return None
        with self.accounts_lock:
            existing = self.active_accounts.get(login)
            if existing is not None:
                self._record_existing(existing, register)
                return None

            call = self.call_register if register else self.call_login
            response = call(login, encoded)
            if account := self._successful_account(response):
                self.active_accounts[login] = account
                return account

            errors = {
                R.CONNECTION_ERROR,
                R.UNDEFINED_ERROR,
                R.INCORRECT_RESPONSE,
                R.ALREADY_LOGGED,
            }
            if not register:
                errors.add(R.NO_USER_INCORRECT_PASSWORD)
            self._record_response(response, errors)
            return None

    @staticmethod
    def _successful_account(response: R) -> Account | None:
        if response.code == R.SUCCEED and isinstance(response.body, Account):
            return response.body
        return None

    def _record_existing(self, account: Account, register: bool) -> None:
        response = (
            R(R.ALREADY_INITIATED)
            if register
            else R(R.ALREADY_LOGGED, account.active_session)
        )
        self.register_exception(OperationException(response))

    def _record_response(self, response: R, known_errors: set[int]) -> None:
        if response.code not in known_errors:
            response = R(R.INCORRECT_RESPONSE, response)
        self.register_exception(OperationException(response))

    def call_register(self, login: str, password: str) -> R:
        auth = self.server_auth_data
        if auth is None:
            return R.CONNECTION_ERROR_RESPONSE
        return self._account_from_auth(
            login,
            auth.register(login, password),
            {R.CONNECTION_ERROR, R.UNDEFINED_ERROR, R.ALREADY_INITIATED},
        )

    def call_login(self, login: str, password: str) -> R:
        auth = self.server_auth_data
        if auth is None:
            return R.CONNECTION_ERROR_RESPONSE
        return self._account_from_auth(
            login,
            auth.login(login, password),
            {
                R.CONNECTION_ERROR,
                R.UNDEFINED_ERROR,
                R.NO_USER_INCORRECT_PASSWORD,
                R.ALREADY_LOGGED,
            },
        )

    def _account_from_auth(self, login: str, response: R, known_errors: set[int]) -> R:
        storage = self.server_accounts_data
        session = response.body
        if (
            response.code == R.SUCCEED
            and isinstance(session, int)
            and storage is not None
        ):
            account = Account(login)
            account.active_session = session
            account.init_data_storage(storage)
            return R(R.SUCCEED, account)
        if response.code in known_errors:
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def call_logout(self, account: Account) -> R:
        auth = self.server_auth_data
        if auth is None:
            return R.CONNECTION_ERROR_RESPONSE
        session = account.get_active_session()
        if session is None:
            return R.NOT_LOGGED_RESPONSE
        response = auth.logout(account.get_login(), session)
        if response.code in {
            R.SUCCEED,
            R.CONNECTION_ERROR,
            R.UNDEFINED_ERROR,
            R.NOT_LOGGED,
            R.INCORRECT_SESSION,
        }:
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if account is None or not account.get_login():
            self.register_exception(OperationException(R(R.NULL_ARGUMENT)))
            return False
        login = account.get_login()
        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active is None:
                self.register_exception(OperationException(R.NOT_LOGGED_RESPONSE))
                return False
            response = self.call_logout(active)
            if response.code == R.SUCCEED:
                del self.active_accounts[login]
                return True
            self._record_response(
                response,
                {
                    R.CONNECTION_ERROR,
                    R.UNDEFINED_ERROR,
                    R.NOT_LOGGED,
                    R.INCORRECT_SESSION,
                    R.INCORRECT_RESPONSE,
                },
            )
            return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
