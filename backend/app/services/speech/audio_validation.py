import struct
from dataclasses import dataclass

from app.core.errors import ApiError

ALLOWED_AUDIO_FORMATS = ("webm", "ogg", "wav", "mp4", "mp3")


@dataclass(frozen=True)
class ValidatedAudio:
    data: bytes
    detected_format: str
    safe_filename: str
    content_type: str
    size_bytes: int
    duration_seconds: float | None
    warnings: list[str]


def _parse_wav_duration(data: bytes) -> float | None:
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return None
    offset = 12
    byte_rate: int | None = None
    data_size: int | None = None
    while offset + 8 <= len(data):
        chunk_id = data[offset : offset + 4]
        chunk_size = struct.unpack_from("<I", data, offset + 4)[0]
        payload_start = offset + 8
        if chunk_id == b"fmt " and chunk_size >= 16 and payload_start + 16 <= len(data):
            byte_rate = struct.unpack_from("<I", data, payload_start + 8)[0]
        elif chunk_id == b"data":
            data_size = min(chunk_size, max(0, len(data) - payload_start))
        offset = payload_start + chunk_size + (chunk_size % 2)
    if byte_rate and byte_rate > 0 and data_size is not None:
        return round(data_size / byte_rate, 2)
    return None


def _parse_ogg_opus_duration(data: bytes) -> float | None:
    if b"OpusHead" not in data[:256]:
        return None
    last_idx = data.rfind(b"OggS")
    if last_idx < 0 or last_idx + 14 > len(data):
        return None
    granule = struct.unpack_from("<q", data, last_idx + 6)[0]
    if granule <= 0:
        return None
    return round(granule / 48000.0, 2)


def _parse_mp4_duration(data: bytes) -> float | None:
    def _find_box(start: int, end: int, target: bytes) -> tuple[int, int] | None:
        pos = start
        steps = 0
        while pos + 8 <= end and steps < 256:
            steps += 1
            size = struct.unpack_from(">I", data, pos)[0]
            box_type = data[pos + 4 : pos + 8]
            if size < 8:
                break
            box_end = min(end, pos + size)
            if box_type == target:
                return pos + 8, box_end
            pos = box_end
        return None

    moov = _find_box(0, len(data), b"moov")
    if moov is None:
        return None
    mvhd = _find_box(moov[0], moov[1], b"mvhd")
    if mvhd is None or mvhd[0] + 20 > mvhd[1]:
        return None
    version = data[mvhd[0]]
    if version == 0 and mvhd[0] + 20 <= mvhd[1]:
        timescale, duration = struct.unpack_from(">II", data, mvhd[0] + 12)
    elif version == 1 and mvhd[0] + 32 <= mvhd[1]:
        timescale = struct.unpack_from(">I", data, mvhd[0] + 20)[0]
        duration = struct.unpack_from(">Q", data, mvhd[0] + 24)[0]
    else:
        return None
    if timescale <= 0 or duration <= 0:
        return None
    return round(duration / timescale, 2)


def _detect_audio_container(data: bytes) -> tuple[str, str]:
    if len(data) < 16:
        raise ApiError(400, "empty_or_invalid_audio", "Audio recording is empty or incomplete.")
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav", "audio/wav"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "webm", "audio/webm"
    if data[:4] == b"OggS":
        return "ogg", "audio/ogg"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        return "mp4", "audio/mp4"
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "mp3", "audio/mpeg"
    raise ApiError(
        400,
        "unsupported_audio_format",
        "Unsupported or corrupted audio format. Record using WebM, Ogg, WAV, MP4, or MP3.",
    )


def validate_audio_upload(
    data: bytes,
    *,
    max_audio_mb: int,
    max_duration_seconds: int,
    client_duration_seconds: float | None = None,
) -> ValidatedAudio:
    if not data:
        raise ApiError(400, "empty_audio_recording", "No audio data was received.")

    max_bytes = max_audio_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ApiError(
            413,
            "audio_file_too_large",
            f"Audio recording exceeds the {max_audio_mb} MB upload limit.",
        )

    detected_format, content_type = _detect_audio_container(data)
    parsed_duration: float | None = None
    if detected_format == "wav":
        parsed_duration = _parse_wav_duration(data)
    elif detected_format == "ogg":
        parsed_duration = _parse_ogg_opus_duration(data)
    elif detected_format == "mp4":
        parsed_duration = _parse_mp4_duration(data)
    effective_duration = parsed_duration if parsed_duration is not None else client_duration_seconds

    if effective_duration is not None and effective_duration > max_duration_seconds:
        raise ApiError(
            400,
            "audio_duration_exceeded",
            f"Audio recording exceeds the {max_duration_seconds}s maximum duration.",
        )

    warnings: list[str] = []
    if parsed_duration is not None and parsed_duration < 0.3:
        warnings.append("Recording was very short; review the transcript carefully.")

    return ValidatedAudio(
        data=data,
        detected_format=detected_format,
        safe_filename=f"interview-answer.{detected_format}",
        content_type=content_type,
        size_bytes=len(data),
        duration_seconds=effective_duration,
        warnings=warnings,
    )
