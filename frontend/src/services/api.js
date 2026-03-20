// src/services/api.js
// All communication with the FastAPI backend.
// BASE_URL is intentionally empty — requests go via the Vite dev proxy
// (vite.config.js forwards /api/* → http://localhost:8000) to avoid CORS.
const BASE_URL = '';

export async function runWorkflow({ user_query, vendor_id, rfp_title, session_id }) {
  const res = await fetch(`${BASE_URL}/api/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_query, vendor_id, rfp_title, session_id }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Server error ${res.status}`);
  }
  return res.json();
}

export async function getAudit(session_id) {
  const res = await fetch(`${BASE_URL}/api/audit/${session_id}`);
  return res.json();
}

export async function getApprovals(session_id) {
  const res = await fetch(`${BASE_URL}/api/audit/${session_id}/approvals`);
  return res.json();
}

export async function getVendorQueries(session_id) {
  const res = await fetch(`${BASE_URL}/api/audit/${session_id}/vendor-queries`);
  return res.json();
}

export async function getCorrigenda(session_id) {
  const res = await fetch(`${BASE_URL}/api/audit/${session_id}/corrigenda`);
  return res.json();
}

export async function getSessions() {
  const res = await fetch(`${BASE_URL}/api/sessions`);
  return res.json();
}

export async function approveRFP(payload) {
  const res = await fetch(`${BASE_URL}/api/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Server error ${res.status}`);
  }
  return res.json();
}

export function getPdfUrl(filename) {
  return `${BASE_URL}/api/pdf/${filename}`;
}

export async function updateKnowledgeBase(session_id, file) {
  const form = new FormData();
  if (file) form.append('file', file);
  const res = await fetch(
    `${BASE_URL}/api/knowledge-base?session_id=${session_id}`,
    { method: 'POST', body: form }
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'KB update failed');
  }
  return res.json();
}

export function createEventSource(session_id) {
  return new EventSource(`${BASE_URL}/api/events/${session_id}`);
}
