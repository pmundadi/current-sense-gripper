#!/bin/bash
# Runs INSIDE the container. For mock and sim: start the driver, then one grip per scene.
# Expected: result matches the scene (grasp/empty/jam) and joint_states at ~200 Hz.
#   docker compose run --rm gripper bash /repo/ros2/smoke_test.sh
for backend in ${BACKENDS:-mock sim}; do
  ros2 run gripper_driver gripper_driver --ros-args -p backend:=$backend > /tmp/drv_$backend.log 2>&1 &
  sleep 4                                       # let it start and discover
  for scene in grasp empty jam; do
    ros2 param set /gripper_driver scene $scene > /dev/null
    echo "== $backend / $scene"
    ros2 run gripper_driver check 2>&1 | tail -2
  done
  pkill -f "lib/gripper_driver/gripper_driver"; sleep 1
  echo "-- warnings ($backend):"
  grep -E "WARN|ERROR|Trace" /tmp/drv_$backend.log || echo "(none)"
done
