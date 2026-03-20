// src/tabs/AuditTrailTab.jsx
// Full audit trail: agent log, approval log, vendor queries, corrigenda

import { useState, useEffect } from 'react';
import {
    getAudit, getApprovals, getVendorQueries, getCorrigenda
} from '../services/api';

const TABS = [
    { key: 'agent', label: '🤖 Agent Log' },
    { key: 'approval', label: '✅ Approvals' },
    { key: 'vendor', label: '🏢 Vendor Queries' },
    { key: 'corrig', label: '📋 Corrigenda' },
];

export default function AuditTrailTab({ sessionId }) {
    const [activeTab, setActiveTab] = useState('agent');
    const [rows, setRows] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const load = async () => {
        setLoading(true);
        setError('');
        try {
            let data;
            if (activeTab === 'agent') { const r = await getAudit(sessionId); data = r.records; }
            if (activeTab === 'approval') { const r = await getApprovals(sessionId); data = r.approvals; }
            if (activeTab === 'vendor') { const r = await getVendorQueries(sessionId); data = r.vendor_queries; }
            if (activeTab === 'corrig') { const r = await getCorrigenda(sessionId); data = r.corrigenda; }
            setRows(data || []);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { load(); }, [activeTab, sessionId]);

    const cols = getColumns(activeTab);

    return (
        <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16, flexWrap: 'wrap', gap: 10 }}>
                <div>
                    <h2 style={{ fontSize: 16, color: 'var(--text-bright)', marginBottom: 4 }}>
                        🔍 Audit Trail
                    </h2>
                    <div style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                        Session: <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--gold)' }}>{sessionId}</span>
                        {' '} — Immutable INSERT-only records
                    </div>
                </div>
                <button className="btn btn-ghost btn-sm" onClick={load} disabled={loading}>
                    {loading ? <span className="spinner" style={{ width: 12, height: 12 }} /> : '🔄'} Refresh
                </button>
            </div>

            {/* Sub-tabs */}
            <div style={{ display: 'flex', gap: 4, marginBottom: 14, flexWrap: 'wrap' }}>
                {TABS.map(t => (
                    <button
                        key={t.key}
                        className={`tab-btn${activeTab === t.key ? ' active' : ''}`}
                        style={{ height: 36, fontSize: 12 }}
                        onClick={() => setActiveTab(t.key)}
                    >
                        {t.label}
                    </button>
                ))}
            </div>

            {error && <div className="rec-banner no" style={{ marginBottom: 12 }}>⚠️ {error}</div>}

            {loading ? (
                <div className="empty-state">
                    <span className="spinner" />
                    <span>Loading audit records…</span>
                </div>
            ) : rows.length === 0 ? (
                <div className="empty-state">
                    <div className="empty-state-icon">📭</div>
                    <div className="empty-state-text">No records yet for this session.<br />Submit a query to begin.</div>
                </div>
            ) : (
                <div className="audit-table-wrap">
                    <table className="audit-table">
                        <thead>
                            <tr>{cols.map(c => <th key={c.key}>{c.label}</th>)}</tr>
                        </thead>
                        <tbody>
                            {rows.map((row, i) => (
                                <tr key={i}>
                                    {cols.map(c => (
                                        <td key={c.key} title={row[c.key] || ''}>
                                            {c.render ? c.render(row[c.key], row) : (row[c.key] || '—')}
                                        </td>
                                    ))}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}

function getColumns(tab) {
    if (tab === 'agent') return [
        { key: 'timestamp_utc', label: 'Timestamp' },
        { key: 'agent_name', label: 'Agent' },
        { key: 'action', label: 'Action' },
        {
            key: 'status', label: 'Status', render: (v) => (
                <span className={`badge ${v === 'ERROR' ? 'badge-fail' : v === 'WARNING' ? 'badge-warn' : 'badge-pass'}`}>{v}</span>
            )
        },
        { key: 'input_hash', label: 'Input Hash' },
        { key: 'output_summary', label: 'Output Summary', render: v => v ? v.slice(0, 80) + (v.length > 80 ? '…' : '') : '—' },
        { key: 'retrieval_docs', label: 'RAG Docs' },
    ];

    if (tab === 'approval') return [
        { key: 'timestamp_utc', label: 'Timestamp' },
        { key: 'document_hash', label: 'Doc Hash' },
        {
            key: 'ai_recommendation', label: 'AI Rec', render: (v) => (
                <span className={`badge ${v === 'YES' ? 'badge-pass' : v === 'NO' ? 'badge-fail' : 'badge-warn'}`}>{v}</span>
            )
        },
        {
            key: 'human_decision', label: 'Human Decision', render: (v) => (
                <span className={`badge ${v === 'APPROVED' ? 'badge-pass' : v === 'REJECTED' ? 'badge-fail' : 'badge-info'}`}>{v}</span>
            )
        },
        { key: 'decided_by', label: 'Decided By' },
        { key: 'remarks', label: 'Remarks', render: v => v ? v.slice(0, 80) : '—' },
    ];

    if (tab === 'vendor') return [
        { key: 'timestamp_utc', label: 'Timestamp' },
        { key: 'vendor_id', label: 'Vendor ID' },
        { key: 'question', label: 'Question', render: v => v ? v.slice(0, 80) + (v.length > 80 ? '…' : '') : '—' },
        { key: 'rfp_sections_cited', label: 'Sections Cited' },
        { key: 'status', label: 'Status', render: v => <span className="badge badge-pass">{v}</span> },
    ];

    if (tab === 'corrig') return [
        { key: 'timestamp_utc', label: 'Timestamp' },
        { key: 'rfp_title', label: 'RFP Title' },
        { key: 'version_no', label: 'Version', render: v => <span className="badge badge-info">v{v}</span> },
        { key: 'original_clause', label: 'Original', render: v => v ? v.slice(0, 60) + '…' : '—' },
        { key: 'amended_clause', label: 'Amended', render: v => v ? v.slice(0, 60) + '…' : '—' },
        { key: 'approved_by', label: 'Approved By' },
    ];

    return [];
}
