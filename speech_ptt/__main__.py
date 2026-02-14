from __future__ import annotations

import sys
import traceback
from pathlib import Path

from speech_ptt.cli import parse_args
from speech_ptt.main import main


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BaseException:
        # Best-effort error capture for hotkey integration.
        err_path: str | None = None
        try:
            args = parse_args(sys.argv[1:])
            err_path = getattr(args, "error_file", None)
        except BaseException:
            err_path = None

        # Don't treat a clean SystemExit(0) as an error.
        if isinstance(sys.exc_info()[1], SystemExit) and getattr(sys.exc_info()[1], "code", 1) in (0, None):
            raise

        if err_path:
            p = Path(err_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(traceback.format_exc(), encoding="utf-8")
        raise
