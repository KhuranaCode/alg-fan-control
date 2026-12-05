# Sources and license

Application, helper, installer and tests: GPL-2.0-only. See LICENSE.

The bundled community kernel driver is from:
https://github.com/VekariaNeel/acer-alg-control-center

Pinned commit: e4394c0ea298feaa0c282de5175aa730ed6c30e6
Retrieved November 15, 2026.

Upstream files copied unchanged from ControlCenterLinux/driver/:
- acer_al15g52.c
- acer_controls.h
- acer_protocol.h
- PROTOCOL.md

Their SPDX headers specify GPL-2.0-only. Original author notices and comments
are preserved. The short Kbuild Makefile and dkms.conf are supplied by this
package. No vendor driver binary or firmware is included.

Telemetry decoding matches upstream ControlCenterLinux/acer.py:
256-byte hex buffer, CPU temperature byte 18, GPU temperature byte 21,
CPU fan tach period bytes 2-3 big-endian; RPM = 2156250 / period.
Zero period means stopped. 0xffff and implausible values are unavailable.

Upstream acer_controls.h and acer_protocol.h establish the asymmetry:
fan_offset writes take percentages 0-100; reads expose raw GFOF 0-255.
Only firmware Auto (logical 0) and Maximum (logical 1) are writable here.
Custom (logical 6) is shown read-only if another utility selected it.

The GUI has no demo mode or canned readings. Any screenshot supplied alongside
this package is a development preview using explicitly simulated test inputs,
not a measurement from the laptop.
