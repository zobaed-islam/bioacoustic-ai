"""Deterministic acoustic bio-signal DSP pipeline with Signal Quality Gate.

Uses SciPy + NumPy out of the box, with optional PyWavelets (wavelet denoising)
and Librosa (spectral flatness/centroid) acceleration when installed.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt, find_peaks, iirnotch, welch

try:
    import pywt  # type: ignore

    HAS_PYWT = True
except ImportError:
    HAS_PYWT = False

try:
    import librosa  # type: ignore

    HAS_LIBROSA = True
except ImportError:
    HAS_LIBROSA = False


MODE_BANDS: Dict[str, Tuple[float, float]] = {
    "heart": (20.0, 150.0),
    "lungs": (100.0, 2000.0),
    "cough": (300.0, 4500.0),
    "custom": (20.0, 6000.0),
}


@dataclass
class QualityGateResult:
    passed: bool
    snr_db: float
    peak_amplitude: float
    rms_amplitude: float
    clipping_ratio: float
    mains_hum_ratio: float
    reasons: List[str]
    rerecord_tips: List[str]


@dataclass
class DSPAnalysisResult:
    mode: str
    duration_sec: float
    sample_rate_hz: int
    band_hz: Tuple[float, float]
    notch_hz: Optional[float]
    wavelet_denoised: bool
    quality_gate: QualityGateResult
    estimated_bpm: Optional[float]
    beat_regularity_cv: Optional[float]
    s1_s2_peak_count: int
    estimated_rr_rpm: Optional[float]
    wheeze_band_ratio: Optional[float]
    crackle_band_ratio: Optional[float]
    spectral_centroid_hz: Optional[float]
    baseline_hr_delta_bpm: Optional[float]
    classifier_hook: Dict[str, object]


def load_audio_mono(file_path: str, target_sr: int = 16000) -> Tuple[int, np.ndarray]:
    """Decode WAV/OGG/MP3/M4A into normalized mono float64 array."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".wav":
        sr, data = wavfile.read(file_path)
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        if np.issubdtype(data.dtype, np.integer):
            max_val = float(np.iinfo(data.dtype).max)
            sig = data.astype(np.float64) / max_val
        else:
            sig = data.astype(np.float64)
        return sr, sig

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name
    try:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            file_path,
            "-ac",
            "1",
            "-ar",
            str(target_sr),
            tmp_wav,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg decode failed: {proc.stderr.strip()[:240]}")
        sr, data = wavfile.read(tmp_wav)
        sig = data.astype(np.float64) / 32768.0
        return sr, sig
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


def apply_notch(sig: np.ndarray, sr: int, notch_hz: Optional[float], q: float = 25.0) -> np.ndarray:
    if not notch_hz or notch_hz < 15.0 or notch_hz >= sr / 2.0:
        return sig
    b, a = iirnotch(notch_hz / (sr / 2.0), q)
    return filtfilt(b, a, sig)


def apply_bandpass(sig: np.ndarray, sr: int, lo_hz: float, hi_hz: float, order: int = 4) -> np.ndarray:
    nyq = sr / 2.0
    lo = max(1.0, min(lo_hz, nyq - 2.0))
    hi = max(lo + 1.0, min(hi_hz, nyq - 1.0))
    b, a = butter(order, [lo / nyq, hi / nyq], btype="band")
    return filtfilt(b, a, sig)


def wavelet_denoise(sig: np.ndarray) -> Tuple[np.ndarray, bool]:
    """Soft-threshold db4 wavelet denoising when PyWavelets is installed."""
    if not HAS_PYWT or len(sig) < 64:
        return sig, False
    coeffs = pywt.wavedec(sig, "db4", level=4)
    sigma = np.median(np.abs(coeffs[-1])) / 0.6745 + 1e-12
    thresh = sigma * np.sqrt(2.0 * np.log(len(sig)))
    denoised_coeffs = [coeffs[0]] + [pywt.threshold(c, thresh, mode="soft") for c in coeffs[1:]]
    rec = pywt.waverec(denoised_coeffs, "db4")
    return rec[: len(sig)], True


def evaluate_quality_gate(
    raw: np.ndarray,
    filtered: np.ndarray,
    sr: int,
    mains_hz: float = 50.0,
) -> QualityGateResult:
    """Compute objective SNR, clipping, RMS floor, and mains hum dominance."""
    peak = float(np.max(np.abs(raw))) if len(raw) else 0.0
    rms = float(np.sqrt(np.mean(raw**2))) if len(raw) else 0.0
    clipping_ratio = float(np.mean(np.abs(raw) >= 0.98)) if len(raw) else 0.0

    # Frame-based SNR: top 15% active signal frames vs bottom 25% noise floor frames
    frame_len = max(1, int(sr * 0.25))
    n_frames = len(filtered) // frame_len
    if n_frames >= 4:
        frames = filtered[: n_frames * frame_len].reshape(n_frames, frame_len)
        frame_rms = np.sqrt(np.mean(frames**2, axis=1)) + 1e-12
        sig_level = float(np.percentile(frame_rms, 85))
        noise_level = float(np.percentile(frame_rms, 25))
        snr_db = float(20.0 * np.log10(sig_level / max(noise_level, 1e-12)))
    else:
        snr_db = 0.0

    # Mains hum energy ratio via Welch PSD
    freqs, psd = welch(raw, fs=sr, nperseg=min(4096, len(raw)))
    total_power = float(np.trapezoid(psd, freqs)) + 1e-15
    hum_mask = (freqs >= mains_hz - 3.0) & (freqs <= mains_hz + 3.0)
    hum_power = float(np.trapezoid(psd[hum_mask], freqs[hum_mask])) if np.any(hum_mask) else 0.0
    mains_hum_ratio = hum_power / total_power

    reasons: List[str] = []
    tips: List[str] = []

    if len(raw) / sr < 6.0:
        reasons.append("Recording shorter than 6 seconds.")
        tips.append("Record at least 15-30 seconds so rhythm and breathing cycles can stabilize.")
    if peak < 0.003 or rms < 0.0003:
        reasons.append(f"Signal level too low (peak={peak:.4f}, rms={rms:.5f}).")
        tips.append("Press the phone microphone firmly against skin (no clothing) in a quiet room.")
    if clipping_ratio > 0.02:
        reasons.append(f"Audio clipping detected ({clipping_ratio * 100:.1f}% saturated samples).")
        tips.append("Avoid rubbing the microphone or speaking loudly during capture.")
    if snr_db < 3.5:
        reasons.append(f"Low signal-to-noise ratio ({snr_db:.1f} dB).")
        tips.append("Turn off fans/AC, stay still, and hold breath briefly for heart-only capture.")
    if mains_hum_ratio > 0.45:
        reasons.append(f"Dominant {int(mains_hz)} Hz electrical hum ({mains_hum_ratio * 100:.0f}% power).")
        tips.append("Unplug phone charger and step away from fans or power adapters.")

    passed = len(reasons) == 0
    return QualityGateResult(
        passed=passed,
        snr_db=round(snr_db, 2),
        peak_amplitude=round(peak, 5),
        rms_amplitude=round(rms, 6),
        clipping_ratio=round(clipping_ratio, 5),
        mains_hum_ratio=round(mains_hum_ratio, 4),
        reasons=reasons,
        rerecord_tips=tips,
    )


def analyze_bioacoustic_file(
    file_path: str,
    mode: str = "heart",
    custom_band: Optional[Tuple[float, float]] = None,
    notch_hz: Optional[float] = 50.0,
    baseline_hr_bpm: Optional[float] = None,
) -> DSPAnalysisResult:
    """Run full deterministic DSP feature extraction and quality gating."""
    sr, raw = load_audio_mono(file_path)
    duration_sec = len(raw) / float(sr)

    lo_hz, hi_hz = custom_band if (mode == "custom" and custom_band) else MODE_BANDS.get(mode, (20.0, 150.0))
    sig = apply_notch(raw, sr, notch_hz)
    filtered = apply_bandpass(sig, sr, lo_hz, hi_hz)
    denoised, used_wavelet = wavelet_denoise(filtered)

    qg = evaluate_quality_gate(raw, denoised, sr, mains_hz=notch_hz or 50.0)

    # Heart envelope (20-150 Hz) for BPM & beat regularity
    heart_band = apply_bandpass(sig, sr, 20.0, 150.0)
    win_h = max(1, int(sr * 0.06))
    h_env = np.convolve(np.abs(heart_band), np.ones(win_h) / win_h, mode="same")
    h_ds = h_env[:: max(1, sr // 100)]  # 100 Hz envelope
    h_peaks, _ = find_peaks(h_ds, distance=42, prominence=np.std(h_ds) * 0.75)

    est_bpm: Optional[float] = None
    beat_cv: Optional[float] = None
    if len(h_peaks) >= 4:
        rr_sec = np.diff(h_peaks) / 100.0
        valid_rr = rr_sec[(rr_sec >= 0.42) & (rr_sec <= 1.6)]
        if len(valid_rr) >= 3:
            med_rr = float(np.median(valid_rr))
            clean_rr = valid_rr[np.abs(valid_rr - med_rr) <= med_rr * 0.35]
            if len(clean_rr) >= 3:
                mean_rr = float(np.mean(clean_rr))
                est_bpm = round(60.0 / mean_rr, 1)
                beat_cv = round(float(np.std(clean_rr) / mean_rr), 3)

    # Breathing envelope (300-4000 Hz) for respiratory rate
    breath_band = apply_bandpass(sig, sr, 300.0, min(4000.0, sr / 2.0 - 100.0))
    win_b = max(1, int(sr * 0.5))
    b_env = np.convolve(np.abs(breath_band), np.ones(win_b) / win_b, mode="same")
    b_ds = b_env[:: max(1, sr // 10)]  # 10 Hz envelope
    b_peaks, _ = find_peaks(b_ds, distance=18, prominence=np.std(b_ds) * 0.5)

    est_rr: Optional[float] = None
    if len(b_peaks) >= 2:
        b_intervals = np.diff(b_peaks) / 10.0
        valid_b = b_intervals[(b_intervals >= 1.8) & (b_intervals <= 10.0)]
        if len(valid_b) >= 1:
            est_rr = round(60.0 / float(np.mean(valid_b)), 1)

    # Spectral bands for lung screening (wheeze 400-1600 Hz, crackle 100-2000 Hz high-freq ratio)
    freqs, psd = welch(denoised, fs=sr, nperseg=min(4096, len(denoised)))
    tot_p = float(np.trapezoid(psd, freqs)) + 1e-15
    w_mask = (freqs >= 400.0) & (freqs <= 1600.0)
    c_mask = (freqs >= 1200.0) & (freqs <= 2500.0)
    wheeze_ratio = round(float(np.trapezoid(psd[w_mask], freqs[w_mask]) / tot_p), 4) if np.any(w_mask) else 0.0
    crackle_ratio = round(float(np.trapezoid(psd[c_mask], freqs[c_mask]) / tot_p), 4) if np.any(c_mask) else 0.0

    if HAS_LIBROSA:
        centroid = float(np.mean(librosa.feature.spectral_centroid(y=denoised, sr=sr)))
    else:
        centroid = float(np.sum(freqs * psd) / (np.sum(psd) + 1e-15))

    hr_delta = round(est_bpm - baseline_hr_bpm, 1) if (est_bpm is not None and baseline_hr_bpm is not None) else None

    return DSPAnalysisResult(
        mode=mode,
        duration_sec=round(duration_sec, 2),
        sample_rate_hz=sr,
        band_hz=(lo_hz, hi_hz),
        notch_hz=notch_hz,
        wavelet_denoised=used_wavelet,
        quality_gate=qg,
        estimated_bpm=est_bpm,
        beat_regularity_cv=beat_cv,
        s1_s2_peak_count=int(len(h_peaks)),
        estimated_rr_rpm=est_rr,
        wheeze_band_ratio=wheeze_ratio,
        crackle_band_ratio=crackle_ratio,
        spectral_centroid_hz=round(centroid, 1),
        baseline_hr_delta_bpm=hr_delta,
        classifier_hook={
            "status": "ready_for_onnx_or_torch_weights",
            "recommended_benchmarks": [
                "PhysioNet/CinC 2016 (PCG Heart Sound Classification)",
                "ICBHI 2017 (Respiratory Crackle/Wheeze Classification)",
            ],
        },
    )


def result_to_dict(res: DSPAnalysisResult) -> Dict[str, object]:
    return asdict(res)
