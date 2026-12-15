"""Run: python3 -m pytest ros2/gripper_driver/test (no ROS needed)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "gripper_driver"))
from classifier import classify  # noqa: E402


def test_no_contact_is_empty():
    assert classify("no_contact", None) == "empty"


def test_contact_in_window_is_grasp():
    assert classify("contact", 50.0) == "grasp"


def test_contact_near_open_is_jam():
    assert classify("contact", 90.0) == "jam"


def test_trip_before_contact_is_jam():
    assert classify("stall_cutoff", None) == "jam"


def test_trip_while_holding_keeps_grasp():
    assert classify("stall_cutoff", 50.0) == "grasp"


def test_abort():
    assert classify("abort", None) == "aborted"
