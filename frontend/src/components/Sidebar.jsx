// src/components/Sidebar.jsx
// Left sidebar: logo, session badge, nav, officer input, knowledge base upload

import { useState } from 'react';
import { updateKnowledgeBase } from '../services/api';

export default function Sidebar({ sessionId, officerName, onOfficerChange, onNewSession, activeTab, onTabChange }) {
    const [kbFile, setKbFile] = useState(null);
    const [kbLoading, setKbLoading] = useState(false);
    const [kbMsg, setKbMsg] = useState('');

    const handleKbUpdate = async () => {
        setKbLoading(true);
        setKbMsg('');
        try {
            await updateKnowledgeBase(sessionId, kbFile || null);
            setKbMsg('✅ Knowledge base updated!');
            setKbFile(null);
        } catch (e) {
            setKbMsg(`❌ ${e.message}`);
        } finally {
            setKbLoading(false);
        }
    };

    const navItems = [
        { key: 'workspace', label: 'RFP Workspace', icon: '📝' },
        { key: 'audit', label: 'Audit Trail', icon: '🔍' },
        { key: 'sessions', label: 'Session Overview', icon: '📊' },
    ];

    return (
        <div className="sidebar">
            {/* Logo */}
            <div className="sidebar-logo">
                <div className="sidebar-logo-emblem">
                    <div className="logo-icon">🏛️</div>
                    <div className="logo-text">
                        <h1>Indian Bank</h1>
                        <p>AI RFP System</p>
                    </div>
                </div>
                <div className="session-badge">
                    <span>SESSION</span>
                    <span>{sessionId}</span>
                </div>
            </div>

            {/* Nav */}
            <nav className="sidebar-nav">
                <div className="nav-section-label">Navigation</div>
                {navItems.map(item => (
                    <div
                        key={item.key}
                        className={`nav-item ${activeTab === item.key ? 'active' : ''}`}
                        onClick={() => onTabChange(item.key)}
                    >
                        <span className="nav-icon">{item.icon}</span>
                        <span>{item.label}</span>
                    </div>
                ))}

                <div className="nav-section-label" style={{ marginTop: 8 }}>Knowledge Base</div>

                <div style={{ padding: '6px 16px' }}>
                    <div
                        className="upload-zone"
                        onClick={() => document.getElementById('kb-file-input').click()}
                    >
                        <div className="upload-zone-icon">📁</div>
                        <div className="upload-zone-text">
                            {kbFile ? kbFile.name : 'Upload RBI Circular / RFP PDF'}
                        </div>
                        <input
                            id="kb-file-input"
                            type="file"
                            accept=".pdf"
                            style={{ display: 'none' }}
                            onChange={e => { setKbFile(e.target.files[0]); setKbMsg(''); }}
                        />
                    </div>

                    <button
                        className="btn btn-ghost btn-sm"
                        style={{ width: '100%', justifyContent: 'center' }}
                        onClick={handleKbUpdate}
                        disabled={kbLoading}
                    >
                        {kbLoading ? <span className="spinner" style={{ width: 12, height: 12 }} /> : '🔄'}
                        {kbFile ? ' Ingest & Update' : ' Re-index Knowledge Base'}
                    </button>

                    {kbMsg && (
                        <div style={{ fontSize: 11, color: kbMsg.startsWith('✅') ? '#60d890' : '#ff8080', marginTop: 6, textAlign: 'center' }}>
                            {kbMsg}
                        </div>
                    )}
                </div>
            </nav>

            {/* Bottom: officer + new session */}
            <div className="sidebar-bottom">
                <div className="officer-field">
                    <label>👤 Officer Name / ID</label>
                    <input
                        value={officerName}
                        onChange={e => onOfficerChange(e.target.value)}
                        placeholder="e.g. DGM_IT_KUMAR"
                    />
                </div>

                <button className="btn btn-ghost btn-sm" style={{ width: '100%', justifyContent: 'center' }} onClick={onNewSession}>
                    🆕 New Session
                </button>

                <div style={{ marginTop: 10, fontSize: 10, color: 'var(--text-dim)', textAlign: 'center', lineHeight: 1.6 }}>
                    Powered by LangGraph + Ollama<br />
                    Air-gapped · RBI IT Governance
                </div>
            </div>
        </div>
    );
}
