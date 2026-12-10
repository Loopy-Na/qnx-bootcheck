# Demonstration recording

A 59.6-second recording was generated from actual command output. Pacing is edited for readability; it is not a boot-latency measurement. No simulated success output is inserted.

1. Run `python3 bootcheck.py integration/late-linker.bld --strict --lang en`. Show L101 on the first probe launch and the execution-order timeline.
2. Run `bash integration/verify.sh` in the activated QNX SDP 8.0 environment. It compiles the probe, builds both images, and streams actual QNX guest output. The normal guest succeeds; the defect guest reports error 83 and then recovers after the linker alias is created. The script verifies the output before reporting success.
3. Run `python3 bootcheck.py integration/normal.bld --strict --lang en`. Show the repaired configuration's report.
4. Run `python3 -m unittest discover -s tests -v`. Show 28 passing checks, including captured-evidence verification and rejection of missing or reordered output.

The video captions are in English. No music, external stock footage, or third-party logos are included. QNX startup notices remain visible. The VM termination messages result from deliberately stopping each idle test VM after 20 seconds.

Public YouTube demonstration: https://youtu.be/XjCKR7nLMBs

Published on December 10, 2026. YouTube processing and checks completed without reported issues. The project was submitted to the QNX Global Hackathon on the same date: https://devpost.com/software/qnx-bootcheck
