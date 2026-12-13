import struct

from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from app.services.speech.audio_validation import validate_audio_upload


def test_security_headers_and_request_id_on_health() -> None:
    app = create_app(Settings(_env_file=None, app_env="test"))
    with TestClient(app) as client:
        res = client.get("/health", headers={"X-Request-ID": "req-m11-check"})
        assert res.status_code == 200
        assert res.headers["X-Request-ID"] == "req-m11-check"
        assert res.headers["X-Content-Type-Options"] == "nosniff"
        assert res.headers["X-Frame-Options"] == "DENY"
        assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "camera=()" in res.headers["Permissions-Policy"]


def test_ogg_opus_and_mp4_duration_validation() -> None:
    # Synthetic Ogg Opus page with granule=96000 (2.0s at 48kHz)
    ogg = b"OggS\x00\x02" + struct.pack("<q", 96000) + b"\x00" * 16 + b"OpusHead" + b"\x00" * 16
    v_ogg = validate_audio_upload(ogg, max_audio_mb=10, max_duration_seconds=180)
    assert v_ogg.detected_format == "ogg"
    assert v_ogg.duration_seconds == 2.0

    # Synthetic MP4 moov -> mvhd v0 with timescale=1000, duration=3500 (3.5s)
    mvhd_payload = b"\x00" * 12 + struct.pack(">II", 1000, 3500) + b"\x00" * 4
    mvhd_box = struct.pack(">I4s", 8 + len(mvhd_payload), b"mvhd") + mvhd_payload
    moov_box = struct.pack(">I4s", 8 + len(mvhd_box), b"moov") + mvhd_box
    ftyp_box = struct.pack(">I4s", 16, b"ftyp") + b"isom\x00\x00\x02\x00"
    mp4 = ftyp_box + moov_box
    v_mp4 = validate_audio_upload(mp4, max_audio_mb=10, max_duration_seconds=180)
    assert v_mp4.detected_format == "mp4"
    assert v_mp4.duration_seconds == 3.5

    # Synthetic WebM EBML with Duration (0x4489) = 2500.0 ms (2.5s)
    webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 12 + b"\x44\x89\x88" + struct.pack(">d", 2500.0)
    v_webm = validate_audio_upload(webm, max_audio_mb=10, max_duration_seconds=180)
    assert v_webm.detected_format == "webm"
    assert v_webm.duration_seconds == 2.5

    # Synthetic MP3 CBR 128 kbps MPEG-1 Layer III frame (16000 bytes = 1.0s)
    mp3_hdr = bytes([0xFF, 0xFB, 0x90, 0x00])
    mp3 = mp3_hdr + b"\x00" * (16000 - 4)
    v_mp3 = validate_audio_upload(mp3, max_audio_mb=10, max_duration_seconds=180)
    assert v_mp3.detected_format == "mp3"
    assert v_mp3.duration_seconds == 1.0
