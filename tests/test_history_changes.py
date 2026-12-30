"""What the weekly pull request says has changed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))


def test_a_new_date_alone_is_not_a_change():
    from history_changes import changes
    before = "name,value,as_of\nA,1,2026-12-21\nB,2,2026-12-21\n"
    assert changes(before, before.replace("12-21", "12-28")) == []
    assert changes(before, "name,value,as_of\nA,1,2026-12-28\nB,3,2026-12-28\n") == ["-B,2", "+B,3"]
