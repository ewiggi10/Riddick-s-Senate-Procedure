#!/bin/sh
# Rebuild a chapter's text from the scan: structure, markers, then scanning-error fixes.
# Usage: sh run_text.sh <prefix> <first book page>     e.g.  sh run_text.sh adj 1   (Unanimous Consent: uca 1311)
cd "$(dirname "$0")"
P=$1; FIRST=$2
python3 assemble.py ../riddick/${P}_bbox.html $FIRST ../riddick/${P}_doc.json fixes/$P.json && python3 cleanup.py ../riddick/${P}_doc.json fixes/$P.json
