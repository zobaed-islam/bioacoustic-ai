# BioAcoustic AI

Listen to your heart and lung sounds in 15 seconds on your phone and get a plain-English check against your personal baseline.

## How to Use
1. **Sign in or continue as Guest** (Google, Email, or one-tap Guest mode).
2. **Allow microphone access** (or tap **Skip for now** to try **Demo Signal** or **Upload**).
3. **Press your phone to your chest** for 15 seconds in a quiet spot to see your BPM, SNR, and baseline comparison.

## What's Inside
- Raw 48 kHz microphone capture (with auto-boost up to +42 dB)
- 4-stage Effort-Mode DSP analysis (DC-offset removal, adaptive auto-boost, multi-band filtering + SNR, dual BPM estimation)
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
