"""Bounded retry helper for explicitly transient errors."""
import time
from typing import Callable, TypeVar
T=TypeVar('T')
RETRYABLE=(TimeoutError,ConnectionError)
def retry(operation: Callable[[],T], *, attempts:int=3, base_seconds:float=.25, inject_failure:bool=False, on_attempt:Callable[[int,str,str],None]|None=None)->T:
    failed=False
    for attempt in range(1,attempts+1):
        try:
            if inject_failure and not failed:
                failed=True
                raise TimeoutError('simulated transient failure')
            result=operation()
            if on_attempt: on_attempt(attempt,'success','')
            return result
        except RETRYABLE as exc:
            if on_attempt: on_attempt(attempt,'failure',type(exc).__name__)
            if attempt==attempts: raise
            time.sleep(base_seconds*(2**(attempt-1)))
