// src/tabs/SessionOverviewTab.jsx
// All sessions summary with action counts and timestamps

import { useState, useEffect } from 'react';
import { getSessions } from '../services/api';

export default function SessionOverviewTab() {
    const [sessions, setSessions] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const load = async () => {
        setLoading(true);
        setError('');
        try {
            const data = await getSessions();
            setSessions(data.sessions || []);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { load(); }, []);

    return (
        <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                <div>
                    <h2 style={{ fontSize: 16, color: 'var(--text-bright)', marginBottom: 4 }}>📊 All Sessions Overview</h2>
                    <div style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                        Summary of all completed and active RFP workflow sessions
                    </div>
                </div>
                <button className="btn btn-ghost btn-sm" onClick={load} disabled={loading}>
                    {loading ? <span className="spinner" style={{ width: 12, height: 12 }} /> : '🔄'} Refresh
                </button>
            </div>

            {error && <div className="rec-banner no" style={{ marginBottom: 12 }}>⚠️ {error}</div>}

            {loading ? (
                <div className="empty-state"><span className="spinner" /><span>Loading sessions…</span></div>
            ) : sessions.length === 0 ? (
                <div className="empty-state">
                    <div className="empty-state-icon">🗂️</div>
                    <div className="empty-state-text">No sessions recorded yet. Start an RFP workflow to see data here.</div>
                </div>
            ) : (
                <>
                    {/* Summary stats */}
                    <div className="metrics-row" style={{ marginBottom: 20 }}>
                        <div className="metric-card">
                            <div className="metric-value">{sessions.length}</div>
                            <div className="metric-label">Total Sessions</div>
                        </div>
                        <div className="metric-card">
                            <div className="metric-value">
                                {sessions.reduce((a, s) => a + (s.total_actions || 0), 0)}
                            </div>
                            <div className="metric-label">Total Actions</div>
                        </div>
                        <div className="metric-card">
                            <div className="metric-value" style={{ color: '#ff8080' }}>
                                {sessions.reduce((a, s) => a + (s.errors || 0), 0)}
                            </div>
                            <div className="metric-label">Total Errors</div>
                        </div>
                        <div className="metric-card">
                            <div className="metric-value">
                                {sessions[0]?.last_action?.split(' ')[0] || '—'}
                            </div>
                            <div className="metric-label">Last Activity</div>
                        </div>
                    </div>

                    <div className="audit-table-wrap">
                        <table className="audit-table">
                            <thead>
                                <tr>
                                    <th>Session ID</th>
                                    <th>Total Actions</th>
                                    <th>Errors</th>
                                    <th>Started At</th>
                                    <th>Last Action</th>
                                    <th>Health</th>
                                </tr>
                            </thead>
                            <tbody>
                                {sessions.map((s, i) => {
                                    const health = s.errors === 0 ? 'pass' : s.errors <= 2 ? 'warn' : 'fail';
                                    return (
                                        <tr key={i}>
                                            <td>
                                                <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--gold)', fontSize: 11 }}>
                                                    {s.session_id}
                                                </span>
                                            </td>
                                            <td>{s.total_actions}</td>
                                            <td style={{ color: s.errors > 0 ? '#ff8080' : 'var(--text-dim)' }}>
                                                {s.errors || 0}
                                            </td>
                                            <td style={{ fontSize: 11, color: 'var(--text-dim)' }}>{s.started_at}</td>
                                            <td style={{ fontSize: 11, color: 'var(--text-dim)' }}>{s.last_action}</td>
                                            <td>
                                                <span className={`badge badge-${health}`}>
                                                    {health === 'pass' ? '✓ Clean' : health === 'warn' ? '⚠ Warn' : '✗ Errors'}
                                                </span>
                                            </td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>

                    <div style={{ marginTop: 16, padding: 12, background: 'var(--surface-card)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                        <div style={{ fontSize: 11, color: 'var(--text-dim)', lineHeight: 1.6 }}>
                            <strong style={{ color: 'var(--text)' }}>Audit DB:</strong> {' '}
                            <span style={{ fontFamily: 'var(--font-mono)' }}>./logs/rfp_audit.db</span>
                            {' · '} All records are INSERT-only. No edits or deletions from the application layer.
                        </div>
                    </div>
                </>
            )}
        </div>
    );
}
