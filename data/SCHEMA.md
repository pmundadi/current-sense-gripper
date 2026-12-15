# Run CSV format (sim and real)

Locked 2026-12-03. One CSV per run. The sim logger (`sim/src/sim_logger.py`) and the real logger (`analysis/logger.py`, P1.3) write exactly these columns, in this order.

| Column | Meaning | Sim | Real |
|---|---|---|---|
| `t_ms` | Time since the run started, ms | sim time | Pico timestamp |
| `cmd_deg` | Commanded servo angle, degrees (0 = fingers closed) | actuator command | from the PWM pulse width |
| `meas_deg` | Measured servo angle, degrees | from `meas_raw`, same as real (since 2026-12-11) | pot reading through the calibration table (P1.4) |
| `meas_raw` | Raw feedback-pot ADC count | simulated pot count | Pico ADC value, unfiltered |
| `effort` | How hard the servo is pushing, always positive | simulated servo current | INA219 supply current, unfiltered |
| `effort_unit` | Unit of `effort` | `mA` | `mA` |
| `label` | `grasp`, `empty` or `jam`, set from the rig before the run | | |
| `run_id` | Unique per run, e.g. `sim_grasp_007`, `real_jam_012` | | |
| `source` | `sim` or `real` | | |

Rules:
- Log at 200 Hz or faster.
- Never filter or rescale before saving. Filtering and normalizing happen in Phase 3 analysis.
- Real `meas_deg` also has the motor-current shift removed (`POT_COUNTS_PER_MA`, kept in each run's JSON). `meas_raw` and `effort` stay exactly as read, so it can be recomputed.
- Finger gap = 2 x 8.4 mm x angle (radians), so it can always be computed from `meas_deg`.
- Sim runs (since 2026-12-11): meas_raw is a simulated pot count (through pot_cal.json plus the POT_COUNTS_PER_MA current shift) and effort is simulated servo current in mA, so sim and real CSVs read the same way. meas_deg is computed with calibrate.fix_pot + raw_to_deg, like real runs. The servo torque in N*m is kept in each sim run's JSON and data/sim/summary.csv.
