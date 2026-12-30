"""File reads that tolerate short Windows sharing conflicts."""
import time


def retry_access(operation):
    for attempt in range(8):
        try:
            return operation()
        except OSError as error:
            if getattr(error, 'winerror', None) not in {5, 32, 33} or attempt == 7:
                raise
            time.sleep(min(2, .05 * 2 ** attempt))
