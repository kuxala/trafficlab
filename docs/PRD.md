# Intersection study from camera footage

## Feature Purpose
A traffic engineer gives the system one fixed-camera video of a signalised intersection and receives a study
of that intersection: what was measured, a simulation validated against the footage, and tested changes to the
signal plan with their simulated effect and uncertainty. It replaces a manual turning-count survey plus a
hand-built model, and it never states a simulated effect as a real one.

## List of Features
- **Site description.** The engineer writes one `site.json` per intersection: arms with bearings, lanes and the
  movements each lane allows, crosswalk widths, the signal phases, and polygons drawn on a video frame marking
  where each arm enters and exits the view. Each value is labelled measured, estimated or assumed. A file that
  references an unknown arm or movement is rejected with the offending name.
- **Vehicle tracking.** The system detects cars, buses, trucks and motorcycles in the video, sampled at about
  10 frames per second, and gives each vehicle one identity for as long as it is visible. No language model
  looks at frames.
- **Measurements.** From the tracks the system produces, per 5-minute interval: vehicles per turning movement
  and class, stopped vehicles per approach every 5 seconds, and each vehicle's time on its approach. It reports
  how many tracks could not be assigned a movement. The first two thirds of the footage is the calibration
  window; the last third is held out and is used only for validation.
- **Manual check of the camera pipeline.** A person counts two 5-minute intervals by hand. The report shows the
  automatic count beside the manual count per movement. Until that comparison exists, counts are labelled
  unverified.
- **Digital twin.** The system builds a microscopic simulation of the intersection from `site.json` and the
  measured demand, fits driver parameters on the calibration window, and reports how far simulated queues and
  delays are from the observed ones in the held-out window. Parameters that were not fitted are labelled assumed.
- **Interventions.** The system evaluates the observed signal plan, an identical no-op copy, the Webster
  analytic plan, and a searched plan. A candidate plan is rejected if any green is shorter than its vehicle
  minimum or its pedestrian crossing time (7 s plus crosswalk width at 1.2 m/s), if yellow is under 3 s, or if
  the cycle exceeds 150 s. Lane re-allocation within the existing road width is evaluated the same way when
  time allows. Turn bans are not evaluated until a rule says where the banned drivers go.
- **Evidence.** Every plan is scored on 10 random seeds the search never saw, paired with the baseline, at 80%,
  100% and 120% of measured demand. The report gives mean delay, 95th-percentile delay, maximum queue,
  throughput, vehicle-hours lost and the worst approach relative to the mean, each change with a 95% interval.
  A change is called an improvement only if its interval excludes zero and it is larger than the run-to-run
  noise; otherwise the report says "no detectable difference". That outcome is a valid result and is shown.
- **Demo view.** One screen shows the footage with tracked vehicles, the measurements, and the baseline and
  the proposed plan animated side by side with their numbers. If the inputs are synthetic the screen carries a
  banner saying so.
- **Privacy.** Raw footage stays on the recording device and the processing laptop and is never committed or
  uploaded. Published video is downscaled and has every detected person blurred.
