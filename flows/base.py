"""Base class for all flows: unified interface run(page, **kwargs)."""

from abc import ABC, abstractmethod
from typing import Any

from patchright.sync_api import Page


class BaseFlow(ABC):
    """Base flow: accepts page and optional kwargs, returns bool or int."""

    name: str = "base"

    @abstractmethod
    def run(self, page: Page, **kwargs: Any) -> bool | int:
        """
        Run the flow on the page.
        Returns: True/False for success/failure or int (e.g. count of processed rows).
        """
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r}>"
