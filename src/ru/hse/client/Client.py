from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse as R
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient


class Client:
    def __init__(
        self,
        auth_source: str | IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ):
        if isinstance(auth_source, str):
            if data_source is not None:
                raise ValueError("An API URL already specifies the account data source")
            api = ApiClient(auth_source)
            self.account_manager = AccountManager(api, api)
        else:
            self.account_manager = AccountManager(auth_source, data_source)

    def _check_errors(self, first: int, fatal: set[int]) -> None:
        for error in self.account_manager.get_exceptions()[first:]:
            if error.response.code in fatal:
                raise error
            print(error)

    def register(self, login: str | None, password: str | None) -> Account | None:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.register(login, password)
        if account is None:
            self._check_errors(
                size,
                {
                    R.NULL_ARGUMENT,
                    R.ALREADY_INITIATED,
                    R.UNDEFINED_ERROR,
                    R.CONNECTION_ERROR,
                },
            )
        return account

    def login(self, login: str | None, password: str | None) -> Account | None:
        size = len(self.account_manager.get_exceptions())
        account = self.account_manager.login(login, password)
        if account is None:
            self._check_errors(
                size,
                {
                    R.NULL_ARGUMENT,
                    R.UNDEFINED_ERROR,
                    R.CONNECTION_ERROR,
                    R.ALREADY_LOGGED,
                    R.NO_USER_INCORRECT_PASSWORD,
                },
            )
        return account

    def logout(self, account: Account | None) -> bool:
        size = len(self.account_manager.get_exceptions())
        result = self.account_manager.logout(account)
        if not result:
            self._check_errors(
                size,
                {
                    R.UNDEFINED_ERROR,
                    R.NULL_ARGUMENT,
                    R.NOT_LOGGED,
                    R.INCORRECT_SESSION,
                    R.CONNECTION_ERROR,
                },
            )
        return result

    @staticmethod
    def _balance_result(response: R) -> float:
        if response.code == R.SUCCEED and isinstance(response.body, float):
            return response.body
        if response.code == R.INCORRECT_RESPONSE:
            print(response)
            return float("nan")
        raise OperationException(response)

    @staticmethod
    def get_balance(account: Account) -> float:
        return Client._balance_result(account.get_balance())

    @staticmethod
    def withdraw(account: Account, amount: float) -> float:
        return Client._balance_result(account.withdraw(amount))

    @staticmethod
    def deposit(account: Account, amount: float) -> float:
        return Client._balance_result(account.deposit(amount))
