# Building Android APK & Web APK

## Option A: Web APK (Instant PWA via Cloudflare Pages)
1. Deploy `frontend/` to Cloudflare Pages (`npx wrangler pages deploy frontend --project-name=bioacoustic-ai`).
2. Open the HTTPS URL on Android Chrome -> tap **Add to Home screen / Install app**.
3. Chrome automatically installs it as a standalone **Web APK**.

## Option B: Native Android APK (Capacitor)
```bash
cd android_twa
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap add android
npx cap sync android
cd android && ./gradlew assembleRelease
```
Output APK: `android/app/build/outputs/apk/release/app-release-unsigned.apk`
Sign with `apksigner` or Android Studio -> Build -> Generate Signed Bundle/APK.
