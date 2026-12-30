# BioAcoustic AI

> Your phone listens to your heart and lungs, guides you with a calm voice for 15 seconds, and tells you in plain English whether you look within your baseline or should check with a doctor.

![BioAcoustic AI Announcement Poster](assets/posters/bioacoustic_announcement_poster_3x4.jpg)

[![License: MIT](https://img.shields.io/badge/License-MIT-0284c7.svg)](LICENSE)
[![PWA / Web APK](https://img.shields.io/badge/PWA-Web%20APK%20Ready-38bdf8.svg)](frontend/manifest.json)
[![Cloudflare D1](https://img.shields.io/badge/Cloudflare-Worker%20%2B%20D1-f38020.svg)](cloudflare/)
[![Gemini 2.5 Flash](https://img.shields.io/badge/AI-Gemini%202.5%20Flash-818cf8.svg)](backend/ai_loop.py)

## What It Does (Simple for Ages 10 to 90+)
1. **Press phone to your chest** in a quiet spot (or tap **Demo Signal** / **Upload**).
2. **A calm live voice guides you** through a 15-second raw 48 kHz recording.
3. **Get a plain-English answer** with one-tap symptom check-in questions and optional Gemini AI follow-up chat.

## Features
- **Raw 48 kHz Bio-Signal Capture:** `AudioWorklet` capture with AGC, noise suppression, and echo cancellation disabled.
- **Multi-Mode DSP Presets:** Heart (`20-150 Hz`), Lungs (`100-2000 Hz`), Cough (`300-4500 Hz`), Custom/Raw, plus `50/60 Hz` mains hum notch filter.
- **Signal Quality Gate:** Deterministic SNR, clipping, and duration checks block noisy recordings before AI runs.
- **Seamless Sign-In:** **Google Login**, **Email Login**, and instant **Guest Login** connected to **Cloudflare D1** user memory.
- **Gemini 2.5 Flash AI Loop:** Native REST integration in both frontend and backend with offline rule-based clinical safety fallback.
- **Installable Web APK & Android APK:** Full PWA (`manifest.json` + `sw.js`) and Capacitor Android build configuration.
- **App-Store-Ready Icon Suite & Editorial UI:** High-resolution layer-separated photography plates + rounded-rectangle vector squircle icons.

## Visual Showcase

| Listen Screen | Studio DSP Drawer | Check-In + AI Chat | App Icon Suite |
| :---: | :---: | :---: | :---: |
| ![Listen](assets/audit_screenshots/listen_final.png) | ![Studio](assets/audit_screenshots/studio_dsp_drawer.png) | ![AI Chat](assets/audit_screenshots/checkin_ai_chat.png) | ![Icons](assets/icons/bioacoustic_icon_suite_3x3.jpg) |

## Quick Start

### 1. Run Frontend Locally (or Deploy to Cloudflare Pages)
```bash
npx wrangler pages deploy frontend --project-name=bioacoustic-ai
```

### 2. Deploy Cloudflare Worker + D1 User Memory
```bash
cd cloudflare
npx wrangler d1 create bioacoustic_db
npx wrangler d1 execute bioacoustic_db --file=./schema.sql
npx wrangler secret put GEMINI_API_KEY
npx wrangler deploy
```

### 3. Run Optional Python FastAPI DSP Backend
```bash
cd backend
pip install -r requirements.txt
export GEMINI_API_KEY="your_key_here"
uvicorn main:app --reload --port 8000
```

## Non-Diagnostic Safety Notice
BioAcoustic AI is an **open-source, non-diagnostic screening and educational tool**. Phone microphones cannot replace a clinical stethoscope, ECG, or medical evaluation.

## Credits & Contact
**Made with love by Pickko (MD Zobaed Islam Shanto)**  
Designer-builder at **PixelPie Media** | Final-semester B.Sc. in EEE, Southeast University  
Middle Badda, Dhaka, Bangladesh

- **Portfolio:** https://pixelpiemedia.pages.dev/
- **GitHub:** https://github.com/zobaed-islam
- **LinkedIn:** https://www.linkedin.com/in/md-zobaed-islam-shanto-98bb50362/
- **Email:** mdzobaedislamshanto@gmail.com
- **Phone:** 01831844703 | **WhatsApp:** 01404546316

## Autonomous Publishing
See [AUTOGPT_MASTER_PROMPT.md](AUTOGPT_MASTER_PROMPT.md) for the complete end-to-end AutoGPT agentic prompt covering GitHub upload, Cloudflare deployment, APK/Web APK builds, SEO blog automation, and continuous social media promotion.
