# Self-hosted media service contract

Max AI calls only the optional self-hosted MEDIA_BASE_URL service. No external inference provider is called by this adapter. Set MEDIA_BASE_URL to a private service URL and optionally MEDIA_API_KEY in Railway Variables. If unset, media commands return an unavailable message.

Required endpoints:
- POST /v1/audio/transcriptions: multipart file; returns {"text":"recognized speech"}. Use self-hosted Whisper/faster-whisper.
- POST /v1/voices/clone: multipart file plus consent=true; returns {"voice_id":"..."}. Use a self-hosted voice cloning engine. Only create a profile after the user confirms ownership or permission.
- POST /v1/audio/speech: JSON {"input":"...","voice_id":"...","format":"ogg"}; returns OGG audio bytes.
- POST /v1/images/generations: JSON {"prompt":"..."}; returns image bytes.
- POST /v1/images/edits: multipart image and prompt; returns edited image bytes.

The adapter expects a bearer token when MEDIA_API_KEY is set. Use private networking. Limit uploads, validate MIME types, enforce quotas, delete source audio after profile creation unless storage is explicitly requested, and provide voice-profile deletion. Label synthesized audio as AI-generated. Do not clone third-party voices without authorization or create deceptive impersonations. Block non-consensual intimate imagery and sexual content involving minors.

Telegram:
- /voice_consent confirms ownership/permission; then send an audio sample.
- /voice_off disables cloning and clears the saved profile ID.
- /say TEXT synthesizes text using the saved voice.
- /image PROMPT requests image generation.
- Send a photo with a caption describing the edit.
- /adult explains the rules; /adult_accept records self-attested 18+ and acceptance; /adult_off disables the mode.
- Voice messages without cloning consent are transcribed.

Adult mode changes tone and permits stronger language/adult themes; it does not bypass safety restrictions. A command is self-attestation, not reliable age verification. A public release needs real age assurance, privacy notice, reporting, rate limits, and jurisdiction-specific legal review.

This is an integration contract, not a running media engine. Generation works only after a self-hosted service implements these endpoints and is deployed.
