# hissa_voice — voice channel (IVR + WhatsApp); Sarvam now, JanAI/Asha slot later
- `interfaces.py`: STT/TTS/IVR/WhatsApp protocols. `providers/`: Sarvam (`SARVAM_API_KEY`), mocks, `janai_asha.py` (stub, raises NotImplementedError).
- `ivr.py`: pure `step(state, event, deps)`; DTMF only (language, survey no., 1/2, token). Owner name comes from injected `lookup`, spoken via TTS.
- `whatsapp.py` + `router.py`: `build_router(handler, app_secret, verify_token)` for the backend to mount. HMAC-SHA256 signature check.
- Audio is never stored: sha256 + 30-day TTL flag only (`AudioRecord`).
- Safety: any 6+ digit run is rejected (Aadhaar/OTP shaped); outbound calls only via `CallbackRegistry`; women-heir token is keyed in, never spoken or kept.
- Eval: `python eval/metrics.py eval/samples/ref.txt eval/samples/hyp.txt` (CER, WER, read-back success; synthetic data).
- Test: `cd voice && python -m pytest` (or `uv run pytest`).
- Sarvam endpoints/model names (`saaras:v4`, `bulbul:v3`/`bulbul:v4-flash`, speaker `shubh`, request params) are not verified against the live API.
- Session 12: STT `saaras:v4` (WAV upload); TTS `bulbul:v3` 8000 Hz WAV for IVR, `SarvamTTS.for_whatsapp()` = mp3, `bulbul:v4-flash` selectable. `audio.to_wav_16k` (ffmpeg) transcodes WhatsApp OGG/Opus; pass as `WhatsAppHandler(prepare_audio=...)`; no ffmpeg => note skipped with a logged error. `providers/whatsapp_cloud.py` = Cloud API client (unverified against live API).
