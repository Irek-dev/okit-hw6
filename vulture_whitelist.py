"""Public API used by consumers/tests, not by the src/ import graph."""

from ru.hse.client.ApiClient import ApiClient
from ru.hse.IAuthorizationSource import IAuthorizationSource

ApiClient.ping
IAuthorizationSource.ping
