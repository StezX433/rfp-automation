// src/App.jsx
// Main application shell

import { useState } from 'react';
import Sidebar from './components/Sidebar';
import WorkspaceTab from './tabs/WorkspaceTab';
import AuditTrailTab from './tabs/AuditTrailTab';
import SessionOverviewTab from './tabs/SessionOverviewTab';

function genSessionId() {
    return Math.random().toString(36).substring(2, 10).toUpperCase();
}

export default function App() {
    const [sessionId, setSessionId] = useState(() => genSessionId());
    const [officerName, setOfficerName] = useState('OFFICER');
    const [activeTab, setActiveTab] = useState('workspace');

    const handleNewSession = () => {
        setSessionId(genSessionId());
        setActiveTab('workspace');
    };

    return (
        <div className="app-shell">
            <Sidebar
                sessionId={sessionId}
                officerName={officerName}
                onOfficerChange={setOfficerName}
                onNewSession={handleNewSession}
                activeTab={activeTab}
                onTabChange={setActiveTab}
            />

            <div className="main-content">
                {/* Top tab bar */}
                <div className="top-bar">
                    <button
                        className={`tab-btn${activeTab === 'workspace' ? ' active' : ''}`}
                        onClick={() => setActiveTab('workspace')}
                    >
                        📝 RFP Workspace
                    </button>
                    <button
                        className={`tab-btn${activeTab === 'audit' ? ' active' : ''}`}
                        onClick={() => setActiveTab('audit')}
                    >
                        🔍 Audit Trail
                    </button>
                    <button
                        className={`tab-btn${activeTab === 'sessions' ? ' active' : ''}`}
                        onClick={() => setActiveTab('sessions')}
                    >
                        📊 Session Overview
                    </button>

                    {/* Right-aligned session info */}
                    <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 12 }}>
                        <span style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                            🏛️ Indian Bank Multi-Agent RFP System
                        </span>
                        <span className="session-badge" style={{ fontSize: 9 }}>
                            {sessionId}
                        </span>
                    </div>
                </div>

                {/* Tab content */}
                <div className="tab-content">
                    {activeTab === 'workspace' && (
                        <WorkspaceTab
                            sessionId={sessionId}
                            officerName={officerName}
                        />
                    )}
                    {activeTab === 'audit' && (
                        <AuditTrailTab sessionId={sessionId} />
                    )}
                    {activeTab === 'sessions' && (
                        <SessionOverviewTab />
                    )}
                </div>
            </div>
        </div>
    );
}
