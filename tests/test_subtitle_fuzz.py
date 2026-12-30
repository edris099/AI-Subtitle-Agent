import random
import string

from scripts import subtitle_localize
from scripts import subtitle_qc


FRAGMENTS = [
    "Hello world",
    "سلام دنیا",
    "こんにちは",
    "مرحبا",
    "你好",
    "🙂🚀",
    "<i>italic</i>",
    "{name}",
    "♪ music ♪",
    "café déjà vu",
    "line one\nline two",
    "A—B…C",
]


def _same_cues(left, right):
    assert len(left.cues) == len(right.cues)
    for a, b in zip(left.cues, right.cues):
        assert abs(a.start - b.start) < 1e-6
        assert abs(a.end - b.end) < 1e-6
        assert a.text == b.text


def test_seeded_multilingual_srt_vtt_roundtrips_match_both_parsers(tmp_path):
    rng = random.Random(20261230)
    for case in range(150):
        cues = []
        cursor = rng.randint(0, 1000)
        for index in range(rng.randint(1, 25)):
            cursor += rng.randint(0, 5000)
            end = cursor + rng.randint(100, 9000)
            text = "\n".join(rng.choice(FRAGMENTS) for _ in range(rng.randint(1, 4)))
            cues.append(
                subtitle_qc.Cue(
                    cursor / 1000,
                    end / 1000,
                    text,
                    f"cue-{case}-{index}",
                    rng.choice(["", "align:start", "position:50% line:90%"]),
                )
            )
        for fmt in ("srt", "vtt"):
            document = subtitle_qc.Document(
                fmt,
                cues,
                ["X-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:900000"] if fmt == "vtt" else [],
                list(cues),
                [],
            )
            content, _ = subtitle_qc.serialize(document, fmt)
            path = tmp_path / f"{case}.{fmt}"
            path.write_text(content, encoding="utf-8")
            qc_parsed = (
                subtitle_qc.parse_srt(content)
                if fmt == "srt"
                else subtitle_qc.parse_vtt(content)
            )
            localized_parsed, _ = subtitle_localize.parse(path)
            _same_cues(qc_parsed, localized_parsed)


def test_seeded_malformed_subtitles_raise_only_validation_errors():
    rng = random.Random(20261231)
    alphabet = string.ascii_letters + string.digits + "\n\r:,- >\tسلام日本語🙂\ufeff\u200b"
    for _ in range(500):
        raw = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 600)))
        for parser in (subtitle_qc.parse_srt, subtitle_qc.parse_vtt):
            try:
                document = parser(raw)
            except ValueError:
                continue
            assert document.cues
            assert len(document.cues) <= subtitle_qc.MAX_CUES

