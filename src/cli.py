#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checkout-only compatibility wrapper.

Use `cmms-audit ...` after installation, or `python3 -m cmms_audit.cli ...`.
"""
from cmms_audit.cli import main

if __name__ == "__main__":
    main()
