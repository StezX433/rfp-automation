// src/components/AgentPipeline.jsx
// Animated visual pipeline showing all 6 agents and their current status

const AGENTS = [
    { key: 'Orchestrator', icon: '🎯', label: 'Orchestrator' },
    { key: 'DrafterAgent', icon: '✍️', label: 'Drafter' },
    { key: 'LawyerAgent', icon: '⚖️', label: 'Lawyer' },
    { key: 'QueryAgent', icon: '🔍', label: 'Query' },
    { key: 'CorrigendumAgent', icon: '📋', label: 'Corrigendum' },
    { key: 'AnalystAgent', icon: '📊', label: 'Analyst' },
];

export default function AgentPipeline({ agentStatuses = {}, category = null }) {
    // Determine which agents are in the active path based on category
    const activePath = getActivePath(category);

    return (
        <div className="pipeline-container">
            <div className="pipeline-label">🤖 Agent Collaboration Pipeline</div>
            <div className="pipeline-track">
                {AGENTS.map((agent, idx) => {
                    const status = agentStatuses[agent.key] || 'idle';
                    const inPath = !category || activePath.includes(agent.key);
                    const effectiveStatus = inPath ? status : 'idle';

                    return (
                        <div key={agent.key} style={{ display: 'flex', alignItems: 'center' }}>
                            <div className={`pipeline-agent ${effectiveStatus}`} style={{ opacity: inPath ? 1 : 0.3 }}>
                                <div className={`agent-node ${effectiveStatus}`}>
                                    <span>{agent.icon}</span>
                                    {effectiveStatus === 'done' && (
                                        <span style={{
                                            position: 'absolute', top: -4, right: -4,
                                            background: '#1a7a44', borderRadius: '50%',
                                            fontSize: 11, width: 16, height: 16,
                                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                                            color: 'white', fontWeight: 700,
                                        }}>✓</span>
                                    )}
                                </div>
                                <span className="agent-node-label">{agent.label}</span>
                            </div>
                            {idx < AGENTS.length - 1 && (
                                <div className={`pipeline-arrow ${effectiveStatus === 'done' ? 'active' : ''}`} />
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

function getActivePath(category) {
    switch (category) {
        case 'DRAFT': return ['Orchestrator', 'DrafterAgent', 'LawyerAgent', 'AnalystAgent'];
        case 'COMPLIANCE': return ['Orchestrator', 'LawyerAgent', 'AnalystAgent'];
        case 'QUERY': return ['Orchestrator', 'QueryAgent', 'AnalystAgent'];
        case 'CORRIGENDUM': return ['Orchestrator', 'CorrigendumAgent', 'AnalystAgent'];
        default: return ['Orchestrator', 'DrafterAgent', 'LawyerAgent', 'QueryAgent', 'CorrigendumAgent', 'AnalystAgent'];
    }
}
