from pathlib import Path
import runpy

import pytest


same_contents = runpy.run_path(str(Path(__file__).resolve().parents[1] / "projects/amazon-mvp/tools/verify_bundle.py"))["_same_contents"]


@pytest.mark.parametrize("left,right,equal", [
    (b"a\r\nb\r\n", b"a\nb\n", True),
    ("ação\r\n".encode(), "ação\n".encode(), True),
    (b"a\r\n", b"b\n", False),
    (b"a \n", b"a\n", False),
    (b"a\r", b"a\n", False),
    (b"\xff\r\n", b"\xff\n", False),
    (b"\0\r\n", b"\0\n", False),
    (b"\0\xff", b"\0\xff", True),
])
def test_copied_file_equivalence(left, right, equal):
    assert same_contents(left, right) is equal
