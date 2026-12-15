"""Smoke test client: call /gripper/close once, print what the driver reported.

    ros2 run gripper_driver check

Prints the grasp_state result, the smallest angle seen, and the settled effort: the
median effort 1.0-1.5 s after the close call. That window is after the fingers have
stopped (settle 0.5 s + close ~0.3 s) and before release, for all three scenes. Peak
effort is NOT a useful number: every close starts with a current spike (accelerating
the motor), empty or not. Exits 1 if nothing came back in 5 s.
"""
import math
import sys
import time

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger

from gripper_driver.node import SENSOR_QOS, STATE_QOS


class Check(Node):
    def __init__(self):
        super().__init__("gripper_check")
        self.states, self.min_deg, self.samples, self.t_start = [], 999.0, 0, 0.0
        self.settled = []               # efforts seen 1.0-1.5 s after the close call
        # Subscriber QoS must be compatible with the publisher's (same profiles here)
        self.create_subscription(String, "gripper/grasp_state", self.on_state, STATE_QOS)
        self.create_subscription(JointState, "gripper/joint_states", self.on_joint, SENSOR_QOS)
        self.close = self.create_client(Trigger, "gripper/close")

    def on_state(self, msg):
        self.states.append(msg.data)

    def on_joint(self, msg):
        self.samples += 1
        self.min_deg = min(self.min_deg, math.degrees(msg.position[0]))
        if 1.0 <= time.time() - self.t_start <= 1.5:
            self.settled.append(msg.effort[0])


def main():
    rclpy.init()
    n = Check()
    if not n.close.wait_for_service(timeout_sec=5.0):
        sys.exit("No /gripper/close service. Is gripper_driver running?")
    rclpy.spin_once(n, timeout_sec=0.5)         # collect the latched state first
    n.states.clear()
    n.samples, n.min_deg, n.settled = 0, 999.0, []
    t_start = n.t_start = time.time()
    fut = n.close.call_async(Trigger.Request())
    rclpy.spin_until_future_complete(n, fut, timeout_sec=5.0)
    print("close ->", fut.result().success, fut.result().message)
    t0 = time.time()
    # Wait for the cycle's verdict: the first state after "closing"
    while time.time() - t0 < 5.0:
        rclpy.spin_once(n, timeout_sec=0.1)
        if "closing" in n.states and n.states[-1] != "closing":
            break
    t1 = time.time()
    while time.time() - t1 < 2.5:                # let the cycle finish (hold + release)
        rclpy.spin_once(n, timeout_sec=0.1)
    if not n.states or n.states[-1] == "closing":
        sys.exit("No result on /gripper/grasp_state")
    rate = n.samples / (time.time() - t_start)
    print("result: %s  (states seen: %s)" % (n.states[-1], " -> ".join(n.states)))
    settled = sorted(n.settled)[len(n.settled) // 2] if n.settled else float("nan")
    print("joint_states: %.0f Hz, min angle %.1f deg, settled effort %.3f N*m"
          % (rate, n.min_deg, settled))
    n.destroy_node()
    rclpy.shutdown()
