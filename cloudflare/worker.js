// BioAcoustic AI - Cloudflare Worker + D1 User Memory & Auth API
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
  const row = await env.DB.prepare('SELECT id FROM users WHERE id = ?').bind(token).first();
  return row ? row.id : 'guest_default';
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const url = new URL(req.url);

    if (url.pathname === '/api/health') {
      return json({ status: 'ok', service: 'bioacoustic-ai-edge', author: 'Pickko (MD Zobaed Islam Shanto)' });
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
      return json({ ok: true, user_id: uid });
    }

    if (url.pathname === '/api/ai/chat' && req.method === 'POST') {
      if (!env.GEMINI_API_KEY) return json({ error: 'GEMINI_API_KEY not configured' }, 501);
      const body = await req.json();
      const model = env.GEMINI_MODEL || 'gemini-2.5-flash';
      const resp = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${env.GEMINI_API_KEY}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: 'You are a calm, non-diagnostic acoustic bio-signal screening assistant. Never diagnose diseases.' }] },
          contents: [{ role: 'user', parts: [{ text: JSON.stringify(body) }] }],
        }),
      });
      const data = await resp.json();
      return json({ reply: data?.candidates?.[0]?.content?.parts?.[0]?.text || 'No response.' });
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
      return json({ token: data.name, expireTime });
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
