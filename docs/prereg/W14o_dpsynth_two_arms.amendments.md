# W14o — amendments

## A1 (2026-11-14): a restart after the container ran out of memory, decided before any bound was read

The `data_derived` arm's container was stopped by the kernel's out-of-memory killer (Docker event
`oom`, exit code 137) after 104 of 200 fits, under the 6 GB memory limit given to the container.
Memory grows across fits within one process, as it does for smartnoise-synth, which the W14l to
W14n runners restart every 8 fits for the same reason. The fit that was running when the process
was killed wrote no record, so it is run again with its own preregistered seed; no record was
removed or rewritten. The arm was resumed in a new container until all 200 fits were recorded; the resumed container was killed the same way once more, after fit 196, and a third finished the last four.
Nothing else changed: the same canaries, seeds, guesses and bound.

The `declared` arm completed its 200 fits in one container.

Disclosure: before the kill was noticed, `--summarise` was run on the partial records and printed
them (O2 and O3 "not testable"; the 104 completed runs had 520 of 520 guesses correct and no excluded
canary appearing). The decision to resume was taken because the arm was incomplete, and would have
been the same whatever those counts were; nothing else was changed after seeing them.
