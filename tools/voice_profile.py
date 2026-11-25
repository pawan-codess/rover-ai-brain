"""Run the normal voice pipeline under a shared Linux CPU and memory budget."""

import hashlib
import math
import os
import re
import statistics
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from rover import Memory, configured_provider
from rover.config import Config
from rover.voice_cli import _parser, _pipeline, _select_devices
from tools.metrics import host, read_pcm, report_json

MIB = 1024 * 1024
LIMIT = 1536 * MIB
END_TO_END = 'Last voiced frame to first device write'
STAGES = (
    'Endpoint after last voiced frame',
    'Transcription',
    'Cloud first text',
    'Reply ready to speak',
    'Cloud reply assembly and routing',
    'Speech synthesis',
    'Playback startup (before first device write)',
    END_TO_END,
)
SUGGESTIONS = {
    'Wake detection frame': 40,
    'VAD frame': 10,
    'Endpoint after last voiced frame': 850,
    'Transcription': 500,
    'Cloud first text': 900,
    'Speech synthesis': 350,
    'Playback startup (before first device write)': 100,
    END_TO_END: 3000,
}


def _rss_mib():
    return round(
        int(Path('/proc/self/statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE') / MIB, 2
    )


def _limit(laptop):
    import resource

    cpus = sorted(os.sched_getaffinity(0))
    if laptop:
        if len(cpus) < 2:
            raise ValueError('Budget mode requires two available Linux logical CPUs.')
        cpus = cpus[:2]
        os.sched_setaffinity(0, cpus)
    relative = Path('/proc/self/cgroup').read_text().split('0::', 1)[-1].strip()
    cgroup = Path('/sys/fs/cgroup') / relative.lstrip('/')
    max_file = cgroup / 'memory.max'
    maximum = max_file.read_text().strip() if max_file.exists() else 'max'
    ram_limit = int(maximum) if maximum != 'max' else None
    if laptop and (ram_limit is None or ram_limit > LIMIT):
        raise ValueError(
            'Run inside a Linux cgroup v2 with MemoryMax=1536M, as shown in docs/TESTING.md.'
        )
    soft, _ = resource.getrlimit(resource.RLIMIT_AS)
    return cgroup, {
        'logical_cpus': cpus,
        'cgroup_memory_limit_mib': ram_limit / MIB if ram_limit is not None else None,
        'virtual_address_space_limit_mib': soft / MIB if soft != resource.RLIM_INFINITY else None,
        'cgroup_cpu_quota': (cgroup / 'cpu.max').read_text().strip()
        if (cgroup / 'cpu.max').exists()
        else None,
    }


class VoiceReport:
    def __init__(self):
        self.turns = []
        self.current = {}
        self.vad = []
        self.idle_rss = None

    def __call__(self, event, message, **details):
        if event == 'wake':
            self.current = {'Wake detection frame': details['frame_ms']}
            self.vad = []
            self.idle_rss = None
            print(message, file=sys.stderr)
        elif event == 'frame timing':
            self.vad.append(details['elapsed_ms'])
        elif event == 'timing':
            stage = details.get('stage')
            if stage in STAGES:
                self.current.setdefault(stage, details['elapsed_ms'])
            match = re.fullmatch(r'(.+) first text delta: ([\d.]+) ms', message)
            if match:
                self.current.setdefault('Cloud first text by provider', {})[match[1]] = float(
                    match[2]
                )
        elif event == 'provider' and END_TO_END in self.current:
            self.current['reply backend'] = message
        elif event == 'models idle':
            self.idle_rss = _rss_mib()
        elif event in ('error', 'no speech', 'no transcript', 'fallback'):
            print(f'[{event}] {message}', file=sys.stderr)
        elif event in ('idle', 'listening'):
            print(message, file=sys.stderr)
        if event == 'timing' and details.get('stage') == 'Last voiced frame to playback complete':
            if END_TO_END in self.current:
                self._record_turn()

    def _record_turn(self):
        turn = self.current
        turn['VAD frame'] = statistics.median(self.vad)
        cloud = turn.get('Cloud first text by provider', {})
        backend = turn.get('reply backend')
        first_text = next(
            (ms for name, ms in cloud.items() if name.split()[0].lower() == backend), None
        )
        if first_text is not None:
            turn['Cloud first text'] = first_text
            turn['Cloud reply assembly and routing'] = max(
                0, turn['Reply ready to speak'] - turn['Cloud first text']
            )
        self.turns.append(turn)
        self.current = {}

    def results(self):
        medians = {}
        for stage in ('Wake detection frame', 'VAD frame', *STAGES):
            values = [turn[stage] for turn in self.turns if stage in turn]
            medians[stage] = round(statistics.median(values), 2) if values else None
        contributors = (
            STAGES[0],
            STAGES[1],
            STAGES[2],
            STAGES[4] if medians[STAGES[2]] is not None else STAGES[3],
            STAGES[5],
            STAGES[6],
        )
        measured = {stage: medians[stage] for stage in contributors if medians[stage] is not None}
        return {
            'per_turn': self.turns,
            'stage_medians_ms': medians,
            'largest_median_post_speech_stage': max(measured, key=measured.get, default=None),
        }


def _replay(pipeline, wake, speech, stop, turns_complete):
    frame_bytes = 2560
    quiet = bytes(frame_bytes)

    def feed(pcm, *, stop_on_wake=False):
        for offset in range(0, len(pcm), frame_bytes):
            if stop():
                return
            time.sleep(0.08)
            fixture_frame = pcm[offset : offset + frame_bytes].ljust(frame_bytes, b'\0')
            if pipeline.feed(fixture_frame) is not None:
                return
            if stop_on_wake and pipeline.state.value == 'listening':
                return

    while not stop():
        if not turns_complete():
            feed(wake + quiet * 5, stop_on_wake=True)
            if pipeline.state.value != 'listening':
                raise ValueError('The replay WAV did not trigger the selected wake model.')
            feed(speech + quiet * pipeline.silence_frames)
        else:
            feed(quiet)


def _discard_playback(wav, *, on_start):
    if not wav:
        raise ValueError('Synthesis returned empty audio.')
    on_start()


def main(argv=None):
    from rover.audio.capture import run_microphone

    config = Config.from_env()
    parser = _parser(config)
    parser.description = __doc__
    parser.add_argument('--host-mode', choices=('laptop-budget', 'native'), default='laptop-budget')
    parser.add_argument('--turns', type=int, default=3)
    parser.add_argument('--timeout-seconds', type=float, default=180)
    parser.add_argument('--wake-wav', type=Path)
    parser.add_argument('--speech-wav', type=Path)
    parser.add_argument('--no-speaker', action='store_true')
    parser.add_argument('--target-ms', action='append', default=[], metavar='STAGE=MS')
    parser.set_defaults(model_idle_seconds=15, followup_seconds=0)
    args = parser.parse_args(argv)
    if not sys.platform.startswith('linux'):
        parser.error('Voice profiling currently requires Linux.')
    import resource

    if args.local or args.list_devices or args.followup_seconds:
        parser.error('Voice profiling uses wake on every turn and the cloud/offline reply chain.')
    if bool(args.wake_wav) != bool(args.speech_wav) or args.no_speaker and not args.wake_wav:
        parser.error('Replay requires both WAV files. --no-speaker is only supported with replay.')
    if args.turns < 1 or not 0 < args.timeout_seconds < float('inf'):
        parser.error('Choose positive turn and timeout values.')
    suggested = SUGGESTIONS.copy()
    for item in args.target_ms:
        name, _, value = item.rpartition('=')
        try:
            target = float(value)
        except ValueError:
            target = 0
        if name not in suggested or not math.isfinite(target) or target <= 0:
            parser.error(f'Invalid target {item!r}. Choose one of: {", ".join(suggested)}')
        suggested[name] = target

    report = VoiceReport()
    board_file = Path('/proc/device-tree/model')
    board = board_file.read_text().strip('\0\n') if board_file.is_file() else None
    if board and board.startswith('Raspberry Pi'):
        environment = 'Raspberry Pi instrument run'
    elif args.host_mode == 'laptop-budget':
        environment = 'emulated laptop budget (Linux host)'
    else:
        environment = 'native Linux host (see platform)'
    result = {
        **host(),
        'measurement_environment': environment,
        'hardware_model': board,
        'host_mode': args.host_mode,
        'configuration': {
            'architecture': os.uname().machine,
            'wake_model': Path(args.wake_model).name,
            'wake_threshold': args.wake_threshold,
            'wake_consecutive': args.wake_consecutive,
            'stt_model': Path(args.whisper_model or args.vosk_model).name,
            'whisper_threads': args.whisper_threads if args.whisper_model else None,
            'tts_model': Path(args.piper_model).name if args.piper_model else 'eSpeak',
            'vad': 'Silero' if args.silero else 'adaptive energy',
            'endpoint_ms': args.endpoint_ms,
            'model_idle_seconds': args.model_idle_seconds,
            'requested_turns': args.turns,
            'cloud_enabled': args.online,
            'dummy_vision_workers': 1,
        },
        'audio': 'WAV replay' if args.wake_wav else 'live microphone',
        'playback': 'discarded WAV, software handoff only' if args.no_speaker else 'audio device',
        'latency_endpoint': (
            'Last frame marked voiced by VAD to first device write call or WAV handoff. '
            'Audible onset was not measured.'
        ),
        'suggested_targets_ms': suggested,
    }
    load = None
    cgroup = None
    error = None
    try:
        cgroup, limits = _limit(args.host_mode == 'laptop-budget')
        result.update(limits)
        # One busy process contends on the same CPU set and within the same memory cgroup.
        load = subprocess.Popen(
            [
                sys.executable,
                '-c',
                'import hashlib; b = bytes(1048576)\nwhile True: hashlib.sha256(b).digest()',
            ]
        )
        if args.input_device is not None or args.output_device is not None:
            _select_devices(args)
        provider = configured_provider(parser, args, config)
        with closing(Memory(':memory:')) as memory:
            pipeline = _pipeline(
                args,
                memory,
                provider,
                config,
                diagnostics=report,
                playback=_discard_playback if args.no_speaker else None,
            )
            result['before_first_use_rss_mib'] = _rss_mib()
            deadline = time.monotonic() + args.timeout_seconds
            warm_rss = None

            def turns_complete():
                return len(report.turns) >= args.turns

            def stop():
                nonlocal warm_rss
                if turns_complete() and warm_rss is None:
                    warm_rss = _rss_mib()
                return time.monotonic() >= deadline or (
                    turns_complete() and report.idle_rss is not None
                )

            if args.wake_wav:
                clips = [read_pcm(path, bounded=True) for path in (args.wake_wav, args.speech_wav)]
                result['replay_pcm_sha256'] = [hashlib.sha256(clip).hexdigest() for clip in clips]
                _replay(pipeline, *clips, stop, turns_complete)
            else:
                run_microphone(pipeline, wake_beep=args.wake_beep, stop=stop)
            result['warm_rss_mib'] = warm_rss
            result['released_models_rss_mib'] = report.idle_rss
            if warm_rss is not None and report.idle_rss is not None:
                result['rss_reduction_after_release_mib'] = round(warm_rss - report.idle_rss, 2)
                result['startup_to_warm_rss_increase_mib'] = round(
                    warm_rss - result['before_first_use_rss_mib'], 2
                )
            else:
                error = 'Profile timed out before the requested turns and idle sample completed.'
    except (OSError, ValueError, RuntimeError, ImportError, MemoryError) as exc:
        error = str(exc) or type(exc).__name__
    except KeyboardInterrupt:
        error = 'Profile interrupted.'
    finally:
        if load is not None:
            load.terminate()
            load.wait()
    result.update(report.results())
    result['cloud_timed_turns'] = sum('Cloud first text' in turn for turn in report.turns)
    if cgroup is not None and args.host_mode == 'laptop-budget':
        peak_file = cgroup / 'memory.peak'
        if peak_file.is_file():
            result['whole_cgroup_peak_memory_mib'] = round(int(peak_file.read_text()) / MIB, 2)
    result['process_peak_rss_mib'] = round(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2
    )
    result['status'] = 'incomplete' if error else 'completed'
    if error:
        result['error'] = error
    report_json(result)
    return int(error is not None)
