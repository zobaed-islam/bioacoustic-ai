# I Built a Free App That Uses Your Phone Mic to Check Heart & Lung Sounds in 15 Seconds

Most health apps require a smartwatch, a subscription, or throw confusing charts at you. I wanted something calm, open-source, and genuinely simple enough for anyone from a 10-year-old to a grandparent.

**BioAcoustic AI** turns a standard phone microphone into a voice-guided, non-diagnostic acoustic screening tool:

1. Press your phone gently against your chest in a quiet room.
2. A calm voice guides you through a 15-second raw 48 kHz capture (browser noise cancellation disabled so low-frequency sounds are preserved).
3. A deterministic Signal Quality Gate blocks noisy clips before AI runs.
4. Answer 4 quick tap-based questions and get a plain-English outcome: Within Baseline, Re-record Needed, Track & Monitor, or Seek Clinical Evaluation.

## Architecture Highlights
- **Frontend PWA / Web APK:** Single-file layer-separated UI with full-res editorial plates, rounded-rectangle vector icon suite, AudioWorklet 48 kHz capture, and Web Audio biquad DSP filters.
- **Signal Processing Backend:** FastAPI + SciPy/NumPy DSP pipeline (`20-150 Hz` Heart, `100-2000 Hz` Lungs, `300-4500 Hz` Cough, `50/60 Hz` mains notch).
- **Cloudflare Edge + D1 Memory:** Guest, Email, and Google login synced to Cloudflare D1 SQLite.
- **AI Reasoning:** Native Gemini 2.5 Flash REST integration with strict non-diagnostic safety boundaries and offline rule fallback.

## Try It & Connect
- Portfolio: https://pixelpiemedia.pages.dev/
- GitHub: https://github.com/zobaed-islam
- LinkedIn: https://www.linkedin.com/in/md-zobaed-islam-shanto-98bb50362/

Made with love by Pickko (MD Zobaed Islam Shanto), PixelPie Media.
