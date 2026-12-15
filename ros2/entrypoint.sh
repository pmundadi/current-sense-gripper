#!/bin/bash
# Load ROS and the built package, then run whatever command was given
source /opt/ros/jazzy/setup.bash
source /ws/install/setup.bash
exec "$@"
