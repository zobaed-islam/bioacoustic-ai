# BioAcoustic AI

Listen to heart and lung sounds with your phone.

Made with love by Pickko.

## Use it

- Web app: https://bioacoustic-ai.pages.dev/
- Android APK: https://github.com/zobaed-islam/bioacoustic-ai/raw/main/releases/BioAcoustic-AI-v1.2.0.apk

## How it works

1. Sign in with Google, email, or guest mode.
2. Allow microphone access.
3. Read the short intro.
4. Press the phone to your chest in a quiet place and record for 15 seconds.
5. Answer a few questions and read the plain-English result.

You can also upload audio or use the demo signal.

## What it does

- Heart, lungs, cough, and raw sound modes.
- Sound quality checks. Bad recordings are rejected instead of guessed.
- History and baseline saved on the device.
- Optional Gemini help if you add your own API key.
- Optional Cloudflare Worker and D1 sync if the owner deploys them.

## Honest limits

- Screening and education only. It does not diagnose disease.
- A phone microphone is not a stethoscope, ECG, or medical test.
- Google sign-in needs owner Worker and Google OAuth setup. If it is not configured, the app says so and guest mode still works.
- Email mode saves the email on the device unless a Worker is configured. It is not email verification.
- No trained clinical classifier is included.

## Run locally

```bash
cd frontend
python3 -m http.server 8000
```

Open `http://localhost:8000`. Microphone access needs HTTPS or localhost.

## Credit

Made with love by Pickko

MD Zobaed Islam Shanto, PixelPie Media

Portfolio: https://pixelpiemedia.pages.dev/

GitHub: https://github.com/zobaed-islam

## License

MIT. See [LICENSE](LICENSE).
