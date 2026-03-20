// src/tabs/WorkspaceTab.jsx
// Main RFP workspace: inputs, chat, agent pipeline, activity stream, output, approval gate

import { useState, useRef, useCallback } from 'react';
import AgentPipeline from '../components/AgentPipeline';
import ActivityStream from '../components/ActivityStream';
import OutputPanel from '../components/OutputPanel';
import ApprovalGate from '../components/ApprovalGate';
import { runWorkflow, createEventSource } from '../services/api';

export default function WorkspaceTab({ sessionId, officerName }) {
    const [rfpTitle, setRfpTitle] = useState('RFP — IT Procurement 2026');
    const [vendorId, setVendorId] = useState('');
    const [userInput, setUserInput] = useState('');
    const [messages, setMessages] = useState([]);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');
    const [events, setEvents] = useState([]);
    const [agentStats, setAgentStats] = useState({});
    const esRef = useRef(null);

    const addEvent = useCallback((evt) => {
        setEvents(prev => [...prev, evt]);
        // Update agent status
        if (evt.agent && evt.agent !== 'System') {
            setAgentStats(prev => ({ ...prev, [evt.agent]: evt.status }));
        }
    }, []);

    const submit = useCallback(async () => {
        if (!userInput.trim() || loading) return;
        const query = userInput.trim();
        setUserInput('');
        setError('');
        setResult(null);
        setEvents([]);
        setAgentStats({});

        setMessages(prev => [...prev, { role: 'user', content: query, ts: new Date().toLocaleTimeString() }]);
        setLoading(true);

        // Open SSE stream BEFORE calling run (backend pushes events during invoke)
        esRef.current?.close();
        const es = createEventSource(sessionId);
        esRef.current = es;
        es.onmessage = (e) => {
            try { addEvent(JSON.parse(e.data)); } catch { /* ignore */ }
        };

        try {
            const res = await runWorkflow({
                user_query: query,
                vendor_id: vendorId || 'ANONYMOUS',
                rfp_title: rfpTitle,
                session_id: sessionId,
            });
            es.close();

            // Push final events from history if SSE missed any
            if (res.history) {
                res.history.forEach(h => {
                    const agentMatch = h.match(/\[(\w+)\]/);
                    addEvent({
                        agent: agentMatch?.[1] || 'System',
                        status: 'done',
                        message: h,
                        timestamp: new Date().toISOString(),
                    });
                });
            }

            setResult({ ...res, rfp_title: rfpTitle });
            const preview = (res.final_output || '').slice(0, 200) + (res.final_output?.length > 200 ? '…' : '');
            setMessages(prev => [...prev, { role: 'assistant', content: preview, ts: new Date().toLocaleTimeString(), full: res }]);
        } catch (e) {
            es.close();
            setError(e.message);
            addEvent({ agent: 'System', status: 'error', message: e.message, timestamp: new Date().toISOString() });
        } finally {
            setLoading(false);
        }
    }, [userInput, loading, sessionId, rfpTitle, vendorId, addEvent]);

    const onKeyDown = (e) => {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit();
    };

    const category = result?.category;

    return (
        <div>
            {/* Context inputs */}
            <div className="row" style={{ marginBottom: 16 }}>
                <div className="col">
                    <div className="input-group">
                        <label>📄 RFP Title</label>
                        <input
                            className="input-field"
                            value={rfpTitle}
                            onChange={e => setRfpTitle(e.target.value)}
                            placeholder="e.g. RFP — UPI Integration Services 2026"
                        />
                    </div>
                </div>
                <div className="col">
                    <div className="input-group">
                        <label>🏢 Vendor ID (leave blank for non-vendor queries)</label>
                        <input
                            className="input-field"
                            value={vendorId}
                            onChange={e => setVendorId(e.target.value)}
                            placeholder="e.g. VENDOR_FINTECH_42"
                        />
                    </div>
                </div>
            </div>

            {/* Agent Pipeline */}
            <AgentPipeline agentStatuses={agentStats} category={category} />

            {/* Activity Stream */}
            <div className="card-title" style={{ marginBottom: 6 }}>⚡ Agent Activity Stream</div>
            <ActivityStream events={events} loading={loading} />
            <div style={{ marginBottom: 16 }} />

            {/* Metrics row (after result) */}
            {result && (
                <div className="metrics-row">
                    <div className="metric-card">
                        <div className="metric-value" style={{ fontSize: 14, color: 'var(--blue-light)' }}>{result.category || '—'}</div>
                        <div className="metric-label">Route</div>
                    </div>
                    <div className="metric-card">
                        <div className="metric-value" style={{ fontSize: 14, color: getApprovalColor(result.approval_recommendation) }}>
                            {result.approval_recommendation || '—'}
                        </div>
                        <div className="metric-label">AI Verdict</div>
                    </div>
                    <div className="metric-card">
                        <div className="metric-value" style={{ fontSize: 14 }}>
                            {result.compliance_passed === true ? '✅' : result.compliance_passed === false ? '❌' : '—'}
                        </div>
                        <div className="metric-label">Compliance</div>
                    </div>
                    <div className="metric-card">
                        <div className="metric-value">{result.revision_count ?? 0}</div>
                        <div className="metric-label">Revisions</div>
                    </div>
                </div>
            )}

            {/* Chat window */}
            <div className="chat-window">
                <div className="chat-messages">
                    {messages.length === 0 && (
                        <div className="empty-state">
                            <div className="empty-state-icon">💬</div>
                            <div className="empty-state-text">
                                Enter a requirement below to start the RFP workflow.
                                <br />
                                <span style={{ fontSize: 11, color: 'var(--text-dim)', marginTop: 4, display: 'block' }}>
                                    Try: "Draft a clause for UPI transaction limits" · "What is the bid deadline?" · "Issue a corrigendum for Section 3.2"
                                </span>
                            </div>
                        </div>
                    )}
                    {messages.map((m, i) => (
                        <div key={i} className={`message ${m.role}`}>
                            <div className="message-bubble">{m.content}</div>
                            <div className="message-meta">{m.role === 'assistant' ? '🤖 AI System' : '👤 You'} · {m.ts}</div>
                        </div>
                    ))}
                    {loading && (
                        <div className="message assistant">
                            <div className="message-bubble" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                <span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} />
                                <span style={{ color: 'var(--text-dim)', fontSize: 12 }}>Agents collaborating…</span>
                            </div>
                        </div>
                    )}
                </div>
                <div className="chat-input-row">
                    <textarea
                        className="chat-input"
                        value={userInput}
                        onChange={e => setUserInput(e.target.value)}
                        onKeyDown={onKeyDown}
                        placeholder="Draft a clause / Ask a compliance question / Raise a vendor query / Issue a corrigendum… (Ctrl+Enter to send)"
                        rows={2}
                    />
                    <button
                        className="btn btn-gold"
                        onClick={submit}
                        disabled={loading || !userInput.trim()}
                        style={{ alignSelf: 'flex-end', height: 44 }}
                    >
                        {loading ? <span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> : '▶'}
                    </button>
                </div>
            </div>

            {error && (
                <div className="rec-banner no" style={{ marginBottom: 12 }}>⚠️ {error}</div>
            )}

            {/* Full output panel */}
            {result && <OutputPanel result={result} />}

            {/* Approval Gate */}
            {result && (
                <ApprovalGate
                    result={result}
                    sessionId={sessionId}
                    officerName={officerName}
                    onDone={() => setResult(null)}
                />
            )}
        </div>
    );
}

function getApprovalColor(rec) {
    if (rec === 'YES') return '#60d890';
    if (rec === 'NO') return '#ff8080';
    if (rec === 'CONDITIONAL') return '#ffc060';
    return 'var(--text)';
}
