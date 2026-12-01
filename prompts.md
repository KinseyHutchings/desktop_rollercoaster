# Request log

## 2026-11-30
- Asked: Update `spec.md` to describe a Python desktop app using Tkinter; don't build anything.
- Changed: Updated `spec.md` with the Python/Tkinter desktop target, resizable window and Canvas UI, and desktop-specific build-stage wording. No application code was built.
- Worked: Yes; the spec now describes the requested desktop app.

- Asked: Reread `spec.md` to ensure it describes a Python desktop app using Tkinter; don't build anything.
- Changed: Reviewed the full spec. It consistently specifies Python/Tkinter, a resizable desktop window, Canvas-based track and ride views, desktop controls, and desktop-specific build stages; no further spec edits were needed. No application code was built.
- Worked: Yes; the spec already meets the requested description.

- Asked: Read `spec.md` and build the described desktop app, using `index.html` as a behavior reference.
- Changed: Added `main.py`, a Tkinter desktop app with an editable track canvas, point controls, rider-mass setting, spline sampling and G-force safety checks, powered lift, ride physics with resistance and terrain-aware braking, ride outcomes, readouts, and live plots. No application tests were run.
- Worked: Implemented the requested app in source; runtime behavior has not been exercised.

- Asked: Run all validation cases in `spec.md` against velocity, G-force, and other calculations; report expected versus actual values.
- Changed: Ran headless calculation and simulation checks. Fixed the starter track so its predicted G-force stays within limits, and fixed rollback detection at a near-zero velocity reversal. Verified energy, G-force, resistance, lift, rollback, braking, edit/reset state, and invalid-track cases. No persistent test files were added.
- Worked: Yes for headless-exercisable cases; Tkinter rendering and resize checks could not be exercised because there is no display server (`DISPLAY` is unset).

- Asked: Rerun all validation cases in `spec.md` and report expected versus actual values.
- Changed: Re-ran 25 calculation, safety, ride-simulation, editor-interaction, and Tk resize/UI checks against `main.py`; compiled the application with `py_compile`. No application code or persistent test files were changed.
- Worked: All 25 harness checks passed. Rolling-resistance/drag energy declined by 1,602.015 J overall, with a maximum per-tick numerical increase of 1.873 J (0.00435%); this caveat is reported alongside the results.

- Asked: Adjust the rollercoaster cart so its wheels touch and follow the track, and make the person appear in the cart.
- Changed: Reworked the Tkinter cart drawing so each wheel is positioned from a nearby sampled track point and the hull, seat, rider, and lap bar rotate with the local track tangent.
- Worked: Yes; compilation passed, and rendered-canvas checks at five track positions found two wheels with zero measured center offset from their intended sampled contact positions.

- Asked: Keep the tires on the car in the same location at the front and back of a reasonable roller-coaster car.
- Changed: Moved the wheel positions outward so their centers are ±15.5 px from the cart center, near the ends of the 40 px body.
- Worked: Yes; compilation passed, the straight-track wheel spacing measured 31 px, and track-contact checks at four ride positions had zero measured offset.

- Asked: Keep the tires from shifting relative to the moving car, and complete the ride when the car's front crosses the finish.
- Changed: Anchored both tire centers to fixed front/rear positions in the cart frame; adjusted braking to account for the cart's front extent and report completion at its crossing; updated the related finish and tire checks in `spec.md`.
- Worked: Yes; compilation passed, tires held their local positions at four track locations, and the uphill-finish run stopped with the cart front exactly at the finish line.

- Asked: Make the rollercoaster car's motion correspond to its displayed velocity.
- Changed: Advanced physics from measured elapsed time between rendered frames, subdividing elapsed time into steps of at most 1/60 second; updated motion-validation wording in `spec.md`.
- Worked: Yes; at 10 m/s over 0.251 s, the car moved 2.505 m (13.88 px), matching the velocity-based expected distance; finish and rollback simulations also passed after the change.

- Asked: Add a button to export ride results, including highest/lowest velocity and G-force.
- Changed: Added an Export results control that writes a CSV summary with speed/G-force/potential-energy extrema and their locations, ride metadata, and the recorded sample series; documented the export in `spec.md`.
- Worked: Yes; the generated CSV contained 17 summary metrics and 842 aligned samples, with extrema matching the simulation history. The control was enabled after start and disabled after reset.

- Asked: Let the user change the rollercoaster car color with 3–4 selectable choices.
- Changed: Added a four-choice cart-color selector in the editor and made the selected color update in both editor and ride views; documented the choices in `spec.md`.
- Worked: Yes; all four choices rendered with the correct color in both views, and the selector remained visible at the minimum window size.

- Asked: Let the user move the start and finish points without being able to delete them.
- Changed: Enabled vertical dragging and arrow-key adjustment for both endpoints while keeping their horizontal positions fixed and protecting them from deletion; updated the editor guidance and `spec.md`.
- Worked: Yes; dragging and arrow keys changed endpoint heights without changing horizontal positions, endpoint delete attempts left the track unchanged, and interior-point removal still worked.

- Asked: Rerun all validation cases in `spec.md` and confirm they still pass.
- Changed: Reran 88 named checks across physics, simulation, editor, visuals, resize behavior, and CSV export, plus focused checks for export metrics and lift-phase safety. Fixed rollback-marker classification so "rolled backward" outcomes use the rollback marker.
- Worked: All checks passed within a 0.005% numerical-integration tolerance: mechanical energy fell by 130.473 J over the measured run, with a maximum per-step increase of 2.403 J (0.00466%).

- Asked: Add a button to save the speed and G-force graphs as a JPG.
- Changed: Added a Save graphs JPG button that creates a combined JPEG from both ride histories, documented the feature, and declared Pillow in `requirements.txt`.
- Worked: Yes; verified a 1200×780 JPEG contains both colored graph curves, the button state follows ride data availability, and cancel/save-error paths behave correctly.

- Asked: Make the rollercoaster car visibly move faster as velocity increases and slow down as velocity decreases.
- Changed: Added subtle motion trails behind the cart whose length scales with speed, disappear near rest, and reverse to trail behind the cart during rollback; documented the visual and physics-preservation requirements in `spec.md`.
- Worked: Yes; measured 2, 10, and 20 m/s producing 7.215, 36.104, and 72.084 Canvas px/s respectively, and verified the trails respond to speed without changing the physics-based cart position.

- Asked: Remove the speed trails and simply make the cart travel faster as velocity increases and slower as it decreases.
- Changed: Removed the decorative trails and updated `spec.md` to require direct velocity-based cart movement without speed effects. The existing simulation advances track distance using average velocity over elapsed time.
- Worked: Yes; measured 2, 10, and 20 m/s over equal 0.25 s intervals, producing 1.804, 9.026, and 18.021 px of travel, with no motion-trail Canvas items.

## 2026-12-01
- Asked: Write a short README.md describing what the app does, which packages to install, and the command to start it.
- Changed: Added `README.md` describing the coaster designer, Python/Tkinter requirement, Pillow installation, and `python3 main.py` startup command.
- Worked: Yes; the README reflects the app and its declared dependency.

- Asked: Add the requests made in this chat to `prompts.md` in an Asked/Changed/Worked format.
- Changed: Added a request-log entry using the existing format.
- Worked: Yes; the README request and this request were recorded.

- Asked: Add changes made and future changes to the end of the prompts log.
- Changed: Added a log entry at the end and established appending future changes as they are made.
- Worked: Yes; this request is recorded, and subsequent changes will be logged at the end.

- Asked: Append the three earlier requests to the end of `prompts.md` in the same format, and append future changes there too.
- Changed: Added the three earlier requests to the end of the log and recorded this request.
- Worked: Yes; all four requests are recorded at the end, and future changes will be appended there.

- Asked: Create feature-by-feature commits for the prompts in this log, grouped into the spec, first working version, validated version, and later features, without removing code.
- Changed: Inspected the Git history and found that the root commit already contains the complete 1,192-line application; no intermediate source snapshots or feature-specific code commits are available. No history was rewritten to avoid fabricating code changes.
- Worked: Not yet; reliable feature-level commits require the historical source versions or patches. Estimated manual reconstruction and verification effort: 4–8 hours.

- Asked: Estimate how long it would take to add a new branch with commits for each prompt.
- Changed: Estimated that creating the branch itself takes seconds, while manually reconstructing and verifying feature-by-feature code commits would take about 4–8 hours.
- Worked: Yes; the estimate and limitation from the missing historical source snapshots are recorded.
