// src/components/ApprovalGate.jsx
// Human-in-the-loop approval/rejection panel

import { useState } from 'react';
import { approveRFP, getPdfUrl } from '../services/api';

export default function ApprovalGate({ result, sessionId, officerName, onDone }) {
    const [remarks, setRemarks] = useState('');
    const [loading, setLoading] = useState(false);
    const [pdfFile, setPdfFile] = useState(null);
    const [error, setError] = useState('');

    if (!result) return null;

    const approval = result.approval_recommendation || '—';
    const content = result.draft_content || result.final_output || '';

    const submit = async (decision) => {
        setLoading(true);
        setError('');
        try {
            const res = await approveRFP({
                session_id: sessionId,
                decision,
                officer_name: officerName,
                remarks,
                ai_recommendation: approval,
                content,
                rfp_title: result.rfp_title || 'Indian Bank RFP',
                category: result.category || 'DRAFT',
            });
            if (decision === 'APPROVED' && res.pdf_filename) {
                setPdfFile(res.pdf_filename);
            }
            onDone?.(decision);
        } catch (e) {
            setError(e.message);
        } finally {
            setLoading(false);
        }
    };

    const recClass = { YES: 'yes', NO: 'no', CONDITIONAL: 'conditional' }[approval] || 'no';
    const recIcon = { YES: '✅', NO: '❌', CONDITIONAL: '⚠️' }[approval] || '⚪';
    const recText = {
        YES: 'AI Recommends APPROVAL — document is ready for publication.',
        NO: 'AI Recommends REJECTION — document requires revision.',
        CONDITIONAL: 'AI Recommends CONDITIONAL approval — review conditions before signing.',
    }[approval] || `AI Recommendation: ${approval}`;

    return (
        <div className="approval-gate">
            <div className="approval-gate-header">
                <span style={{ fontSize: 22 }}>🛠️</span>
                <h3>Human Approval Gate</h3>
                <span className={`badge ${recClass === 'yes' ? 'badge-pass' : recClass === 'no' ? 'badge-fail' : 'badge-warn'}`}>
                    {approval}
                </span>
            </div>

            <div className={`rec-banner ${recClass}`}>
                <span>{recIcon}</span>
                <span>{recText}</span>
            </div>

            <div className="input-group">
                <label>Officer Remarks (recorded in audit trail)</label>
                <textarea
                    className="input-field"
                    value={remarks}
                    onChange={e => setRemarks(e.target.value)}
                    placeholder="Enter your decision remarks, conditions, or notes…"
                    rows={3}
                />
            </div>

            {error && (
                <div className="rec-banner no" style={{ marginBottom: 12 }}>⚠️ {error}</div>
            )}

            {pdfFile ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <div className="rec-banner yes">
                        ✅ Document approved by {officerName}. PDF ready for download.
                    </div>
                    <a
                        href={getPdfUrl(pdfFile)}
                        target="_blank"
                        rel="noreferrer"
                        className="btn btn-gold"
                        style={{ textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: 7 }}
                    >
                        📥 Download Approved RFP PDF
                    </a>
                </div>
            ) : (
                <div className="approval-actions">
                    <button
                        className="btn btn-gold"
                        onClick={() => submit('APPROVED')}
                        disabled={loading}
                    >
                        {loading ? <span className="spinner" /> : '✅'} Approve &amp; Generate PDF
                    </button>
                    <button
                        className="btn btn-danger"
                        onClick={() => submit('REJECTED')}
                        disabled={loading}
                    >
                        {loading ? <span className="spinner" /> : '❌'} Reject &amp; Return for Revision
                    </button>
                </div>
            )}
        </div>
    );
}
