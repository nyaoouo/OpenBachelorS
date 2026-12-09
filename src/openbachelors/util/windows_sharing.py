from errno import EACCES
import os
from time import sleep


def retry_windows_sharing(operation, *args):
    """Calls operation, retrying briefly while Windows reports a sharing violation."""
    for retry in range(11):
        try:
            return operation(*args)
        except PermissionError as error:
            # Windows can report a concurrent replace as either WinError or CRT EACCES.
            winerror = getattr(error, "winerror", None)
            sharing = winerror in (5, 32, 33) or (winerror is None and error.errno == EACCES)
            if os.name != "nt" or not sharing or retry == 10:
                raise
            sleep(0.02)
