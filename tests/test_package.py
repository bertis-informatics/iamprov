from importlib.metadata import version
from importlib.resources import files

import iamprov


def test_package_version() -> None:
    assert iamprov.__version__ == version("iamprov")


def test_package_includes_typing_marker() -> None:
    assert files(iamprov).joinpath("py.typed").is_file()
