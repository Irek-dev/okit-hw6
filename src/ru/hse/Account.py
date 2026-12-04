from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse as R


class Account:
    def __init__(self, login: str):
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> int | None:
        return self.active_session

    def withdraw(self, amount: float) -> R:
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.withdraw(self.login, self.active_session, amount)
        return self._balance_response(
            response, allow_no_money=True, allow_session_error=True
        )

    def deposit(self, amount: float) -> R:
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.deposit(self.login, self.active_session, amount)
        return self._balance_response(response)

    def get_balance(self) -> R:
        if self.storage is None:
            return R.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return R.NOT_LOGGED_RESPONSE
        response = self.storage.get_balance(self.login, self.active_session)
        return self._balance_response(response, allow_session_error=True)

    @staticmethod
    def _balance_response(
        response: R, *, allow_no_money: bool = False, allow_session_error: bool = False
    ) -> R:
        errors = {
            R.CONNECTION_ERROR: R.CONNECTION_ERROR_RESPONSE,
            R.NOT_LOGGED: R.NOT_LOGGED_RESPONSE,
        }
        if allow_session_error:
            errors[R.INCORRECT_SESSION] = R.INCORRECT_SESSION_RESPONSE
        if response.code in errors:
            return errors[response.code]
        if response.code == R.UNDEFINED_ERROR:
            return response
        amount_codes = {R.SUCCEED}
        if allow_no_money:
            amount_codes.add(R.NO_MONEY)
        if response.code in amount_codes and isinstance(response.body, float):
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def init_data_storage(self, accounts_data: IAccountDataSource) -> None:
        self.storage = accounts_data
