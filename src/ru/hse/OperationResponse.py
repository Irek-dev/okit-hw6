import base64
import json
from binascii import Error as Base64Error
from io import BytesIO
from typing import ClassVar

from javaobj import load


class OperationResponse:
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    NOT_LOGGED_RESPONSE: ClassVar["OperationResponse"]
    INCORRECT_SESSION_RESPONSE: ClassVar["OperationResponse"]
    CONNECTION_ERROR_RESPONSE: ClassVar["OperationResponse"]

    def __init__(self, code: int, body: object = None):
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        if self.body is None:
            return str(self.code)
        if isinstance(self.body, OperationResponse):
            return f"{self.code}|3|{self.body.to_result_string()}"
        if isinstance(self.body, str):
            return f"{self.code}|1|{self.body}"
        return f"{self.code}|4|{json.dumps(self.body, allow_nan=False)}"

    @classmethod
    def from_string(cls, string: str) -> "OperationResponse":
        code_text, separator, remainder = string.partition("|")
        try:
            code = int(code_text)
            if code >= 0:
                if not separator:
                    return cls(code)
                mode, payload_separator, payload = remainder.partition("|")
                if payload_separator:
                    return cls(code, cls._decode_body(mode, payload))
        except (ValueError, RuntimeError):
            return cls(cls.UNDEFINED_ERROR, string)
        return cls(cls.UNDEFINED_ERROR, string)

    @classmethod
    def _decode_body(cls, mode: str, payload: str) -> object:
        if mode == "1":
            return payload
        if mode == "2":
            return cls._response_from_string(payload)
        if mode == "3":
            return cls.from_string(payload)
        if mode == "4":
            return json.loads(payload)
        raise ValueError(f"Unknown response mode: {mode}")

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONCE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        label = self.code_to_error_message(self.code)
        return label if self.body is None else f"{label}[{self.body}]"

    @staticmethod
    def _response_from_string(string: str) -> int | float:
        try:
            decoded = base64.b64decode(string, validate=True)
            if not decoded:
                raise ValueError("Empty Java response")
            value = load(BytesIO(decoded))
        except (
            Base64Error,
            IndexError,
            ValueError,
            OSError,
            TypeError,
            RuntimeError,
            EOFError,
        ) as error:
            raise RuntimeError("Invalid Java response") from error
        number = getattr(value, "value", None)
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise RuntimeError("Expected a numeric Java response")
        return number


OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(OperationResponse.NOT_LOGGED)
OperationResponse.INCORRECT_SESSION_RESPONSE = OperationResponse(
    OperationResponse.INCORRECT_SESSION
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR
)
