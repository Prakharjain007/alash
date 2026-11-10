"""Request models for privacy and data-rights actions."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints


class DeleteStudioIn(BaseModel):
    confirm_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
