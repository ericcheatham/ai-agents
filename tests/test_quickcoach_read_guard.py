import asyncio

import pytest

from tools.quickcoach.read import _click


@pytest.mark.parametrize("name", ["Submit plan", "Skip plan", "Done", "Complete", "Add Exercise", "Count me in"])
def test_refuses_anything_but_navigation(name):
    with pytest.raises(RuntimeError):
        asyncio.run(_click(page=None, name=name))
