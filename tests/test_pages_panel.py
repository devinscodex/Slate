import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pages_panel as pp  # noqa: E402


def test_drop_index_before_first_page_whose_midpoint_is_below():
    tops, heights = [10, 110, 210], [100, 100, 100]
    assert pp.drop_index(0, tops, heights) == 0
    assert pp.drop_index(59, tops, heights) == 0
    assert pp.drop_index(61, tops, heights) == 1
    assert pp.drop_index(500, tops, heights) == 3


def test_to_move_index_counts_only_pages_that_stay():
    # move page 0 to before page 3 (pages 1, 2 stay in front of it)
    assert pp.to_move_index([0], 3) == 2
    # dropping a block just after itself changes nothing
    assert pp.to_move_index([1, 2], 3) == 1
    assert pp.to_move_index([4], 0) == 0
    assert pp.to_move_index([2], 5) == 4


def test_range_select_is_inclusive_either_direction():
    assert pp.range_select(2, 5) == [2, 3, 4, 5]
    assert pp.range_select(5, 2) == [2, 3, 4, 5]
