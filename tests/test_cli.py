import argparse

import pytest
import soundfile as sf

from signalgen.cli import main, parse_tone


def test_parse_tone():
    tone = parse_tone("120:0.2:90")
    assert (tone.frequency, tone.amplitude, tone.phase) == (120, 0.2, 90)
    assert parse_tone("50").frequency == 50


@pytest.mark.parametrize("spec", ["abc", "5", "50:2", "1:2:3:4"])
def test_parse_tone_rejects(spec):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_tone(spec)


def test_wav_command(tmp_path):
    out = tmp_path / "mix.wav"
    assert main(["wav", "50:0.04", "120:0.04", "-d", "1", "-o", str(out)]) == 0
    info = sf.info(str(out))
    assert info.samplerate == 48_000
    assert info.frames == 48_000


def test_peak_violation_exits_1(tmp_path, capsys):
    out = tmp_path / "x.wav"
    assert main(["wav", "50:0.6", "50:0.6", "-d", "1", "-o", str(out)]) == 1
    assert "exceeds the limit" in capsys.readouterr().err
    assert not out.exists()


def test_wav_sweep_command(tmp_path):
    out = tmp_path / "sweep.wav"
    assert (
        main(["wav", "--sweep", "20:500:0.08", "--law", "linear", "-d", "1", "-o", str(out)]) == 0
    )
    assert sf.info(str(out)).frames == 48_000


@pytest.mark.parametrize(
    "argv", [["50", "--sweep", "20:500"], [], ["--sweep", "20"], ["--sweep", "20:20"]]
)
def test_sweep_argument_errors(tmp_path, argv):
    with pytest.raises(SystemExit):
        main(["wav", *argv, "-o", str(tmp_path / "x.wav")])


def test_wav_stepped_sweep_command(tmp_path, capsys):
    out = tmp_path / "steps.wav"
    argv = ["wav", "--sweep", "100:400:0.08", "--steps", "4", "--law", "linear", "-d", "4"]
    assert main([*argv, "-o", str(out)]) == 0
    assert sf.info(str(out)).frames == 4 * 48_000
    assert "4 steps of 1 s: 100.0, 200.0, 300.0, 400.0 Hz" in capsys.readouterr().out


def test_steps_without_sweep_errors(tmp_path):
    with pytest.raises(SystemExit):
        main(["wav", "50", "--steps", "4", "-o", str(tmp_path / "x.wav")])


def test_too_many_steps_exits_1(tmp_path, capsys):
    out = tmp_path / "x.wav"
    assert main(["wav", "--sweep", "20:500", "--steps", "50", "-d", "1", "-o", str(out)]) == 1
    assert "per step" in capsys.readouterr().err
