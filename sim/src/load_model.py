import mujoco

# Path to the arm model, relative to the project folder
MODEL_PATH = "sim/models/arm/arm.xml"   # not in the repo, see README "Arm model"

# Parse the XML into a model object
model = mujoco.MjModel.from_xml_path(MODEL_PATH)

# Joints are the moving parts. The range is the (min, max) angle in radians.
print("Joints (name, range):")
for i in range(model.njnt):
    name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, i)
    print(f"  {name}: {model.jnt_range[i]}")

# Actuators are the motors that move the joints.
print("Actuators:")
for i in range(model.nu):
    name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_ACTUATOR, i)
    print(f"  {name}")
