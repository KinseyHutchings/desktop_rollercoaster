# Roller Coaster Designer

## Application Platform

- Implement this as a Python desktop application using Tkinter.
- Use one resizable application window with editor and ride views, built from Tkinter widgets. Draw the track, cart, rider, markers, and plots on Tkinter Canvas widgets.
- Use Pillow for JPEG graph export and list the dependency in `requirements.txt`.
- Keep the application self-contained and suitable for desktop use, with mouse and keyboard interactions.

## Overview

The Python/Tkinter desktop app lets users shape a 2D roller-coaster track with hills and valleys, then ride it while viewing speed, signed G-force, and potential energy. If the track begins uphill, a powered lift pulls the cart to the first crest before gravity takes over. The app blocks tracks predicted to exceed the +4 g / −1 g safety limits.

## Purpose

Let a user design and ride a 2D roller coaster with hills and valleys, including a powered lift hill when the starting track rises, and observe the cart's speed and rider G-force.

## Inputs and Track Editing

- The editor view shows an editable track on a Tkinter Canvas, with control points along it and clearly labeled editing controls in the window.
- The user can select and drag control points to shape the track, add points, and remove selected interior points. The track is drawn as a smooth curve through the control points, which remain ordered from start to finish.
- The first point is the start and the last point is the finish. Both endpoints can be moved vertically while staying at their horizontal bounds, and neither can be removed.
- A track must contain at least two distinct points and have a nonzero length.
- The cart is shown as a square with a stick-figure rider. It is placed at the starting point before the ride begins.
- Let the user select the cart color from four preset choices; show the selected color in both the editor and ride views.
- Selecting **Start** switches the window from editing to the ride view and begins the simulation. The user can pause, resume, or reset the ride.
- If the first point is lower than the next control point, automatically engage a powered lift hill that pulls the cart up to the first crest at 5 m/s, then gives it a 3 m/s push. Otherwise, start from rest at the first point. An uphill start without a clear crest before the finish is invalid.
- The cart is constrained to follow the track.

## Calculations

- Use meters, seconds, kilograms, and meters per second internally. Use gravitational acceleration \(g = 9.81\ \mathrm{m/s^2}\). World height increases upward; screen coordinates are transformed for display.
- Calculate speed from the cart's change in mechanical energy. In the ideal, frictionless case, if the cart has initial speed \(v_0\) at height \(h_0\), its speed at height \(h\) is:

  \[
  v = \sqrt{v_0^2+2g(h_0-h)}
  \]

- Advance motion using elapsed real time between frames, with physics substeps no longer than \(1/60\) second, so the cart's screen movement corresponds to its displayed speed.
- During the powered lift, constrain the cart to 5 m/s. At the first crest, release the cart with a 3 m/s forward speed. The lift and release push supply external energy; use \(v_0=3\ \mathrm{m/s}\) and the crest height as \(h_0\) in the ideal equation after release. For a ride without a lift, \(v_0=0\) at the starting point. The maximum ideal height after release is \(h_0+v_0^2/(2g)\).
- Model rolling resistance as \(a_r = C_{rr}g\cos(\theta)\), with a fixed coefficient \(C_{rr}=0.005\). Model air drag as \(F_d = \frac{1}{2}\rho C_dA v^2\), using fixed air density \(\rho=1.225\ \mathrm{kg/m^3}\) and drag area \(C_dA=0.8\ \mathrm{m^2}\); use total vehicle mass to calculate drag acceleration.
- Estimate stopping distance by projecting forward with local gravity, rolling resistance, air drag, and braking at a net deceleration of at least \(4\ \mathrm{m/s^2}\). Begin braking when the projected stop point plus the cart's front extent would reach or pass the finish; continue braking until the cart comes to rest as its front reaches the finish line.
- Use a fixed cart mass of 225 kg and let the user set rider mass from 20–200 kg (default 75 kg). Use their sum as the total vehicle mass for potential energy and dynamics.
- The ride simulation includes rolling resistance and air drag. Use documented, fixed model parameters for rolling resistance and drag; the total vehicle mass is the fixed cart mass plus the user's rider mass. The ideal equation above is the no-friction reference and validation case, not the speed calculation for a ride with losses.
- Calculate total gravitational potential energy for the cart and rider relative to the track's lowest point: \(U = m_{\text{total}}g(h-h_{\min})\). Display this value in kilojoules. In gravity-only mode, changing rider mass changes potential energy but not speed; normalized G-force in units of \(g\) is also independent of rider mass. The corresponding support/restraint force in newtons does scale with rider mass.
- Treat the cart and rider as a simplified rigid system that follows the track. Calculate the signed rider G-force as the track-normal support/restraint force divided by the rider's weight. Positive values press the rider into the seat; negative values represent restraint loading. For track tangent angle \(\theta\) from horizontal and signed curvature \(\kappa\):

  \[
  n = \cos(\theta) + \frac{v^2\kappa}{g}
  \]

  Curvature is positive for a valley (concave up) and negative for a crest (concave down); estimate it from the local change in tangent angle along the sampled track. At a horizontal valley with radius \(R\):

  \[
  n = 1 + \frac{v^2}{gR}
  \]

  At a horizontal crest:

  \[
  n = 1 - \frac{v^2}{gR}
  \]

- Enforce the same +4 g and −1 g limits during both powered-lift and gravity-driven motion.
- If the cart cannot reach the next crest, it slows, stops, and rolls back along the track under gravity and the modeled resistance.
- If G-force exceeds \(+4g\) or falls below \(-1g\), end the run, mark the location, and report a G-force failure. Do not treat this as an energy-related rollback.
- Before enabling Start, estimate the signed G-force along the reachable ideal run, including lift speed and release push, and block tracks predicted to cross either limit. Identify the first predicted violation and suggest widening the valley/crest or reducing the drop that produced it.
- Begin terrain-aware braking before the finish, then bring the cart to rest as its front reaches the finish line. Report the ride as completed when the front crosses the line.

## Outputs

- Show the cart and rider moving along the track in the ride view, with cart travel directly following simulated velocity and no decorative speed trails.
- During the ride, display speed in mph, signed rider G-force in g, and total gravitational potential energy in kJ. Convert speed from the internal units for display.
- Provide a rider-mass control in kilograms and show rider and total vehicle mass beside the potential-energy readout.
- Show plots of speed (mph) and G-force (g) against distance along the track. Label both axes and identify the current cart position.
- Provide an ideal, frictionless speed reference based on conservation of energy.
- Provide an **Export results** button that saves a CSV summary of the ride and its recorded speed, G-force, and potential-energy samples, including extrema and their track locations.
- Provide a **Save graphs JPG** button that saves the speed and G-force graphs together as a JPEG image.
- Mark the location of a rollback, G-force failure, or finish crossing on the track, and state the outcome. For a rollback, explain that the cart lacked enough velocity to clear the next hill and suggest increasing the starting drop or lowering the next crest.
- Provide an **Edit current track** control in the ride view; selecting it stops and resets the current run and returns to the editor without losing the track or rider-mass setting.

## Look and Feel

- Use a simple, cartoon-like visual style and a stick-figure rider.
- Keep the desktop window uncluttered, with a track-editing Canvas and clear Tkinter controls for adding and removing points.
- Explain that the start and finish can move vertically but stay at their horizontal bounds and cannot be removed; an uphill start uses a powered lift hill to reach its first crest.

- Make the cart, current position, finish line, and any failure marker visually distinct.
- Keep the front and rear tires fixed relative to the cart body as it moves along the track.
- Keep live measurements and plots readable while the ride is running and when the application window is resized.

## Validation

- In ideal mode, verify that a cart starting from rest follows \(v = \sqrt{2g(h_0-h)}\) at points below the starting height.
- Verify that measured cart travel over a timed interval matches the distance implied by its average velocity and Canvas scale, including when rendering takes longer than one frame interval.
- Verify that equal timed intervals produce greater cart travel at greater velocities and less travel at lower velocities, without adding decorative motion trails.
- Verify speed decreases on uphill sections as height increases and that changing rider mass does not change ideal speed.
- On a horizontal valley, verify the G-force against \(n = 1 + v^2/(gR)\); on a horizontal crest, verify it against \(n = 1 - v^2/(gR)\).
- Verify that potential energy is zero at the track's lowest point, increases with cart height, and scales linearly with total vehicle mass.
- Verify that modeled rolling resistance and air drag do not increase the cart's mechanical energy.
- Verify that the cart rolls back when it cannot reach the next crest.
- Verify that crossing either G-force limit ends the run and marks the failure location.
- Verify that the editor blocks tracks predicted to exceed either G-force limit and reports the first unsafe location with a useful track-shaping hint.
- Verify that an uphill start uses a 5 m/s lift to the first crest, releases with a 3 m/s forward speed, and then follows the ideal energy equation relative to the release height and speed, allowing the cart to rise slightly above the crest if its kinetic energy permits; a ride without a lift starts from rest.
- Verify that both endpoints can be moved vertically by dragging and arrow keys, retain their horizontal bounds, and cannot be removed; interior points remain removable.
- Verify that Edit current track returns to an unlocked editor while preserving the current track and rider-mass setting.
- Verify that the front and rear tire positions stay fixed relative to the cart body as it moves over differently sloped track sections.
- Verify that each of the four cart-color choices updates the cart in both editor and ride views.
- Verify that terrain-aware braking begins before the finish and completion is reported when the cart's front reaches the line, including on an uphill final approach.
- Verify that Export results writes the ride outcome, mass, duration, highest/lowest speed and G-force with locations, potential-energy extrema, and recorded sample data; the control is unavailable before a run and after reset.
- Verify that Save graphs JPG creates a readable JPEG containing both the speed and G-force graphs, and that its control is unavailable before a run and after reset.
- Reject tracks with fewer than two distinct points or zero length, and verify that users receive a clear explanation.

## Out of Scope

- Three-dimensional tracks.
- Vertical loops and thrill scoring.
- Wind and environmental effects.
- Detailed structural engineering, restraint design, or biomechanical modeling of riders.

## Build stages

### 1. Mock up the desktop window

- **Build:** Static Tkinter editor and ride views in a single desktop window, including the track Canvas, point-editing controls, rider-mass input, Start button, cart, finish marker, live-readout placeholders for speed, G-force, potential energy, and ideal speed, and graph placeholders.
- **Check:** Editing and ride controls are easy to find, and the coaster drawing and ride measurements are visible together and remain readable in both views. The rider-mass control communicates its range and units. Do not depend on working physics in this stage.

### 2. Build the track model and editor

- **Build:** Store control points in world coordinates (horizontal distance and height in meters) and map them to the track Canvas. Interpolate them with a centripetal Catmull–Rom spline, represented as cubic Bézier spans and sampled in world coordinates for validation and later motion/curvature calculations. Keep points ordered, allow the start and finish endpoints to move vertically while protecting them from removal and keeping them at their horizontal bounds, and support selecting/dragging points, keyboard adjustments, adding/removing interior points, and basic validation. Add a Start over action that restores the starter track after confirmation.
- **Check:** Points remain anchored while edited; the curve updates predictably as the window is resized; the start and finish can move vertically but stay at the horizontal bounds and cannot be removed; invalid, out-of-bounds, or zero-length tracks are rejected with a clear explanation; the Start button is unavailable for invalid tracks. Canceling Start over preserves the current design; confirming it stops any run and restores the starter layout.

### 3. Add ideal motion

- **Build:** Start-at-rest behavior and elapsed-time cart movement constrained to the edited track, using physics substeps no longer than \(1/60\) second; pause/resume/reset controls, rider-mass input, live speed and ideal-speed readouts, and total gravitational potential energy relative to the track's lowest point. Use gravity only; rolling resistance and air drag are not part of this stage.
- **Check:** At points below the starting height, including uphill sections, speed matches \(v = \sqrt{2g(h_0-h)}\); timed screen travel corresponds to the cart's average velocity; changing rider mass changes potential energy but not ideal speed; ideal total mechanical energy remains constant within numerical tolerance; the cart remains on the track and responds correctly to pause, resume, and reset.

### 4. Add G-force calculations and limits

- **Build:** Signed track-normal G-force calculations using the local track tangent and curvature, live G-force display, pre-ride safety validation over the reachable ideal trajectory, and termination with a marked location if either limit is crossed during a run. Provide guidance for revising a track that is predicted to be unsafe and an Edit current track action on the ride drawing. If reporting support/restraint force in newtons, calculate it using the configured rider mass.
- **Check:** Valley and crest results match the specified equations and normalized G-force is independent of rider mass; support/restraint force in newtons scales with rider mass; the starter layout contains multiple hills and valleys and remains within both G-force limits; ordinary track sections produce stable readings; unsafe tracks cannot start and identify the first unsafe location; crossing either limit stops the run, marks the track location, and reports a G-force failure rather than an energy-related rollback; Edit current track preserves the design and unlocks editing.

### 5. Add the powered lift hill

- **Build:** When the start point is below the next point, automatically use a powered lift hill to pull the cart to the first crest at 5 m/s, then give it a 3 m/s forward push. Tracks without an uphill start begin from rest at the start point.
- **Check:** The lift ends at the first crest and releases the cart at 3 m/s; the cart may rise above the release height using its initial kinetic energy; after release, speed follows the ideal energy equation relative to the release height and speed; an uphill start without a clear crest is rejected.

### 6. Add resistance and ride outcomes

- **Build:** Rolling resistance (\(C_{rr}=0.005\)) and air drag (\(\rho=1.225\ \mathrm{kg/m^3}\), \(C_dA=0.8\ \mathrm{m^2}\)) using the configured total vehicle mass, energy-loss behavior, rollback when the cart cannot reach a crest, and terrain-aware braking that begins when the projected stopping point plus the cart's front extent reaches the finish with at least \(4\ \mathrm{m/s^2}\) net deceleration.
- **Check:** Resistance never adds mechanical energy; a cart unable to reach a crest stops and rolls back with its location marked; the cart begins slowing before its front reaches the finish, then brakes to rest and reports completion when the front reaches the line.

### 7. Complete ride feedback and validation

- **Build:** Speed readout in mph, total potential-energy readout in kJ, labeled speed (mph) and rider G-force (g) plots against track distance with current-position indicators, CSV ride-results export, clear rollback/failure/completion markers, and polished visuals that adapt to window resizing. Clear ride data when a new run starts or the user resets, replaces, or edits the track.
- **Check:** Plotted values and units match the live readouts, and each plot cursor follows the cart; potential energy follows cart height; exported ride summaries and samples match the recorded run; rollback, failure, and completion locations are clear; charts and controls remain usable at smaller desktop-window sizes; all validation cases in this spec pass.
