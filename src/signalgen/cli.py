"""Command line: play or export a mixture or a sweep, or run the web server.

Tones are given as FREQ[:AMPLITUDE[:PHASE_DEG]], e.g. ``signalgen play 50:0.05 120:0.03``.
A sweep replaces the tones: ``signalgen wav --sweep 20:500:0.08 --law log -d 10 -o s.wav``.
Add ``--steps N`` for a stepped sine: N frequencies, each held for duration / N.
"""

import argparse
import sys

from . import playback
from .export import write_wav
from .generate import render_mix, render_sweep, step_frequencies
from .limits import SAMPLE_RATE, SignalError
from .tone import SWEEP_LAWS, Sweep, Tone


def parse_tone(spec: str) -> Tone:
    parts = spec.split(":")
    if not 1 <= len(parts) <= 3:
        raise argparse.ArgumentTypeError(f"expected FREQ[:AMP[:PHASE]], got {spec!r}")
    try:
        values = [float(p) for p in parts]
        return Tone(*values)
    except (ValueError, SignalError) as exc:
        raise argparse.ArgumentTypeError(f"{spec!r}: {exc}") from exc


def parse_sweep(spec: str) -> tuple[float, ...]:
    """START:END[:AMP] as numbers; the law comes from --law, so Sweep is built later."""
    parts = spec.split(":")
    if not 2 <= len(parts) <= 3:
        raise argparse.ArgumentTypeError(f"expected START:END[:AMP], got {spec!r}")
    try:
        values = tuple(float(p) for p in parts)
        Sweep(*values)
    except (ValueError, SignalError) as exc:
        raise argparse.ArgumentTypeError(f"{spec!r}: {exc}") from exc
    return values


def _add_signal_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("tones", nargs="*", type=parse_tone, help="FREQ[:AMP[:PHASE_DEG]]")
    p.add_argument(
        "--sweep", type=parse_sweep, metavar="START:END[:AMP]", help="a sine sweep instead of tones"
    )
    p.add_argument(
        "--law",
        choices=SWEEP_LAWS,
        default="log",
        help="sweep law, or step spacing with --steps (default log)",
    )
    p.add_argument(
        "--steps",
        type=int,
        metavar="N",
        help="stepped sine: N frequencies, each held for duration / N (needs --sweep)",
    )
    p.add_argument("-d", "--duration", type=float, default=5.0, help="seconds (default 5)")
    p.add_argument(
        "-n", "--normalize", action="store_true", help="scale the peak to the peak limit"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="signalgen", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_play = sub.add_parser("play", help="play on this machine's audio output")
    _add_signal_args(p_play)
    p_play.add_argument("--device", help="output device index or name (see 'devices')")

    p_wav = sub.add_parser("wav", help="write a WAV file")
    _add_signal_args(p_wav)
    p_wav.add_argument("-o", "--output", required=True, help="output .wav path")

    sub.add_parser("devices", help="list audio devices")

    p_serve = sub.add_parser("serve", help="run the web API and page")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in ("play", "wav") and bool(args.tones) == bool(args.sweep):
        parser.error("give either tones or --sweep")
    if args.command in ("play", "wav") and args.steps is not None and not args.sweep:
        parser.error("--steps needs --sweep")
    try:
        if args.command == "devices":
            print(playback.list_devices())
        elif args.command == "serve":
            import uvicorn

            uvicorn.run("signalgen.api.app:app", host=args.host, port=args.port)
        else:
            if args.sweep:
                sweep = Sweep(*args.sweep, law=args.law, steps=args.steps)
                samples = render_sweep(sweep, args.duration, SAMPLE_RATE, normalize=args.normalize)
                if sweep.steps:
                    freqs = ", ".join(f"{f:.1f}" for f in step_frequencies(sweep))
                    hold = args.duration / sweep.steps
                    print(f"{sweep.steps} steps of {hold:g} s: {freqs} Hz")
            else:
                samples = render_mix(
                    args.tones, args.duration, SAMPLE_RATE, normalize=args.normalize
                )
            if args.command == "wav":
                write_wav(args.output, samples, SAMPLE_RATE)
                print(f"wrote {args.output}")
            else:
                device = int(args.device) if args.device and args.device.isdigit() else args.device
                playback.play(samples, SAMPLE_RATE, device=device, blocking=True)
    except (SignalError, playback.PlaybackError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
