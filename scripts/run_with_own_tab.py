#!/usr/bin/env python3
"""run_with_own_tab.py — run an apply driver on an exclusive camofox tab.

The shared camofox engine runs a 7-tab pool: an unclaimed CFX_TAB can be reaped
or reassigned to another agent's page mid-application (tab death / competing
drives), which silently corrupts a drive. cfx.own_tab() opens a FRESH tab of its
own, swaps CFX_TAB to it for the block, and restores + closes it on exit — so
the whole form runs inside ONE process on ONE claimed tab (SKILL §15 recovery
path for tab death or a competing drive).

Usage:
  python3 run_with_own_tab.py sites/greenhouse/scripts/gh_apply.py applications/_cfg/x.json
  python3 run_with_own_tab.py sites/smartrecruiters/scripts/apply.py ...
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sites", "_common", "scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

import cfx  # noqa: E402  (repo script on sys.path, not pip-installed)
import runpy  # noqa: E402


def main():
    driver = sys.argv[1]
    sys.argv = [driver] + sys.argv[2:]
    with cfx.own_tab():
        runpy.run_path(driver, run_name="__main__")


if __name__ == "__main__":
    main()
