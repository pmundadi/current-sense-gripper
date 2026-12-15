# ROS 2 Jazzy (Ubuntu 24.04) + MuJoCo, with the gripper_driver package built in.
FROM ros:jazzy-ros-base

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3-pip python3-serial python3-pytest python3-matplotlib \
    && rm -rf /var/lib/apt/lists/*
# The sim backend imports sim/src/gripper_sim.py, which needs mujoco and matplotlib.
# matplotlib + numpy come from apt (ROS uses that numpy); only mujoco comes from pip.
# Ubuntu 24.04 blocks system-wide pip by default; in a throwaway container that's fine.
RUN pip3 install --break-system-packages mujoco

WORKDIR /ws
COPY gripper_driver src/gripper_driver
RUN . /opt/ros/jazzy/setup.sh && colcon build

# Firmware + sim code are mounted here at run time (docker-compose.yml), not copied,
# so edits to config.py or gripper_sim.py show up without a rebuild.
ENV REPO=/repo
# Every shell (including `docker compose exec ... bash`) gets ROS + this package
RUN echo "source /ws/install/setup.bash" >> /root/.bashrc
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
