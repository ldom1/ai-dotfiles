#!/usr/bin/env python3
#
# Copyright (c)  2023  Xiaomi Corporation

"""
This file demonstrates how to use sherpa-onnx Python APIs to generate
subtitles.

Supported file formats are those supported by ffmpeg; for instance,
*.mov, *.mp4, *.wav, etc.

Note that you need a non-streaming model for this script.

Please visit
https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx
to download silero_vad.onnx

For instance,

wget https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx

or download ten-vad.onnx, for instance

wget https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/ten-vad.onnx

Please replace --silero-vad-model with --ten-vad-model below to use ten-vad.

(1) For paraformer

    ./python-api-examples/generate-subtitles.py  \
      --silero-vad-model=/path/to/silero_vad.onnx \
      --tokens=/path/to/tokens.txt \
      --paraformer=/path/to/paraformer.onnx \
      --num-threads=2 \
      --decoding-method=greedy_search \
      --debug=false \
      --sample-rate=16000 \
      --feature-dim=80 \
      /path/to/test.mp4

(2) For transducer models from icefall

    ./python-api-examples/generate-subtitles.py  \
      --silero-vad-model=/path/to/silero_vad.onnx \
      --tokens=/path/to/tokens.txt \
      --encoder=/path/to/encoder.onnx \
      --decoder=/path/to/decoder.onnx \
      --joiner=/path/to/joiner.onnx \
      --num-threads=2 \
      --decoding-method=greedy_search \
      --debug=false \
      --sample-rate=16000 \
      --feature-dim=80 \
      /path/to/test.mp4

(3) For Moonshine models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=/path/to/silero_vad.onnx \
  --moonshine-preprocessor=./sherpa-onnx-moonshine-tiny-en-int8/preprocess.onnx \
  --moonshine-encoder=./sherpa-onnx-moonshine-tiny-en-int8/encode.int8.onnx \
  --moonshine-uncached-decoder=./sherpa-onnx-moonshine-tiny-en-int8/uncached_decode.int8.onnx \
  --moonshine-cached-decoder=./sherpa-onnx-moonshine-tiny-en-int8/cached_decode.int8.onnx \
  --tokens=./sherpa-onnx-moonshine-tiny-en-int8/tokens.txt \
  --num-threads=2 \
  /path/to/test.mp4

(4) For Whisper models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=/path/to/silero_vad.onnx \
  --whisper-encoder=./sherpa-onnx-whisper-base.en/base.en-encoder.int8.onnx \
  --whisper-decoder=./sherpa-onnx-whisper-base.en/base.en-decoder.int8.onnx \
  --tokens=./sherpa-onnx-whisper-base.en/base.en-tokens.txt \
  --whisper-task=transcribe \
  --num-threads=2 \
  /path/to/test.mp4

(5) For SenseVoice CTC models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=/path/to/silero_vad.onnx \
  --sense-voice=./sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/model.int8.onnx \
  --tokens=./sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/tokens.txt \
  --num-threads=2 \
  /path/to/test.mp4

(6) For FireRedAsr models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=/path/to/silero_vad.onnx \
  --tokens=./sherpa-onnx-fire-red-asr-large-zh_en-2025-02-16/tokens.txt \
  --fire-red-asr-encoder=./sherpa-onnx-fire-red-asr-large-zh_en-2025-02-16/encoder.int8.onnx \
  --fire-red-asr-decoder=./sherpa-onnx-fire-red-asr-large-zh_en-2025-02-16/decoder.int8.onnx \
  --num-threads=2 \
  /path/to/test.mp4

(7) For WeNet CTC models

M=./sherpa-onnx-wenetspeech-yue-u2pp-conformer-ctc-zh-en-cantonese-int8-2025-09-10
./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=/path/to/silero_vad.onnx \
  --wenet-ctc=$M/model.int8.onnx \
  --tokens=$M/tokens.txt \
  --num-threads=2 \
  /path/to/test.mp4

(8) For NeMo Parakeet TDT models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=./silero_vad.onnx \
  --encoder ./sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/encoder.int8.onnx \
  --decoder ./sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/decoder.int8.onnx \
  --joiner ./sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/joiner.int8.onnx \
  --tokens ./sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/tokens.txt \
  --model-type nemo_transducer \
  /path/to/test.mp4

(9) For FireRedAsr CTC models

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=./silero_vad.onnx \
  --fire-red-asr-ctc=./sherpa-onnx-fire-red-asr2-ctc-zh_en-int8-2026-02-25/model.int8.onnx \
  --tokens=./sherpa-onnx-fire-red-asr2-ctc-zh_en-int8-2026-02-25/tokens.txt \
  --num-threads=2 \
  /path/to/test.mp4

(10) For FunASR Nano models

M=./sherpa-onnx-funasr-nano-int8-2025-12-30
./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=./silero_vad.onnx \
  --funasr-nano-encoder-adaptor=$M/encoder_adaptor.int8.onnx \
  --funasr-nano-llm=$M/llm.int8.onnx \
  --funasr-nano-tokenizer=$M/Qwen3-0.6B \
  --funasr-nano-embedding=$M/embedding.int8.onnx \
  --num-threads=2 \
  /path/to/test.mp4

(11) For Qwen3 ASR models

See
https://k2-fsa.github.io/sherpa/onnx/qwen3-asr/pretrained.html#sherpa-onnx-qwen3-asr-0-6b-int8-2026-03-25

./python-api-examples/generate-subtitles.py  \
  --silero-vad-model=./silero_vad.onnx \
  --qwen3-asr-conv-frontend=./sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25/conv_frontend.onnx \
  --qwen3-asr-encoder=./sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25/encoder.int8.onnx \
  --qwen3-asr-decoder=./sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25/decoder.int8.onnx \
  --qwen3-asr-tokenizer=./sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25/tokenizer \
  --num-threads=2 \
  /path/to/test.mp4

Please refer to
https://k2-fsa.github.io/sherpa/onnx/index.html
to install sherpa-onnx and to download non-streaming pre-trained models
used in this file.
"""

import argparse
import datetime as dt
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import sherpa_onnx


def get_args():
    """Parse the command line: model options, VAD options and the input sound file."""
    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)

    parser.add_argument(
        "--silero-vad-model",
        type=str,
        help="Path to silero_vad.onnx.",
    )

    parser.add_argument(
        "--ten-vad-model",
        type=str,
        help="Path to ten-vad.onnx",
    )

    parser.add_argument(
        "--tokens",
        type=str,
        help="Path to tokens.txt",
    )

    parser.add_argument(
        "--encoder",
        default="",
        type=str,
        help="Path to the transducer encoder model",
    )

    parser.add_argument(
        "--decoder",
        default="",
        type=str,
        help="Path to the transducer decoder model",
    )

    parser.add_argument(
        "--joiner",
        default="",
        type=str,
        help="Path to the transducer joiner model",
    )

    parser.add_argument(
        "--model-type",
        default="",
        type=str,
        help="If using NeMo transducer models, please set it to nemo_transducer",
    )

    parser.add_argument(
        "--paraformer",
        default="",
        type=str,
        help="Path to the model.onnx from Paraformer",
    )

    parser.add_argument(
        "--sense-voice",
        default="",
        type=str,
        help="Path to the model.onnx from SenseVoice",
    )

    parser.add_argument(
        "--wenet-ctc",
        default="",
        type=str,
        help="Path to the CTC model.onnx from WeNet",
    )

    parser.add_argument(
        "--fire-red-asr-ctc",
        default="",
        type=str,
        help="Path to the FireRedAsr CTC model.onnx",
    )

    parser.add_argument(
        "--funasr-nano-encoder-adaptor",
        default="",
        type=str,
        help="Path to FunASR Nano encoder_adaptor.onnx",
    )

    parser.add_argument(
        "--funasr-nano-llm",
        default="",
        type=str,
        help="Path to FunASR Nano llm.onnx",
    )

    parser.add_argument(
        "--funasr-nano-tokenizer",
        default="",
        type=str,
        help="Path to FunASR Nano tokenizer directory (e.g., Qwen3-0.6B)",
    )

    parser.add_argument(
        "--funasr-nano-embedding",
        default="",
        type=str,
        help="Path to FunASR Nano embedding.onnx",
    )

    parser.add_argument(
        "--qwen3-asr-conv-frontend",
        default="",
        type=str,
        help="Path to Qwen3 ASR conv_frontend.onnx",
    )

    parser.add_argument(
        "--qwen3-asr-encoder",
        default="",
        type=str,
        help="Path to Qwen3 ASR encoder.onnx",
    )

    parser.add_argument(
        "--qwen3-asr-decoder",
        default="",
        type=str,
        help="Path to Qwen3 ASR decoder.onnx",
    )

    parser.add_argument(
        "--qwen3-asr-tokenizer",
        default="",
        type=str,
        help="Path to Qwen3 ASR tokenizer directory",
    )

    parser.add_argument(
        "--num-threads",
        type=int,
        default=2,
        help="Number of threads for neural network computation",
    )

    parser.add_argument(
        "--fire-red-asr-encoder",
        default="",
        type=str,
        help="Path to FireRedAsr encoder model",
    )

    parser.add_argument(
        "--fire-red-asr-decoder",
        default="",
        type=str,
        help="Path to FireRedAsr decoder model",
    )

    parser.add_argument(
        "--whisper-encoder",
        default="",
        type=str,
        help="Path to whisper encoder model",
    )

    parser.add_argument(
        "--whisper-decoder",
        default="",
        type=str,
        help="Path to whisper decoder model",
    )

    parser.add_argument(
        "--whisper-language",
        default="",
        type=str,
        help="""It specifies the spoken language in the input file.
        Example values: en, fr, de, zh, jp.
        Available languages for multilingual models can be found at
        https://github.com/openai/whisper/blob/main/whisper/tokenizer.py#L10
        If not specified, we infer the language from the input audio file.
        """,
    )

    parser.add_argument(
        "--whisper-task",
        default="transcribe",
        choices=["transcribe", "translate"],
        type=str,
        help="""For multilingual models, if you specify translate, the output
        will be in English.
        """,
    )

    parser.add_argument(
        "--whisper-tail-paddings",
        default=-1,
        type=int,
        help="""Number of tail padding frames.
        We have removed the 30-second constraint from whisper, so you need to
        choose the amount of tail padding frames by yourself.
        Use -1 to use a default value for tail padding.
        """,
    )

    parser.add_argument(
        "--moonshine-preprocessor",
        default="",
        type=str,
        help="Path to moonshine preprocessor model",
    )

    parser.add_argument(
        "--moonshine-encoder",
        default="",
        type=str,
        help="Path to moonshine encoder model",
    )

    parser.add_argument(
        "--moonshine-uncached-decoder",
        default="",
        type=str,
        help="Path to moonshine uncached decoder model",
    )

    parser.add_argument(
        "--moonshine-cached-decoder",
        default="",
        type=str,
        help="Path to moonshine cached decoder model",
    )

    parser.add_argument(
        "--decoding-method",
        type=str,
        default="greedy_search",
        help="""Valid values are greedy_search and modified_beam_search.
        modified_beam_search is valid only for transducer models.
        """,
    )
    parser.add_argument(
        "--debug",
        type=bool,
        default=False,
        help="True to show debug messages when loading modes.",
    )

    parser.add_argument(
        "--sample-rate",
        type=int,
        default=16000,
        help="""Sample rate of the feature extractor. Must match the one
        expected by the model. Note: The input sound files can have a
        different sample rate from this argument.""",
    )

    parser.add_argument(
        "--feature-dim",
        type=int,
        default=80,
        help="Feature dimension. Must match the one expected by the model",
    )

    parser.add_argument(
        "--max-duration-seconds",
        type=float,
        default=0,
        help="""Only process the first N seconds of the input file. Use 0 to
        process the whole file.""",
    )

    parser.add_argument(
        "sound_file",
        type=str,
        help="The input sound file to generate subtitles ",
    )

    return parser.parse_args()


def assert_file_exists(filename: str):
    """Fail with a download hint when the model file is missing."""
    assert Path(filename).exists(), (
        f"{filename} does not exist!\n"
        "Please refer to "
        "https://k2-fsa.github.io/sherpa/onnx/pretrained_models/index.html to download it"
    )


# Options that select a model family, in the order the checks below consume them.
_ALL_MODEL_OPTIONS = (
    "paraformer",
    "sense_voice",
    "wenet_ctc",
    "whisper_encoder",
    "whisper_decoder",
    "fire_red_asr_encoder",
    "fire_red_asr_decoder",
    "fire_red_asr_ctc",
    "funasr_nano_encoder_adaptor",
    "moonshine_preprocessor",
    "moonshine_encoder",
    "moonshine_uncached_decoder",
    "moonshine_cached_decoder",
    "qwen3_asr_conv_frontend",
)


def _from_transducer(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a transducer recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=args.encoder,
        decoder=args.decoder,
        joiner=args.joiner,
        tokens=args.tokens,
        model_type=args.model_type,
        num_threads=args.num_threads,
        sample_rate=args.sample_rate,
        feature_dim=args.feature_dim,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_paraformer(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a Paraformer recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_paraformer(
        paraformer=args.paraformer,
        tokens=args.tokens,
        num_threads=args.num_threads,
        sample_rate=args.sample_rate,
        feature_dim=args.feature_dim,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_sense_voice(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a SenseVoice recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=args.sense_voice,
        tokens=args.tokens,
        num_threads=args.num_threads,
        use_itn=True,
        debug=args.debug,
    )


def _from_wenet_ctc(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a WeNet CTC recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_wenet_ctc(
        model=args.wenet_ctc,
        tokens=args.tokens,
        num_threads=args.num_threads,
        sample_rate=args.sample_rate,
        feature_dim=args.feature_dim,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_whisper(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a Whisper recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=args.whisper_encoder,
        decoder=args.whisper_decoder,
        tokens=args.tokens,
        num_threads=args.num_threads,
        decoding_method=args.decoding_method,
        debug=args.debug,
        language=args.whisper_language,
        task=args.whisper_task,
        tail_paddings=args.whisper_tail_paddings,
    )


def _from_moonshine(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a Moonshine recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_moonshine(
        preprocessor=args.moonshine_preprocessor,
        encoder=args.moonshine_encoder,
        uncached_decoder=args.moonshine_uncached_decoder,
        cached_decoder=args.moonshine_cached_decoder,
        tokens=args.tokens,
        num_threads=args.num_threads,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_fire_red_asr(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a FireRedAsr recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_fire_red_asr(
        encoder=args.fire_red_asr_encoder,
        decoder=args.fire_red_asr_decoder,
        tokens=args.tokens,
        num_threads=args.num_threads,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_fire_red_asr_ctc(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a FireRedAsr CTC recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_fire_red_asr_ctc(
        model=args.fire_red_asr_ctc,
        tokens=args.tokens,
        num_threads=args.num_threads,
        decoding_method=args.decoding_method,
        debug=args.debug,
    )


def _from_funasr_nano(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a FunASR Nano recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_funasr_nano(
        encoder_adaptor=args.funasr_nano_encoder_adaptor,
        llm=args.funasr_nano_llm,
        embedding=args.funasr_nano_embedding,
        tokenizer=args.funasr_nano_tokenizer,
        num_threads=args.num_threads,
        debug=args.debug,
    )


def _from_qwen3_asr(args) -> sherpa_onnx.OfflineRecognizer:
    """Build a Qwen3 ASR recognizer."""
    return sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
        conv_frontend=args.qwen3_asr_conv_frontend,
        encoder=args.qwen3_asr_encoder,
        decoder=args.qwen3_asr_decoder,
        tokenizer=args.qwen3_asr_tokenizer,
        num_threads=args.num_threads,
        debug=args.debug,
    )


class _ModelKind(NamedTuple):
    """One model family: its selecting option, the options that must stay empty, the files."""

    option: str
    conflicts: tuple[str, ...]
    files: tuple[str, ...]
    build: Callable[[Any], Any]


# Checked in this order: the first family whose option is set wins.
_MODEL_KINDS = (
    _ModelKind("encoder", _ALL_MODEL_OPTIONS, ("encoder", "decoder", "joiner"), _from_transducer),
    _ModelKind("paraformer", _ALL_MODEL_OPTIONS[1:], ("paraformer",), _from_paraformer),
    _ModelKind("sense_voice", _ALL_MODEL_OPTIONS[2:], ("sense_voice",), _from_sense_voice),
    _ModelKind("wenet_ctc", _ALL_MODEL_OPTIONS[3:], ("wenet_ctc",), _from_wenet_ctc),
    _ModelKind(
        "whisper_encoder",
        _ALL_MODEL_OPTIONS[5:],
        ("whisper_encoder", "whisper_decoder"),
        _from_whisper,
    ),
    _ModelKind(
        "moonshine_preprocessor",
        (
            "fire_red_asr_encoder",
            "fire_red_asr_decoder",
            "fire_red_asr_ctc",
            "funasr_nano_encoder_adaptor",
            "qwen3_asr_conv_frontend",
        ),
        (
            "moonshine_preprocessor",
            "moonshine_encoder",
            "moonshine_uncached_decoder",
            "moonshine_cached_decoder",
        ),
        _from_moonshine,
    ),
    _ModelKind("fire_red_asr_encoder", ("qwen3_asr_conv_frontend",), (), _from_fire_red_asr),
    _ModelKind(
        "fire_red_asr_ctc",
        ("funasr_nano_encoder_adaptor", "qwen3_asr_conv_frontend"),
        ("fire_red_asr_ctc",),
        _from_fire_red_asr_ctc,
    ),
    _ModelKind(
        "funasr_nano_encoder_adaptor",
        ("qwen3_asr_conv_frontend",),
        (
            "funasr_nano_encoder_adaptor",
            "funasr_nano_llm",
            "funasr_nano_tokenizer",
            "funasr_nano_embedding",
        ),
        _from_funasr_nano,
    ),
    _ModelKind(
        "qwen3_asr_conv_frontend",
        (),
        (
            "qwen3_asr_conv_frontend",
            "qwen3_asr_encoder",
            "qwen3_asr_decoder",
            "qwen3_asr_tokenizer",
        ),
        _from_qwen3_asr,
    ),
)


def create_recognizer(args) -> sherpa_onnx.OfflineRecognizer:
    """Build the recognizer of the one model family selected on the command line."""
    for kind in _MODEL_KINDS:
        if not getattr(args, kind.option):
            continue
        for name in kind.conflicts:
            assert len(getattr(args, name)) == 0, getattr(args, name)
        for name in kind.files:
            assert_file_exists(getattr(args, name))
        return kind.build(args)
    raise ValueError("Please specify at least one model")


def format_timestamp(seconds: float) -> str:
    """Format seconds as an SRT timestamp, i.e., HH:MM:SS,mmm"""
    ms = round(seconds * 1000)
    hours, ms = divmod(ms, 3600 * 1000)
    minutes, ms = divmod(ms, 60 * 1000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


@dataclass
class Segment:
    """A transcribed speech segment: start time, duration and text."""

    start: float
    duration: float
    text: str = ""

    @property
    def end(self):
        """End time of the segment in seconds."""
        return self.start + self.duration

    def __str__(self):
        s = format_timestamp(self.start)
        s += " --> "
        s += format_timestamp(self.end)
        s += "\n"
        s += self.text
        return s


def _validate_args(args) -> tuple[Path, Path]:
    """Check the inputs; return the .srt and .txt output paths, which must not exist yet."""
    if not args.funasr_nano_encoder_adaptor and not args.qwen3_asr_conv_frontend:
        assert_file_exists(args.tokens)
    if args.silero_vad_model:
        assert_file_exists(args.silero_vad_model)
    elif args.ten_vad_model:
        assert_file_exists(args.ten_vad_model)
    else:
        raise ValueError("You need to supply one vad model")

    assert args.num_threads > 0, args.num_threads

    if not Path(args.sound_file).is_file():
        raise ValueError(f"{args.sound_file} does not exist")

    srt_filename = Path(args.sound_file).with_suffix(".srt")
    txt_filename = Path(args.sound_file).with_suffix(".txt")

    existing = [p for p in (srt_filename, txt_filename) if p.exists()]
    if existing:
        for p in existing:
            print(f"warning: {p} exists!", file=sys.stderr)
        sys.exit("Please delete or rename the file(s) above first!")

    assert args.sample_rate == 16000, (
        f"Only sample rate 16000 is supported.Given: {args.sample_rate}"
    )
    return srt_filename, txt_filename


def _ffmpeg_command(args, max_duration: float) -> list[str]:
    """Return the ffmpeg command that writes mono 16-bit PCM of the input to stdout."""
    ffmpeg_cmd = [
        "ffmpeg",
        "-i",
        args.sound_file,
    ]
    if max_duration > 0:
        ffmpeg_cmd += ["-t", f"{max_duration}"]
    ffmpeg_cmd += [
        "-f",
        "s16le",
        "-acodec",
        "pcm_s16le",
        "-ac",
        "1",
        "-ar",
        str(args.sample_rate),
        "-",
    ]
    return ffmpeg_cmd


def _make_vad(args) -> tuple[Any, int]:
    """Build the voice activity detector for the chosen VAD model; return it and its window size."""
    config = sherpa_onnx.VadModelConfig()
    if args.silero_vad_model:
        config.silero_vad.model = args.silero_vad_model
        config.silero_vad.threshold = 0.2
        # ai-dotfiles patch: upstream 0.25. Short pauses no longer split a sentence.
        config.silero_vad.min_silence_duration = 2.0  # seconds
        config.silero_vad.min_speech_duration = 0.25  # seconds

        # If the current segment is larger than this value, then it increases
        # the threshold to 0.9 internally. After detecting this segment,
        # it resets the threshold to its original value.
        # ai-dotfiles patch: upstream 5. Long segments keep the context of the sentence.
        config.silero_vad.max_speech_duration = 28  # seconds
        config.sample_rate = args.sample_rate

        window_size = config.silero_vad.window_size
        print("use silero-vad")
    else:
        config.ten_vad.model = args.ten_vad_model
        config.ten_vad.threshold = 0.2
        config.ten_vad.min_silence_duration = 0.25  # seconds
        config.ten_vad.min_speech_duration = 0.25  # seconds

        # If the current segment is larger than this value, then it increases
        # the threshold to 0.9 internally. After detecting this segment,
        # it resets the threshold to its original value.
        config.ten_vad.max_speech_duration = 5  # seconds
        config.sample_rate = args.sample_rate

        window_size = config.ten_vad.window_size
        print("use ten-vad")
    return sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=100), window_size


def _decode_queued_segments(vad, recognizer, sample_rate: int) -> list[Segment]:
    """Decode every speech segment the VAD has queued; drop the ones that are only noise."""
    streams = []
    segments = []
    while not vad.empty():
        segment = Segment(
            start=vad.front.start / sample_rate,
            duration=len(vad.front.samples) / sample_rate,
        )
        segments.append(segment)

        stream = recognizer.create_stream()
        stream.accept_waveform(sample_rate, vad.front.samples)

        streams.append(stream)

        vad.pop()

    for s in streams:
        recognizer.decode_stream(s)

    kept = []
    for seg, stream in zip(segments, streams):
        seg.text = stream.result.text
        if seg.text in (".", "The."):
            continue
        kept.append(seg)
    return kept


def _transcribe(process, recognizer, vad, args, window_size: int) -> tuple[list[Segment], int]:
    """Feed the ffmpeg audio through the VAD; return the segments and the sample count."""
    frames_per_read = int(args.sample_rate * 100)  # 100 second
    segment_list: list[Segment] = []
    num_processed_samples = 0
    buffer: Any = []

    is_eof = False
    # TODO(fangjun): Support multithreads
    while not is_eof:
        # *2 because int16_t has two bytes
        data = process.stdout.read(frames_per_read * 2)
        if not data:
            vad.flush()
            is_eof = True
        else:
            samples = np.frombuffer(data, dtype=np.int16)
            samples = samples.astype(np.float32) / 32768

            num_processed_samples += samples.shape[0]

            buffer = np.concatenate([buffer, samples])
            while len(buffer) > window_size:
                vad.accept_waveform(buffer[:window_size])
                buffer = buffer[window_size:]

                # To process a speech segment as soon as speech is detected,
                # read vad.current_segment (its .start and .samples) here.

        segment_list += _decode_queued_segments(vad, recognizer, args.sample_rate)
    return segment_list, num_processed_samples


def _write_outputs(srt_filename: Path, txt_filename: Path, segment_list: list[Segment]) -> None:
    """Write the segments as an .srt file and as a one-line-per-segment .txt file."""
    with open(srt_filename, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segment_list):
            print(i + 1, file=f)
            print(seg, file=f)
            print(file=f)

    with open(txt_filename, "w", encoding="utf-8") as f:
        for seg in segment_list:
            s = format_timestamp(seg.start)
            s += " --> "
            s += format_timestamp(seg.end)
            s += "  "
            s += seg.text
            print(s, file=f)


def main():
    """Transcribe the input sound file and write its .srt and .txt subtitles next to it."""
    args = get_args()
    srt_filename, txt_filename = _validate_args(args)

    recognizer = create_recognizer(args)

    max_duration = args.max_duration_seconds
    if max_duration and max_duration > 0:
        print(
            f"Only the first {max_duration} seconds are processed! "
            "Use --max-duration-seconds=0 for the whole file."
        )
    else:
        max_duration = 0

    ffmpeg_cmd = _ffmpeg_command(args, max_duration)
    vad, window_size = _make_vad(args)

    print("Started!")
    start_t = dt.datetime.now()
    with subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        segment_list, num_processed_samples = _transcribe(
            process, recognizer, vad, args, window_size
        )

    elapsed_seconds = (dt.datetime.now() - start_t).total_seconds()
    duration = num_processed_samples / 16000
    rtf = elapsed_seconds / duration

    _write_outputs(srt_filename, txt_filename, segment_list)

    print(f"Saved to {srt_filename}")
    print(f"Saved to {txt_filename}")
    print(f"Audio duration:\t{duration:.3f} s")
    print(f"Elapsed:\t{elapsed_seconds:.3f} s")
    print(f"RTF = {elapsed_seconds:.3f}/{duration:.3f} = {rtf:.3f}")
    print("Done!")


if __name__ == "__main__":
    if shutil.which("ffmpeg") is None:
        sys.exit("Please install ffmpeg first!")
    main()
