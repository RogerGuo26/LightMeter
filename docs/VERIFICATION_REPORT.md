# Verification record · 2026-12-14

## Scope and baseline

Local branch `astra-engineering-review` based on SHA-256 commit `8ba51f3529036165833cddf6ebc822a94387d75d29d60a16e69adf87746a803a`. The original three commits and 82 tracked paths were inventoried with Git history, diff, file sizes and SHA-256. Work used saved files and independent copies. No edits to main or remote writes. The repository skill and all four references were used. The skill's initial inventory missed the second sheet in each prepreg. The corrected extractor counts both, reconciling 1.21 with 1.57 mm. No PCB, library geometry or project rule changes.

Machine was Debian 13 x86-64, GCC 14.2.0, Python 3.12.14, NumPy 2.3.5 and Matplotlib 3.10.8. KiCad 9.0.2 as supplied failed to load the newer board. Final native checks used isolated KiCad CLI 10.0.9 with 10.0.8 symbol/footprint libraries and project libraries. CadQuery 2.8.0 with OCP 7.9.3.1 was installed for reproduction. No PIC board, battery, display assembly, calibrated light, camera, gauge or fab review was available.

## Electrical and layout

Run from the repository root with KiCad 10 on PATH. Use a new external report directory. These commands do not write board data.

```sh
out=$(mktemp -d)
for b in LightMeter.kicad_pcb BatteryCarrier/BatteryCarrier.kicad_pcb DisplayAdapter/DisplayAdapter.kicad_pcb
do
  python3 personal-skills/kicad-efi-pcb/scripts/audit_project.py "$b" --output "$out/$(basename "$b").json"
done
python3 tools/check_boards.py
python3 tools/verify_design.py "$out/rules"
python3 tools/power_budget.py
```

`verify_design.py` performs native schematic ERC, XML netlist export and PCB DRC with JSON, all severities, all track errors, zone refill and schematic parity where a schematic exists. Its second run restores the ignored checks as warnings, removes adapter exclusions and sets both negative display courtyard clearances to zero **only in the disposable copy**. A matching configured baseline is a regression check. Read both sets of counts.

|Board|Configured before and after|Diagnostic copy|
|---|---|---|
|Main|ERC 0. DRC 0. Unconnected 0. Parity 0.|ERC 0. Two courtyard overlaps, six PTH-in-courtyard errors and seven off-center track warnings.|
|Battery carrier|ERC 0. DRC 0. Unconnected 0. Parity 0.|ERC and DRC 0.|
|Display adapter|No schematic or ERC/parity. 0 unconnected. **36 excluded errors**, no others.|36 PTH-in-courtyard errors.|

* The historical KiCad 10.0.7 reports for main and carrier requested errors and warnings. Empty parity arrays alone cannot prove parity was requested. Fresh parity and node sets agree. Main has 71 nets and 199 nodes including NC, carrier 2 and 4. The same 36 excluded object pairs were confirmed before and after by UUID. Front/back, In1 fill and the edited schematic were checked from native SVG exports. The root schematic SVG retains its old drawing style and five KiCad-rendered updated annotations. The coordinate/text comparison differs from the new export only in the printed KiCad version.
* Configured ignored DRC keys on all boards are `missing_courtyard`, `track_not_centered_on_via`, `tuning_profile_track_geometries`, `footprint_filters_mismatch` and `footprint_type_mismatch`. ERC ignores `single_global_label`, `four_way_junction`, `simulation_model_issue` and `footprint_filter`. Diagnostic JSON reported no ignored checks. Main custom rules permit −1 mm for DS1/SW1 and DS3/SW2 only. Without them both pairs overlap and A/B/C terminals lie inside projected courtyards. Seven centering notices involve ISO_B, AP_A, COL10, COL14 and COL06. Six nearest endpoint offsets are below 0.00025 mm. The other COL10 segment joins another within the via land. Inspect on reroute. No unconnected items arose.
* Independent script checks passed for the tracked power, PIC and display pad nets, two mounting axes, main thickness and 36 paired land centers including 0.50 mm display shift. It separately flagged **32 via drill/SMD intersections**. Endpoint supply lengths and power scenarios are in [audit](ENGINEERING_AUDIT.md). The calculation omits etched tolerances and is not an IPC process signoff.

|Unchanged PCB|SHA-256|
|---|---|
|LightMeter|`3647d1a76095d37ea6a7edbffdb090bb2f97b7bb0d0b59d01ef1defd565d9281`|
|BatteryCarrier|`85e85338400c959081ece2e29e4f550592e9eecde8f82e7d778f7ca6efdc7f0c`|
|DisplayAdapter|`05cca48368a9066048774d13d01a50cd44f4fc8eceb40c3eaae3e9f48048663a`|

## Firmware

Installed the official XC8 3.10 Linux FreeMode compiler in isolated user storage and unpacked Microchip.PIC18F-Q_DFP.1.30.487.atpack. The wrapper uses the repository's seven translation units and production Makefile recipes with C99 and -O0. A fresh staging directory, forced rebuild and standard mkdir replace local IDE dependencies. MPLAB-only fixDeps postprocessing is skipped. No compiler warnings were disabled. Use the same tool versions and absolute DFP path. The wrapper leaves a fresh build tree for inspecting the map and listing.

```sh
tests/run.sh
export PATH="/path/to/xc8/v3.10/bin:$PATH"
export DFP_DIR="/path/to/Microchip/PIC18F-Q_DFP/1.30.487"
tools/build_pic.sh production
tools/build_pic.sh diagnostic
python3 tools/compare_hex.py 'PIC Code/LightMeter.X/dist/default/production/LightMeter.X.production.hex' build-pic/production/LightMeter.production.hex
```

|Image|Program / data bytes from XC8|Independent check|
|---|---|---|
|Original main|11,568 / 261|Rebuilt from original inputs. 11,564 addressed bytes identical including configuration. File line endings differed.|
|Review production|12,821 / 273|12,817 addressed bytes identical on a second fresh build. Tracked HEX refreshed.|
|Review diagnostic|13,027 / 292|13,023 addressed bytes identical on second build. Volatile snapshot enabled. Kept out of production path.|

Linux raw HEX SHA-256 values are `7032a3c2a1c62198961cee99f260ebee46950faa5366efaf7861532e515245c9` for production and `6a5a4ad568ea0d3ac11c430b474bcdc30fb248b69c763c5be3ffce5ec5289432` for diagnostics. `compare_hex.py` verifies checksums, EOF, reset/config presence, no overlap and identical address-to-byte maps despite newline differences. The production address/value SHA-256 is `ce0009b7b4208f62b9b8b59f710dbc72476ebd42d993eeeba8a4970c88b727f9`.

All three builds emitted the same 12 warnings. One MCC pragma refers to silicon errata, nine 520 warnings concern unused INT0/1/2 handlers and callbacks, standalone I²C read/registration and IOC handler, 759 concerns unreachable callback code, and 2019 concerns the unassigned low priority vector. Interrupt priorities and multivector operation are disabled. The compiler also reports non-reentrant function duplication and a statically unused null callback. Retain the diagnostics and revisit before enabling callbacks or priority modes. Compilation cannot establish interrupt timing or successful programming.

Host tests ran with GCC C99, -O2, warnings as errors and undefined-behavior sanitizer. Both 1× and 2× gains passed. The independent parity encoder exercises 16 exponents, 16 counters, six mantissas and 27,648 single-bit corruptions of valid packets, plus a known undetectable double error. The numeric sweep checked every shutter transition on both sides, limits, invalid inputs and floating-point results within 0.000001 EV of double precision at sampled points. Largest sampled rounding was 0.527958 EV at gain 1, exact table bound 0.529461 EV. All 16 encoder transitions, bounce, illegal jumps, saturation reversal and index clamping passed.

Scripted host tests exercised the actual foreground loop and driver buffer logic separately. Cases included delayed ready, stale counter, 16-bit wrap, CRC, wrong ID, reserved flags, overload, busy timeout, NACK, partial STOP, late/extra interrupts, power-off during sampling, long wake, stuck button and idle timeout. The held UI sweep found peak 12 simultaneous pixels and 53 pixels per seven slots. The first test stopped during the fourth conversion and correctly aborted it. The complete-sample test now stops later and cancellation has separate coverage. Registers and bus timing are mocked. There is no cycle-accurate simulation or proof of electrical recovery.

## CAD and optics

Run generation only in a copy. KiCad board-only STEP omits the outer copper thickness in the measured solids (main body 1.50 mm, carrier 0.73 mm, adapter 0.91 mm). Use the saved finished stack references. The adapter script imports the outline and holes, then explicitly extrudes 1.00 mm. Its STEP input must use the common XY origin.

```sh
root=$PWD
tmp=$(mktemp -d)
git archive HEAD | tar -x -C "$tmp"
cd "$tmp"
kicad-cli pcb export step --board-only --user-origin 97.5x75mm -o adapter.step DisplayAdapter/DisplayAdapter.kicad_pcb
python3 Enclosure/enclosure.py
python3 Enclosure/optics.py
python3 DisplayAdapter/assembly.py adapter.step
python3 tools/compare_cad.py "$root" "$tmp"
```

Baseline regeneration matched the original fit values, all nine STL bounds and both STEP solid counts and properties within the comparison thresholds. Their **1.00 mm main reference** was stale relative to the routed board. The revised clean run produced 164 enclosure report entries (including dimensions), 21 adapter clearance checks plus dimension fields, all asserted fits passed. Both JSON files matched. Ten STL files including the optional ring had identical bounding extents and maximum volume difference 0.0000594 mm³. Both STEP assemblies imported valid, 17 and 30 solids, maximum extent/centroid difference 0.0000001 mm, maximum volume difference 0.00000184 mm³. This verifies summary geometry, not identity of every face or every triangle.

The optical script tested nominal contact and clearance of the optional ring, axial cone, and eight direct paths at two assumed sensor heights. A 0.02 vs 0.01 mm integration grid differed by <0.00002 sr. These are idealized direct rays. Mechanical envelopes exclude unmodeled joints, deformation and external camera geometry. No spectral simulation or measured field map exists.

## Statistics and evidence gaps

`python3 tests/test_calibration.py -v` passed three synthetic-only groups. The tests recovered a prescribed gain, detected a deliberately shifted holdout without refitting, checked pooled repeatability and the exact table bound, generated a PNG and JSON, counted floor/error/overload attempts, and rejected invalid CRC, duplicated samples, bad metadata and overlapping splits. The initial test incorrectly used a sampled rounding estimate as the theoretical bound. Evaluating adjacent time ratios corrected it. Both CSV templates contain headers only. No measured bias, MAE, RMSE, agreement limits, battery life, optical accuracy or yield can be reported.

**Outstanding gates** include supplier DFM, reference BOM and stack signoff, electrical programming and timing, LED and battery characterization, fit and shoe trials, optical leakage, physical calibration and independent validation. See [checklist](BRINGUP_CHECKLIST.md).
