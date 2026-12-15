"""gripper_driver: ROS 2 node for the current-sensing gripper (P1.8).

Publishes
  /gripper/joint_states  sensor_msgs/JointState  every Pico sample (200 Hz)
                          position = pinion angle (rad, 0 = closed), effort = torque estimate (N*m)
  /gripper/grasp_state   std_msgs/String         result of the latest grip:
                          unknown | closing | grasp | empty | jam | aborted
Services
  /gripper/close         std_srvs/Trigger        start one grip cycle (firmware `run`)
  /gripper/open          std_srvs/Trigger        open now (aborts a running cycle)
Parameters
  backend  real | mock | sim     where the data comes from (see backends.py)
  port     auto = first /dev/ttyACM*, or /dev/ttyACM0, or socket://host.docker.internal:7777
  scene    grasp | empty | jam   mock/sim only: what's between the fingers on the next close

Why topics for data and services for commands: see ros2/README.md.
"""
import math
import queue
import threading

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy, HistoryPolicy
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger

from gripper_driver import backends
from gripper_driver import classifier
import config as C                       # firmware constants
from gripper_logic import raw_to_deg     # same two-point pot calibration the firmware uses

# Sensor stream: newest data matters, a dropped sample doesn't. Best effort never
# retransmits or blocks, so a slow subscriber can't slow the 200 Hz loop down.
SENSOR_QOS = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=10,
                        reliability=ReliabilityPolicy.BEST_EFFORT,
                        durability=DurabilityPolicy.VOLATILE)
# Grasp state: rare and important. Reliable = never silently lost. Transient local =
# the publisher keeps the last message and hands it to anyone who subscribes later
# (like a ROS 1 "latched" topic), so a node started late still knows the current state.
STATE_QOS = QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                       reliability=ReliabilityPolicy.RELIABLE,
                       durability=DurabilityPolicy.TRANSIENT_LOCAL)


class GripperDriver(Node):
    def __init__(self):
        super().__init__("gripper_driver")
        self.backend_kind = self.declare_parameter("backend", "mock").value
        port = self.declare_parameter("port", "auto").value
        self.declare_parameter("scene", "grasp")
        self.nm_per_ma = self.declare_parameter("nm_per_ma", backends.NM_PER_MA).value

        self.link = backends.make_backend(self.backend_kind, port, self.get_parameter("scene").value)
        self.joint_pub = self.create_publisher(JointState, "gripper/joint_states", SENSOR_QOS)
        self.state_pub = self.create_publisher(String, "gripper/grasp_state", STATE_QOS)
        self.create_service(Trigger, "gripper/close", self.on_close)
        self.create_service(Trigger, "gripper/open", self.on_open)

        # Only the reader thread touches the serial link. Service callbacks hand it
        # commands through this queue, so there's never a read and a write racing.
        self.commands = queue.Queue()
        self.busy = False               # True from run_start to run_end
        self.contact_deg = None
        self.last_raw = None
        self.window = ((classifier.REAL_GRASP_MIN_DEG, classifier.REAL_GRASP_MAX_DEG)
                       if self.backend_kind == "real" else
                       (classifier.GRASP_MIN_DEG, classifier.GRASP_MAX_DEG))
        self.publish_state("unknown")
        self.reader = threading.Thread(target=self.read_loop, daemon=True)
        self.reader.start()
        self.get_logger().info("gripper_driver up, backend=%s" % self.backend_kind)

    # ---------- services ----------
    def on_close(self, request, response):
        if self.busy:
            response.success, response.message = False, "busy: a grip cycle is running"
            return response
        if self.backend_kind != "real":
            self.commands.put(("scene", self.get_parameter("scene").value))
        self.commands.put(("send", "run"))
        # Returns at once; the outcome arrives on /gripper/grasp_state (~1 s later).
        response.success, response.message = True, "grip cycle started"
        return response

    def on_open(self, request, response):
        # `stop` aborts a running cycle; `open` only works when the firmware is idle
        self.commands.put(("send", "stop" if self.busy else "open"))
        response.success, response.message = True, "opening"
        return response

    # ---------- serial reader (its own thread) ----------
    def read_loop(self):
        self.link.send("stream 1")
        try:
            while rclpy.ok():
                while not self.commands.empty():
                    kind, arg = self.commands.get()
                    if kind == "scene":
                        self.link.set_scene(arg)
                    else:
                        self.link.send(arg)
                f = self.link.readline()
                if len(f) >= 6 and f[0] == "D":
                    self.on_data(f)
                elif len(f) >= 3 and f[0] == "E":
                    self.on_event(f[2], f[3] if len(f) > 3 else "")
        except Exception:
            if rclpy.ok():
                raise           # a real error. At shutdown, a last publish can fail: ignore it

    def on_data(self, f):
        # D,t_ms,cmd_deg,pot_raw,current_mA,state
        try:
            raw, ma = int(f[3]), float(f[4])
        except ValueError:
            return                      # garbled line
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = ["gripper_pinion"]
        # Remove the motor-current shift, like the firmware: this current belongs to the last pot sample
        pot = (self.last_raw or raw) - C.POT_COUNTS_PER_MA * ma
        self.last_raw = raw
        msg.position = [math.radians(raw_to_deg(pot))]
        msg.effort = [ma * self.nm_per_ma]
        self.joint_pub.publish(msg)

    def on_event(self, name, value):
        if name == "run_start":
            self.busy, self.contact_deg = True, None
            self.publish_state("closing")
        elif name == "contact":
            self.contact_deg = float(value)
            self.publish_state(classifier.classify("contact", self.contact_deg, *self.window))   # answer early
        elif name == "run_end":
            self.busy = False
            self.publish_state(classifier.classify(value, self.contact_deg, *self.window))       # final answer
        elif name in ("stall_cutoff", "hard_max", "error", "limp"):
            self.get_logger().warn("firmware: %s %s" % (name, value))

    def publish_state(self, state):
        self.state_pub.publish(String(data=state))
        self.get_logger().info("grasp_state: %s" % state)


def main():
    rclpy.init()
    node = GripperDriver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass                    # Ctrl+C or `docker stop`: exit quietly
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
