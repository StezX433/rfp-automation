// src/components/ActivityStream.jsx
// Real-time scrolling agent event log (SSE-fed)

import { useEffect, useRef } from 'react';

export default function ActivityStream({ events = [], loading = false }) {
    const bottomRef = useRef(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [events]);

    const fmtTime = (iso) => {
        if (!iso) return '';
        try {
            return new Date(iso).toLocaleTimeString('en-IN', { hour12: false });
        } catch { return iso.slice(11, 19); }
    };

    return (
        <div className="activity-stream">
            {events.length === 0 && !loading && (
                <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>
                    — Waiting for agent activity —
                </span>
            )}
            {loading && events.length === 0 && (
                <span style={{ color: 'var(--gold)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>
                    ⏳ Connecting to agent stream…
                </span>
            )}
            {events.map((evt, i) => (
                <div key={i} className={`stream-event ${evt.status}`}>
                    <span className="evt-time">{fmtTime(evt.timestamp)}</span>
                    <span className="evt-agent">[{evt.agent || 'System'}]</span>
                    <span className="evt-msg">{evt.message || evt.status}</span>
                </div>
            ))}
            <div ref={bottomRef} />
        </div>
    );
}
