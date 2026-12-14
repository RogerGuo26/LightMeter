# Resume the LightMeter review

**Prototype only. Hold fabrication until via treatment is settled.** No board was ordered, programmed, measured or calibrated. The original main branch remains at `8ba51f3529036165833cddf6ebc822a94387d75d29d60a16e69adf87746a803a`. Work is local to `astra-engineering-review`. Nothing was pushed or submitted for merge.

## Open the changes

Use a recent Git with SHA-256 repository support. Pick **one** route. The complete bundle preserves the commit IDs and has no dependency on GitHub.

```sh
git clone -b astra-engineering-review /path/to/LightMeter-review.bundle LightMeter-review
cd LightMeter-review
git log --oneline origin/main..HEAD
git diff --stat origin/main..HEAD
git diff origin/main..HEAD -- 'PIC Code/LightMeter.X/meter.h'
```

Alternatively, unpack the patch archive and apply the mailbox in a **clean** checkout of the original project with a configured Git identity. Preserve mixed line endings. STEP writer whitespace warnings can occur. Do not use whitespace fixing on these exports.

```sh
git switch -c astra-engineering-review 8ba51f3529036165833cddf6ebc822a94387d75d29d60a16e69adf87746a803a
git -c core.whitespace=cr-at-eol am --keep-cr /path/to/LightMeter-review.mbox
git status --short
git rev-parse 'HEAD^{tree}'
```

Compare the tree to the delivery manifest. Use `git am --abort` if an in-progress import fails. The bundle clone's origin is a local file. Do not publish without owner authorization. Preserve Roger Guo and Jiuchen_win attribution and all Microchip notices. The repository has no general redistribution license. Microchip software and derivatives are for use with Microchip products only.

## What changed and what remains

|Status|Result|
|---|---|
|Verified findings|The prior equation used subject illuminance conventions at a restricted receiver. U2 and the display face the same way. The original production HEX reproduced. The routed board is 1.57 mm while the old CAD assumed 1.00 mm. See [audit and 中文摘要](ENGINEERING_AUDIT.md).|
|Implemented and tested|Host tests cover exposure, packet integrity, controls and bus faults. Both PIC images compiled. Board comparisons and CAD regeneration passed their documented checks. Statistics tests used synthetic inputs only. See [verification](VERIFICATION_REPORT.md).|
|Implemented, awaiting hardware|Geometry-based gain 1, 50 ms exposure sampling, long-wake lock, diagnostic capture, revised spacers, connector envelope and an optional shield need real instruments and a fitted unit.|
|Proposed|Quote filled and capped vias versus a reroute. Prefer wired risers for the first build. Trial shorter bypass loops, brightness changes and alternate optics only against measured problems. See [decisions](DESIGN_DECISIONS.md).|
|Open risks|32 via drill intersections, 36 adapter exclusions, main courtyard conflicts, cell droop, timing, fits, angular and spectral response. Accuracy before shutter rounding is unknown. Full stops alone can add 0.5295 EV.|

## First session

1. Close old KiCad windows. Open the review project in KiCad 10. Run `tests/run.sh`, `python3 tests/test_calibration.py -v`, `python3 tools/check_boards.py` and the [native checks and builds](VERIFICATION_REPORT.md). Inspect the stricter reports. The adapter is PCB only. The archived fit sketch and AVR PDF are unsuitable build references.
2. Follow the [bring-up checklist](BRINGUP_CHECKLIST.md) before buying or powering parts. Measure the finished stack. Use two 2.43 mm insulating spacers only for the nominal 1.57 mm main board. Never attach an external supply or powered programmer with the cell installed.
3. Read the [PIC controls](../PIC%20Code/README.md). Short wake runs live. For one forward reading hold until `---`, release, aim the port at the subject for one second and turn back to read the underlined result. Check this on a real camera.
4. Use the separate diagnostic build for the [calibration protocol](CALIBRATION_PROTOCOL.md). Capture failed attempts too. Freeze the fit before validation. After successful independent validation transfer the gain, retest, rebuild production, verify programming and acquire fresh end-to-end checks. Update the tracked HEX only from the verified production build, recording its hash, model and unit ID. Never substitute the diagnostic image.
