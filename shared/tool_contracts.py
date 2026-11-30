"""M5 Step 2 controlled fetch contract; fetched text is always untrusted."""

from typing import Annotated

from pydantic import AwareDatetime, Field, HttpUrl, StringConstraints

from shared.contracts import Contract


class FetchRequest(Contract):
    url: Annotated[HttpUrl, Field(max_length=2048)]


class FetchResponse(Contract):
    url: HttpUrl
    text: Annotated[str, StringConstraints(max_length=65536)]
    fetched_at: AwareDatetime
    mock: bool
