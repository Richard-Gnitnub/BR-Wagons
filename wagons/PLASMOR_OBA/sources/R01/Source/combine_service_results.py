#!/usr/bin/env python3
"""Compatibility entry point for service aggregation with full final adoption.
The common finaliser verifies the exact candidate-to-final chain and also
refreshes the related independent wrappers; incomplete trials stay NOT RUN.
"""
import argparse
from pathlib import Path
from finalise_independent_records import finalise
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a=ap.parse_args();finalise(a.root)
