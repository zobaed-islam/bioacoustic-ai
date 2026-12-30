// BioAcoustic AI - Cloudflare Worker + D1 User Memory, Auth, Multimodal Audio AI & Gemini Live Proxy
// Made with love by Pickko (MD Zobaed Islam Shanto) | PixelPie Media

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type,Authorization',
};

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { ...CORS, 'Content-Type': 'application/json' } });

async function getUserId(req, env) {
  const auth = req.headers.get('Authorization') || '';
  if (!auth.startsWith('Bearer ')) return 'guest_default';
  const token = auth.slice(7).trim();
  if (!token) return 'guest_default';
  const row = await env.DB.prepare('SELECT id FROM users WHERE id = ?').bind(token).first();
  return row ? row.id : 'guest_default';
}

function safeJsonParse(txt, fallback = null) {
  try {
    return JSON.parse(txt);
  } catch (_) {
    const m = String(txt || '').match(/\{[\s\S]*\}/);
    if (m) {
      try { return JSON.parse(m[0]); } catch (_) {}
    }
    return fallback;
  }
}

async function callGeminiGenerate(env, preferredModel, bodyObj) {
  const candidates = [
    preferredModel,
    env.GEMINI_MODEL,
    'gemini-3.5-flash-lite',
    'gemini-3.5-flash',
    'gemini-flash-latest',
    'gemini-2.5-flash-lite',
    'gemini-3-flash-preview',
  ]
    .filter(Boolean)
    .filter((v, i, a) => a.indexOf(v) === i);
  let lastResp = null;
  let lastText = '';
  for (const model of candidates) {
    const resp = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${env.GEMINI_API_KEY}`,
      { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(bodyObj) }
    );
    if (resp.ok) {
      const data = await resp.json();
      return { ok: true, model, text: data?.candidates?.[0]?.content?.parts?.[0]?.text || '' };
    }
    lastResp = resp;
    lastText = await resp.text();
    if (![400, 404, 429, 500, 503].includes(resp.status)) break;
  }
  return { ok: false, status: lastResp ? lastResp.status : 502, detail: lastText.slice(0, 220) };
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const url = new URL(req.url);

    if (url.pathname === '/api/health') {
      return json({
        status: 'ok',
        service: 'bioacoustic-ai-edge',
        author: 'Pickko (MD Zobaed Islam Shanto)',
        gemini_configured: Boolean(env.GEMINI_API_KEY),
      });
    }

    if (url.pathname === '/api/ai/models') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models?key=${env.GEMINI_API_KEY}`);
      const d = await r.json();
      const names = (d.models || []).filter(m => (m.supportedGenerationMethods || []).includes('generateContent')).map(m => m.name);
      return json({ models: names });
    }

    if (url.pathname === '/api/auth/guest' && req.method === 'POST') {
      const id = 'guest_' + crypto.randomUUID().slice(0, 12);
      await env.DB.prepare('INSERT OR IGNORE INTO users (id, provider, display_name) VALUES (?, ?, ?)').bind(id, 'guest', 'Guest User').run();
      return json({ token: id, provider: 'guest', display_name: 'Guest User' });
    }

    if (url.pathname === '/api/auth/email' && req.method === 'POST') {
      const body = await req.json();
      const email = String(body.email || '').trim().toLowerCase();
      if (!email.includes('@')) return json({ error: 'Valid email required' }, 400);
      const existing = await env.DB.prepare('SELECT id FROM users WHERE email = ?').bind(email).first();
      const id = existing ? existing.id : 'usr_' + crypto.randomUUID().slice(0, 12);
      if (!existing) {
        await env.DB.prepare('INSERT INTO users (id, provider, email, display_name) VALUES (?, ?, ?, ?)').bind(id, 'email', email, email.split('@')[0]).run();
      }
      return json({ token: id, provider: 'email', email });
    }

    if (url.pathname === '/api/auth/google' && req.method === 'POST') {
      if (!env.GOOGLE_CLIENT_ID) return json({ error: 'Set GOOGLE_CLIENT_ID secret on Cloudflare Worker' }, 501);
      const redirect = encodeURIComponent(url.origin + '/api/auth/google/callback');
      const authUrl = `https://accounts.google.com/o/oauth2/v2/auth?client_id=${env.GOOGLE_CLIENT_ID}&redirect_uri=${redirect}&response_type=code&scope=openid%20email%20profile`;
      return json({ auth_url: authUrl });
    }

    if (url.pathname === '/api/memory' && req.method === 'GET') {
      const uid = await getUserId(req, env);
      const row = await env.DB.prepare('SELECT context_json FROM patient_memory WHERE user_id = ?').bind(uid).first();
      return json(row ? JSON.parse(row.context_json) : { baseline: { resting_hr_bpm: 70, resting_rr_rpm: 14 }, sessions: [] });
    }

    if (url.pathname === '/api/memory' && req.method === 'PUT') {
      const uid = await getUserId(req, env);
      const payload = await req.json();
      await env.DB.prepare('INSERT OR IGNORE INTO users (id, provider, display_name) VALUES (?, ?, ?)').bind(uid, 'guest', 'Guest').run();
      await env.DB.prepare(
        "INSERT INTO patient_memory (user_id, context_json, updated_at) VALUES (?, ?, datetime('now')) ON CONFLICT(user_id) DO UPDATE SET context_json = excluded.context_json, updated_at = datetime('now')"
      ).bind(uid, JSON.stringify(payload)).run();

      const sessions = Array.isArray(payload.sessions) ? payload.sessions : [];
      const latest = sessions[sessions.length - 1];
      if (latest && latest.session_id) {
        const dsp = latest.dsp_metrics || {};
        const out = latest.outcome || {};
        await env.DB.prepare(
          'INSERT OR REPLACE INTO sessions (session_id, user_id, mode, bpm, rr_rpm, snr_db, outcome_status, confidence, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
        ).bind(
          String(latest.session_id),
          uid,
          String(latest.mode || dsp.mode || 'heart'),
          typeof dsp.estimated_bpm === 'number' ? dsp.estimated_bpm : null,
          typeof dsp.estimated_rr_rpm === 'number' ? dsp.estimated_rr_rpm : null,
          typeof dsp.quality_gate?.snr_db === 'number' ? dsp.quality_gate.snr_db : null,
          String(out.status || 'Logged'),
          typeof out.confidence === 'number' ? out.confidence : null,
          JSON.stringify(latest)
        ).run();
      }
      return json({ ok: true, user_id: uid, session_count: sessions.length });
    }

    if (url.pathname === '/api/ai/analyze-audio' && req.method === 'POST') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const body = await req.json();
      const dsp = body.dsp || {};
      const longitudinal = body.longitudinal || {};
      const baseline = body.baseline || {};

      const sysPrompt = `You are a warm, calm, non-diagnostic acoustic bio-signal screening assistant made by Pickko at PixelPie Media.
Inspect BOTH the attached 16 kHz audio recording (when present) and the Stage 1-3 deterministic DSP + longitudinal comparison JSON.
Rules:
1. Write in plain English understandable for ages 10 to 90+. Never diagnose any disease.
2. Flag alarming or red-flag acoustic patterns (very high/low heart rate, marked beat irregularity, wheeze/stridor-like tonal bands, distressing cough bursts, or sharp shift from 7d/30d personal baseline) by setting status="Seek Clinical Evaluation" and red_flag_alert=true.
3. Generate 2 to 4 concise, tailored follow-up questions with selectable options specific to this recording mode (${dsp.mode || 'heart'}) and findings.
4. Return STRICT JSON only:
{
  "status": "Within Baseline" | "Re-record Needed" | "Track & Monitor" | "Seek Clinical Evaluation",
  "confidence": 0.0-1.0,
  "summary": "1-2 plain-English sentences describing what the sound wave and DSP numbers show",
  "heard_features": "short phrase describing acoustic quality and sound character",
  "red_flag_alert": false,
  "red_flag_reason": "",
  "next_steps": ["step 1", "step 2"],
  "followup_questions": [{"id": "q1", "question": "short plain question", "options": ["Option A", "Option B", "Option C"]}]
}`;

      const parts = [{
        text: JSON.stringify({
          stage1_to_3_dsp: dsp,
          longitudinal_comparison: longitudinal,
          patient_baseline: baseline,
        }),
      }];
      if (body.audio_base64) {
        parts.push({ inlineData: { mimeType: body.mime_type || 'audio/wav', data: body.audio_base64 } });
      }

      const res = await callGeminiGenerate(env, body.model, {
        systemInstruction: { parts: [{ text: sysPrompt }] },
        contents: [{ role: 'user', parts }],
        generationConfig: { temperature: 0.2, responseMimeType: 'application/json' },
      });
      if (!res.ok) return json({ error: `Gemini HTTP ${res.status}`, detail: res.detail }, res.status);
      const parsed = safeJsonParse(res.text, {
        status: 'Track & Monitor',
        confidence: 0.6,
        summary: 'Acoustic screening completed. Answer the quick check-in questions below to refine your summary.',
        heard_features: 'Audio reviewed',
        red_flag_alert: false,
        red_flag_reason: '',
        next_steps: ['Answer the tailored follow-up questions below.'],
        followup_questions: [],
      });
      parsed.model_used = res.model;
      return json(parsed);
    }

    if (url.pathname === '/api/ai/refine' && req.method === 'POST') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const body = await req.json();
      const sysPrompt = `You are a calm, non-diagnostic acoustic screening assistant. Combine the Stage 1-3 DSP metrics, longitudinal baseline diff, initial audio observations, and the user's post-recording Q&A answers into a final plain-English screening verdict (ages 10 to 90+). Never diagnose diseases. If red-flag symptoms (chest pain, severe shortness of breath, fainting, dizziness, persistent high rate/wheezing) are present, set status="Seek Clinical Evaluation" and red_flag_alert=true.
Return STRICT JSON:
{
  "status": "Within Baseline" | "Re-record Needed" | "Track & Monitor" | "Seek Clinical Evaluation",
  "confidence": 0.0-1.0,
  "summary": "1-2 short plain-English sentences",
  "red_flag_alert": false,
  "red_flag_reason": "",
  "next_steps": ["step 1", "step 2"]
}`;
      const res = await callGeminiGenerate(env, body.model, {
        systemInstruction: { parts: [{ text: sysPrompt }] },
        contents: [{ role: 'user', parts: [{ text: JSON.stringify(body) }] }],
        generationConfig: { temperature: 0.2, responseMimeType: 'application/json' },
      });
      if (!res.ok) return json({ error: `Gemini HTTP ${res.status}`, detail: res.detail }, res.status);
      const parsed = safeJsonParse(res.text, null);
      if (!parsed) return json({ error: 'Invalid AI JSON' }, 502);
      parsed.model_used = res.model;
      return json(parsed);
    }

    if (url.pathname === '/api/ai/chat' && req.method === 'POST') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const body = await req.json();
      const res = await callGeminiGenerate(env, body.model, {
        systemInstruction: { parts: [{ text: 'You are a calm, non-diagnostic acoustic bio-signal screening assistant. Keep answers short (1-3 plain-English sentences). Never diagnose diseases.' }] },
        contents: [{ role: 'user', parts: [{ text: JSON.stringify(body) }] }],
      });
      if (!res.ok) return json({ error: `Gemini HTTP ${res.status}`, detail: res.detail }, res.status);
      return json({ reply: res.text || 'No response.', model_used: res.model });
    }

    if (url.pathname === '/api/live/token' && req.method === 'POST') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const expireTime = new Date(Date.now() + 15 * 60 * 1000).toISOString();
      const resp = await fetch(`https://generativelanguage.googleapis.com/v1alpha/auth_tokens?key=${env.GEMINI_API_KEY}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uses: 1, expireTime }),
      });
      const data = await resp.json();
      if (!resp.ok) return json({ error: data?.error?.message || 'Token mint failed', fallback_ws: true }, resp.status);
      return json({
        token: data.name,
        expireTime,
        ws_url: 'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1alpha.GenerativeService.BidiGenerateContentConstrained',
      });
    }

    if (url.pathname === '/api/ai/live' && req.headers.get('Upgrade') === 'websocket') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const upstreamUrl = `https://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=${env.GEMINI_API_KEY}`;
      const upstreamResp = await fetch(upstreamUrl, { headers: { Upgrade: 'websocket' } });
      if (!upstreamResp.webSocket) return json({ error: 'Failed to connect to Gemini Live' }, 502);
      const upstream = upstreamResp.webSocket;
      upstream.accept();
      const pair = new WebSocketPair();
      const [client, server] = Object.values(pair);
      server.accept();
      server.addEventListener('message', (e) => { try { upstream.send(e.data); } catch (_) {} });
      upstream.addEventListener('message', (e) => { try { server.send(e.data); } catch (_) {} });
      server.addEventListener('close', () => { try { upstream.close(); } catch (_) {} });
      upstream.addEventListener('close', () => { try { server.close(); } catch (_) {} });
      return new Response(null, { status: 101, webSocket: client });
    }

    return json({ error: 'Not found' }, 404);
  },
};
