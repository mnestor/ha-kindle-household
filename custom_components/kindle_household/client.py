"""Talks to the Kindle household app."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

TIMEOUT = ClientTimeout(total=30)
# A search of Hardcover takes up to half a minute.
ASSISTANT_TIMEOUT = ClientTimeout(total=45)


class KindleError(Exception):
    """The app did not do it; the text says why."""


class CannotConnect(KindleError):
    """The app does not answer."""


class WrongKey(KindleError):
    """The app does not accept the key."""


class KindleClient:
    """The app's own port, which takes its key."""

    def __init__(self, session: ClientSession, host: str, port: int, key: str) -> None:
        self._session = session
        self._url = f"http://{host}:{port}"
        self._headers = {"Authorization": f"Bearer {key}"}

    async def _ask(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            async with self._session.request(
                method, self._url + path, headers=self._headers, timeout=TIMEOUT, json=body
            ) as answer:
                if answer.status == 401:
                    raise WrongKey("The app does not accept the key")
                found = await answer.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise CannotConnect("The Kindle household app does not answer") from err
        if answer.status != 200:
            raise KindleError(found.get("error", f"The app answered {answer.status}"))
        return found

    async def state(self) -> dict[str, Any]:
        """Return the counts of every reader and what they share."""
        return await self._ask("GET", "/state")

    async def users(self, users: list[dict[str, str]]) -> None:
        """Tell who can log in, so readers can be chosen from them."""
        await self._ask("POST", "/users", {"users": users})

    async def assistant(self, body: bytes, user: str) -> tuple[int, bytes, str]:
        """Pass one message of the Model Context Protocol on, for this Home Assistant user.

        Returns the app's answer as it is: status, body, content type.
        """
        try:
            async with self._session.post(
                self._url + "/mcp",
                data=body,
                timeout=ASSISTANT_TIMEOUT,
                headers={
                    **self._headers, "Content-Type": "application/json", "X-Kindle-User": user
                },
            ) as answer:
                return answer.status, await answer.read(), answer.content_type
        except (ClientError, TimeoutError) as err:
            raise CannotConnect("The Kindle household app does not answer") from err

    async def new_books(self) -> None:
        """Have the app look for new books now."""
        await self._ask("POST", "/new-books")
