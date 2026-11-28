"""Calculate a buffered deadline from a supplied session window. Performs no calendar inference."""
import argparse
from datetime import datetime, timedelta, timezone
import json


def buffered_exit(session_open, session_close, minutes):
    start, close = (datetime.fromisoformat(value.replace('Z','+00:00')) for value in (session_open,session_close))
    if start.utcoffset() is None or close.utcoffset() is None:
        raise ValueError('Supply offset-aware session endpoints')
    if type(minutes) is not int or minutes < 0:
        raise ValueError('Buffer must be a nonnegative integer minute count')
    start_utc, close_utc = (value.astimezone(timezone.utc) for value in (start, close))
    if start_utc >= close_utc or minutes*60 > (close_utc-start_utc).total_seconds():
        raise ValueError('Buffer or endpoints outside the supplied session')
    deadline = close_utc - timedelta(minutes=minutes)
    return {'session_open':session_open,'session_close':session_close,'buffer_minutes':minutes,
            'last_exit_utc':deadline.isoformat(),'execution_observed':False}


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('session_open');arg.add_argument('session_close');arg.add_argument('minutes',type=int)
    values=arg.parse_args()
    print(json.dumps(buffered_exit(values.session_open,values.session_close,values.minutes),indent=2))
