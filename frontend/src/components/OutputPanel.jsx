// src/components/OutputPanel.jsx
// Renders the agent final output with Markdown support

import ReactMarkdown from 'react-markdown';

export default function OutputPanel({ result }) {
    if (!result) return null;

    const text = result.final_output || result.draft_content || '';
    if (!text) return null;

    return (
        <div>
            <div style={{ marginBottom: 12, display: 'flex', alignItems: 'center', gap: 10 }}>
                <span style={{ fontWeight: 700, color: 'var(--text-bright)', fontSize: 13 }}>
                    📄 Agent Output
                </span>
                {result.category && (
                    <span className="badge badge-draft">{result.category}</span>
                )}
                {result.rag_docs_retrieved > 0 && (
                    <span className="tag">📚 {result.rag_docs_retrieved} RAG docs</span>
                )}
            </div>
            <div className="output-panel">
                <ReactMarkdown>{text}</ReactMarkdown>
            </div>

            {/* Expandable details */}
            {result.audit_report && (
                <Expander title="⚖️ Compliance Audit Report">
                    <div className="output-panel" style={{ maxHeight: 220 }}>
                        <ReactMarkdown>{result.audit_report}</ReactMarkdown>
                    </div>
                </Expander>
            )}
            {result.draft_content && result.final_output !== result.draft_content && (
                <Expander title="✍️ Raw Draft Content">
                    <div className="output-panel" style={{ maxHeight: 220 }}>
                        <ReactMarkdown>{result.draft_content}</ReactMarkdown>
                    </div>
                </Expander>
            )}
            {result.history?.length > 0 && (
                <Expander title="🔄 Decision History">
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                        {result.history.map((h, i) => (
                            <div key={i} style={{ fontSize: 11.5, color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', paddingLeft: 8, borderLeft: '2px solid var(--border)' }}>
                                {h}
                            </div>
                        ))}
                    </div>
                </Expander>
            )}
        </div>
    );
}

function Expander({ title, children }) {
    const [open, setOpen] = React.useState(false);
    return (
        <div className="expander">
            <div className="expander-header" onClick={() => setOpen(o => !o)}>
                <span>{title}</span>
                <span style={{ color: 'var(--text-dim)', fontSize: 12 }}>{open ? '▲' : '▼'}</span>
            </div>
            {open && <div className="expander-body">{children}</div>}
        </div>
    );
}

import React from 'react';
