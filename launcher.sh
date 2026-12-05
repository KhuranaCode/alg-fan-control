#!/bin/sh
# Do not run the graphical app as root. Only its helper needs approval.
exec /usr/bin/python3 -E -s /usr/local/lib/alg-fan-control/app.py
