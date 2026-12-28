# Comparing STOLAR 2.0 surfaces with museum seat heights

This is a descriptive check on an existing collection. The choice of measurement
and summaries below precedes calculation of the differences. The catalogue,
earlier analyses and source counts are already known. This is a new measurement
on the released meshes, separate from the historical experiments in `analyse/`.

## What to measure

Use every full-resolution GLB from STOLAR 2.0.0. Check the object ID, file digest,
units, ground plane and bounds before taking measurements. The reconstruction
uses overall width, height and depth to set the three scales. Agreement on these
three dimensions would be circular. The fitting code does not use the museum's
labelled seat height as a scale.

Look down the Y axis. Cover the footprint of the bounding box with a 96 by 96
grid. At each cell centre record the **highest** triangle intersection in mm
above the floor, rounded to the nearest millimetre. Leave a ray that misses
empty. Columns run from −X to +X, rows from −Z to +Z. Cells can be rectangular.

Use the middle half of both axes (48 by 48 cells). A central patch avoids
many backs and arms without requiring a judgement about the front of a chair.
Record the hit count. If fewer than half the rays hit, withhold the estimate
and mark the patch `sparse`. Otherwise use the median height of the hits.
Record the 10th and 90th percentiles to describe relief. Use linear interpolation.
Mark spans above 60 mm as `uneven`, retaining them in the main comparison.
Repeat the median with the central third and central two thirds to check
sensitivity to the patch boundary. Apply the same half-coverage rule.

This measures a visible surface. It can land on a bar, cushion, footrest or other
part of the object. It does not identify the anatomical sitting point. No
correction for materials, date, type, museum, or model method. No training.

## What to compare

Only compare to `seat_height_cm` with its explicit source label. Exclude
neither large differences nor particular designs. No substitution of an older
interpretation, a seat rail or a default for missing evidence. Report unmatched
records and flagged patches. Never fill a gap in the museum record with a
model value.

Use model minus museum, in cm. Report paired counts, signed mean, absolute
mean, median and 90th percentile of absolute differences, fractions within
2 and 5 cm (inclusive), and the mean absolute difference for a constant
45.5 cm on the same objects. The constant is the comparison in
[the earlier STOLAR analysis](../../analyse/15_resultat.txt), not a new fit.

Report results by source and reconstruction method as well as pooled. Show
coverage by source including those without a labelled seat, and descriptive
results for each patch size. As a sensitivity check give equal weight to
connected groups linked by photo group or any catalogue group, averaging
absolute differences within each group first. Group definitions are imperfect.

The paired objects are a selected subset. Differences combine reconstruction
error, where a museum measured, where the grid landed, and possible catalogue
errors. These observations cannot establish physical accuracy for unmeasured
objects, rank reconstruction methods on a common sample or describe all chairs.
