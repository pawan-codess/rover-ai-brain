"""Reproduce model-free core and audio microbenchmarks on a host or Pi."""

import argparse
import platform
import statistics
import struct
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from rover import Brain, Memory
from rover.audio.vad import AdaptiveEnergyVAD, SileroVAD, energy_vad
from tools.benchmark import rss_bytes
from tools.metrics import host, report_json


def _linux_writes() -> int | None:
    try:
        lines = Path('/proc/self/io').read_text().splitlines()
    except OSError:
        return None
    return int(next(line.split()[1] for line in lines if line.startswith('write_bytes:')))


def _turns(brain: Brain) -> float:
    commands = ('time', 'hello', 'thanks', 'what day is it', 'how are you doing')
    timings = []
    for index in range(100):
        start = time.perf_counter_ns()
        brain.respond(commands[index % len(commands)])
        timings.append((time.perf_counter_ns() - start) / 1000)
    return statistics.median(timings)


def _core() -> dict:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'profile.db'
        memory = Memory(path)
        brain = Brain(memory, clock=lambda: 1_700_000_000)
        journal = memory.db.execute('PRAGMA journal_mode').fetchone()[0]
        before = _linux_writes()
        median = _turns(brain)
        memory.close()
        after = _linux_writes()
        memory = Memory(path)
        try:
            rows = len(memory.conversation('default', 100))
            tracemalloc.start()
            _turns(Brain(memory, clock=lambda: 1_700_000_000))
            peak_allocations = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        finally:
            memory.close()
    return {
        'reply_median_us': median,
        'process_peak_rss_bytes': rss_bytes(),
        'peak_tracked_python_bytes': peak_allocations,
        'journal': journal,
        'restart_history_rows': rows,
        'kernel_write_bytes_delta': after - before if after is not None else None,
    }


def _median_us(action, repetitions: int) -> float:
    action()
    batches = []
    for _ in range(7):
        start = time.perf_counter_ns()
        for _ in range(repetitions):
            action()
        batches.append((time.perf_counter_ns() - start) / repetitions / 1000)
    return statistics.median(batches)


def _vad() -> dict:
    frame = struct.pack('<hh', 400, -800) * 640
    adaptive = AdaptiveEnergyVAD()
    return {
        'energy_frame_us': _median_us(lambda: energy_vad(frame), 1000),
        'adaptive_observation_us': _median_us(lambda: adaptive.observe_ambient(frame), 1000),
    }


def _silero() -> dict:
    vad = SileroVAD()
    chunk = struct.pack('<hh', 400, -800) * 256
    return {
        'silero_conversion_us': _median_us(lambda: vad._samples(chunk), 1000),
        'silero_frame_us': _median_us(lambda: vad(chunk + chunk), 200),
    }


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == 'voice':
        from tools.voice_profile import main as voice_main

        return voice_main(argv[1:])
    parser = argparse.ArgumentParser(
        description=__doc__, epilog='Use voice --help for voice profiling.'
    )
    parser.add_argument('section', choices=('core', 'vad', 'silero', 'voice'))
    args = parser.parse_args(argv)
    run = {'core': _core, 'vad': _vad, 'silero': _silero}[args.section]
    report_json({**host(), 'architecture': platform.machine(), **run()})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
