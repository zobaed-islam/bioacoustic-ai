# BioAcoustic AI

Listen to your heart and lung sounds in 15 seconds on your phone and get a plain-English check against your personal baseline.

## Download
- **Web APK (PWA — Instant Install on Android Chrome / Desktop)**: https://bioacoustic-ai.pages.dev/
- **Android APK (v1.2.0, Signed & Installable)**: [Download BioAcoustic-AI-v1.2.0.apk (Pages CDN)](https://bioacoustic-ai.pages.dev/downloads/BioAcoustic-AI-v1.2.0.apk) · [Download via GitHub](https://github.com/zobaed-islam/bioacoustic-ai/raw/main/releases/BioAcoustic-AI-v1.2.0.apk)

## How It Works

```mermaid
flowchart LR
    A["1. Sign In or Guest"] --> B["2. Allow Mic (or Demo/Upload)"]
    B --> C["3. 15s Raw 48 kHz Capture"]
    C --> D["4. Effort-Mode DSP (Auto-Boost + SNR + BPM)"]
    D --> E["5. Plain-English Baseline Result & Optional AI Q&A"]
```

| Listen & Capture | Check-In & AI Q&A | Pro DSP Studio | History & Baseline |
| :---: | :---: | :---: | :---: |
| ![Listen Screen](assets/audit_screenshots/listen_final.png) | ![Check-In & AI Chat](assets/audit_screenshots/checkin_ai_chat.png) | ![DSP Studio](assets/audit_screenshots/studio_dsp_drawer.png) | ![History & Trend](assets/audit_screenshots/history_final.png) |

## Why Use BioAcoustic AI
- **No extra hardware**: Uses your phone's built-in microphone—no stethoscope or wearable required.
- **Works in real-world rooms**: 4-stage Effort-Mode DSP removes DC offset, boosts quiet signals up to +42 dB, filters noise, and checks SNR.
- **Plain English for ages 10 to 90+**: Shows whether your reading is within your personal baseline or worth discussing with a doctor.
- **Private & local-first**: Audio is processed on-device; optional cloud sync uses Cloudflare D1.

## How It Optimizes Daily Health Checkups
- **15-second morning or evening check**: Track your resting heart rate and rhythm consistency over time instead of guessing.
- **Better doctor visits**: Bring clear BPM, SNR, and trend history to your appointment.
- **Quick symptom context**: Pair your recording with a 1-tap check-in and optional Gemini AI follow-up questions.

## What's Inside
- Raw 48 kHz microphone capture (with auto-boost up to +42 dB)
- 4-stage Effort-Mode DSP analysis (DC-offset removal, adaptive auto-boost, multi-band filtering + SNR, dual BPM estimation)
- Gemini Live (`gemini-live-1`) native audio agent with full app tool calling
- Optional Gemini AI follow-up Q&A
- Cloudflare D1 cloud sync
- Google, Email, and Guest sign-in
- Installable PWA (Web APK) + Android APK (`android_twa/`)

## Local / Cloudflare Run
```bash
# Deploy Cloudflare Worker + D1
cd cloudflare
npx wrangler deploy

# Deploy Frontend to Cloudflare Pages
npx wrangler pages deploy frontend --project-name=bioacoustic-ai
```

## Non-Diagnostic Notice
BioAcoustic AI is an educational and personal wellness screening tool only. It is **not** a medical device and does not diagnose, treat, cure, or prevent any disease. Always consult a qualified healthcare professional for medical advice.

## Credits & Contact
**Made with love by Pickko (MD Zobaed Islam Shanto)**  
Designer-builder at PixelPie Media | Final-semester B.Sc. in EEE, Southeast University  
- Portfolio: https://pixelpiemedia.pages.dev/
- GitHub: https://github.com/zobaed-islam
- LinkedIn: https://www.linkedin.com/in/md-zobaed-islam-shanto-98bb50362/
- Email: mdzobaedislamshanto@gmail.com
