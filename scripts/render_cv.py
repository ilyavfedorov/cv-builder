#!/usr/bin/env python3
"""Generic A4 PDF renderer for any candidate's Markdown CV or cover letter.

Wraps render_tanya_cv.py so skills and future candidate onboardings can call a
candidate-neutral entrypoint while keeping render_tanya_cv.py backwards-compatible.
"""

from __future__ import annotations

from render_tanya_cv import main


if __name__ == "__main__":
    main()
