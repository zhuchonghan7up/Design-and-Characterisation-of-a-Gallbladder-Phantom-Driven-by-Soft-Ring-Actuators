# Bench test records

Selected columns from the retained records behind Table 6.2 (single-ring ejection) and Table 6.4 (cumulative collection during cyclic actuation) of the thesis, with a script that recalculates both tables and Table D.1.

```bash
python reproduce_tables.py      # needs Python 3.8+, pandas and NumPy
```

## Files

| Folder | Records | Thesis |
|---|---|---|
| `single-ring/` | 12 trials, three per ring: `tube1-1` to `tube4-3-1` | Section 6.2, Table 6.2, Table D.1 |
| `cyclic/` | Peristaltic `per-cycle-1` to `-3`; simultaneous `tonic-cycle-1`, `-2` and `-3-1` | Section 6.4, Table 6.4, Figure D.1 |

File names are as recorded (Table D.5). `tueb3-3` is R3 trial 3. `tube4-3-1` is the repeat of R4 trial 3 used in Table 6.2; the original `tube4-3` (1.273 mL) is not included. The original record of R1 trial 1 (4.14 mL) was not retained. `tonic-cycle-3-1` is the later of two records of the third simultaneous trial; the earlier record is not included (Section 6.4.4).

## Columns

| Column | Meaning |
|---|---|
| `sequence` | Controller sample number (5 Hz) |
| `elapsed_s` | Time since the control program started (s) |
| `mass_g`, `volume_ml` | Cup mass (g) and volume (mL, density 1.0 g/mL), after tare |
| `pressure_adc`, `pressure_kpa` | Outlet pressure transducer ADC count and gauge pressure (kPa) |
| `weight_valid`, `tare_valid`, `pressure_valid` | Validity flags from the firmware (1 = valid). An invalid pressure reading has a blank `pressure_kpa` |
| `stop_reason` | `Manual stop` once the operator stopped the rings (single-ring records only) |
| `run_id`, `run_mode`, `run_elapsed_s`, `completed_cycles`, `cycle_phase`, `config_command` | Controller run number, mode (P peristaltic, S simultaneous), time from controller start (s), cycle count, phase and the command sent (cyclic records only) |

Rows before the controller start in the cyclic records carry the run number and settings of the previous run with `cycle_phase` = `stopped`.

## Definitions used by the script (Section 6.1, Appendix D.2)

- **Single-ring net collection:** mean cup volume over the final 5.0 s of the usable record (26 readings) minus the mean of the first 10 readings. Time is counted at 200 ms intervals from the first logged sample. R3 trial 1 starts at 17.2 s, after cup handling; R2 trial 2 ends at 32.4 s.
- **Peak pressure rise:** maximum three-point moving average of outlet pressure over windows of three consecutive valid readings, minus the mean baseline pressure.
- **Peak 1 s cup rate:** largest increase in cup volume over five recording intervals.
- **Cyclic collection:** baseline is the mean of all valid readings before the controller start. At each nominal cycle boundary, collection is the mean of the five baseline-corrected readings in the preceding 1 s, excluding the boundary itself.
