#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standalone llama.cpp scoring process. Only the low-level C binding is used.

JSON lines are OUR process protocol, never generated/model JSON. stdin:
{op:load,config}, {op:target,request}, {op:unload}. No network or chat APIs.
"""
import ctypes
import json
import os
from pathlib import Path
import sys
import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llamabackend import Backend
from lmgguf import ScoringError
from lmlikelihoodcore import target


def main():
    if sys.platform.startswith('linux'):
        parent = os.getppid()
        ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0)
        if os.getppid() != parent or parent == 1:
            return
    # Separate protocol fd from all native/Python library output.
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), 'w', encoding='utf-8', buffering=1)
    sink = os.open(os.devnull, os.O_WRONLY)
    os.dup2(sink, 1); os.dup2(sink, 2); os.close(sink)
    def send(data):
        protocol.write(json.dumps(data, ensure_ascii=True, allow_nan=False) + '\n')
    backend = None
    try:
        for line in sys.stdin:
            if len(line.encode()) > 4 << 20:
                raise ScoringError('request-size', 'The scoring request exceeds the worker’s bounded input size.')
            try:
                body = json.loads(line)
                if body['op'] == 'load' and backend is None:
                    config = body['config']
                    backend = Backend(config)
                    send({'op': 'loaded', 'context_tokens': backend.context_tokens, 'hardware': backend.hardware})
                elif body['op'] == 'target' and backend:
                    result = target(backend, body['request'], config)
                    result['hardware'] = backend.hardware
                    send({'op': 'target', 'result': result})
                elif body['op'] == 'unload':
                    break
                else:
                    raise ScoringError('bad-protocol', 'The scoring worker received an invalid lifecycle request.')
            except ScoringError as e:
                send({'op': 'error', 'code': e.code, 'error': e.say})
            except (ImportError, ModuleNotFoundError):
                send({'op': 'error', 'code': 'runtime-missing', 'error': 'The isolated scoring runtime is unavailable. Install it on the host.'})
            except Exception:
                send({'op': 'error', 'code': 'worker-failed', 'error': 'The scoring worker failed. The Whisper result is intact.'})
    finally:
        if backend:
            backend.close()
        send({'op': 'unloaded'})


if __name__ == '__main__':
    main()
