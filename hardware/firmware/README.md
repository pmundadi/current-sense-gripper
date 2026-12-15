# Pico firmware (P1.2) + laptop tools (P1.3, P1.4 prep)

MicroPython on a Raspberry Pi Pico. 200 Hz loop: read pot (ADC) + current (INA219),
run the gripper state machine, set the servo pulse, stream one line over USB.

| File | Runs on | What |
|---|---|---|
| `config.py` | Pico + laptop | Every pin, threshold, limit and timing. The only file you edit. |
| `gripper_logic.py` | Pico + laptop | State machine: grip cycle, contact detection, hold, stall cutoff. No hardware code. |
| `ina219.py` | Pico | Minimal INA219 driver (shunt voltage / 0.1 ohm = current). |
| `main.py` | Pico | Hardware + 200 Hz loop. Auto-runs at power-up. |
| `mock_pico.py` | laptop | Fake Pico: real `gripper_logic.py` + simulated servo, same serial protocol. |
| `test_logic.py` | laptop | 29 checks of the state machine against the fake Pico. |
| `analysis/logger.py` | laptop | P1.3: one CSV per run in `data/real/` (schema: `data/SCHEMA.md`) + a `.json` of events. |
| `analysis/calibrate.py` | laptop | P1.4: `jog` (find pulse limits), `sweep` (pot -> angle -> gap table), `blocks` (grasp window). |

Pins: servo GP15 (pin 20), pot GP26/ADC0 (pin 31), INA219 SDA GP16 (pin 21) / SCL GP17 (pin 22),
optional abort button GP14 (pin 19) to GND, onboard LED = "running".

## Now, without hardware
```
cd ~/robotics-learning && source .venv/bin/activate
pip install pyserial mpremote
python hardware/firmware/test_logic.py
python analysis/calibrate.py sweep --mock
python analysis/calibrate.py blocks --mock
python analysis/logger.py --label grasp --runs 5 --no-prompt --mock --plot
```
Mock output goes to `data/mock/` and `hardware/calibration/mock/`, never to `data/real/`.

## Bring-up order when parts arrive
1. Flash MicroPython: hold BOOTSEL, plug in, drag the Pico `.uf2` from micropython.org onto the RPI-RP2 drive.
2. Copy the firmware: `mpremote cp hardware/firmware/{config,gripper_logic,ina219,main}.py : + reset`
3. P1.1 first (feedback voltage < 3.3 V, stall current). Then set `CONTACT_MA`, `STALL_MA` (~70% of stall),
   `HARD_MAX_MA` (above stall) in `config.py` and copy it again (`mpremote cp hardware/firmware/config.py : + reset`).
4. Servo horn/gear OFF the racks first: `python analysis/calibrate.py jog`. Then on the gripper: find
   `PULSE_CLOSED_US` (fingers just touch, current near idle) and `PULSE_OPEN_US`. Paste, copy, reset.
5. `python analysis/calibrate.py sweep` with calipers -> paste `POT_RAW_CLOSED/OPEN`, copy, reset.
6. Stall-cutoff test before any long run: set `HOLD_ENABLED = False`, run one grasp, confirm it opens after ~1 s.
7. `python analysis/calibrate.py blocks`, then `python analysis/logger.py --label grasp --runs 30` etc.

Close `mpremote`/Thonny before running the logger: only one program can hold the serial port.
If the Pico can't keep 200 Hz or lines get lost, each run's summary line says so ("!! rate" / "!! gap").

## Serial protocol
Laptop -> Pico: `run`, `stop`, `open`, `goto <deg>`, `pulse <us>`, `stream 0|1`, `info`, `ping`, `overruns`.
Pico -> laptop: `D,t_ms,cmd_deg,pot_raw,current_mA,state`, `E,t_ms,event,value`, `I,key=value,...`.
`t_ms` restarts at 0 on each `run`.
