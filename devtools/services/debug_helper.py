import os

import psutil # pip library installed

_process = psutil.Process(os.getpid())

def _log_memory(label):
    '''Simple helper check to print out the current memory being used.'''
    memory_mb = _process.memory_info().rss / (1024 * 1024)
    print(f"[MEMORY] {label}: {memory_mb:.1f} MB RSS")
