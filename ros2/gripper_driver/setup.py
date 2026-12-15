from setuptools import setup

setup(
    name="gripper_driver",
    version="0.1.0",
    packages=["gripper_driver"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/gripper_driver"]),
        ("share/gripper_driver", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    entry_points={
        "console_scripts": [
            "gripper_driver = gripper_driver.node:main",
            "check = gripper_driver.check:main",
        ],
    },
)
