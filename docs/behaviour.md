# Behaviour model

Pointer and keyboard timing are generated, not replayed. The model is a set of pure functions with an injectable random source, so a seed reproduces a sequence.

## Timing

- Key hold (`dwell`) and inter-key gap (`flight`) use a log-normal distribution, bounded to 45-135 ms and 35-160 ms.
- Clicking adds a bounded hover pause of 30-200 ms on the target before the press.
- Pointer movement follows a cubic path with a perpendicular bow and light jitter; wheel scrolling is split into several easing events.

The old uniform sampler put equal mass on every value in the interval. A Kolmogorov-Smirnov check against a uniform distribution separates the two: the skew-aware sampler scores above 0.06 and more than 1.5 times the uniform control with a fixed seed. The test lives in `tests/unit/test_timing.py`.

## What this does

- A wrong character, backspace and correction sequence, optional per call.
- Tab focus and a pointer drag gesture.
- A small multi-step form helper that fills fields in order, checks focus and clicks submit.
- Skewed hold and flight timing with hover intent.

## What this does not do

- No CDP event timestamps; the timing is in the sleeps between commands.
- No multi-field backtracking or validation-error recovery in the form helper.
- No human calibration sample for the distribution parameters.

These remain candidates for a later behaviour slice. The current model improves the shape of the delays and adds hover intent; it does not claim to defeat behavioural scoring.

## Limits

The bounds and distribution parameters are priors, not measurements from a human sample. A real recording would calibrate them; none was used.
