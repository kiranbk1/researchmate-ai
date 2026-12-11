import React, { useState } from 'react';
import {
  MessageSquare,
  Sparkles,
  Send,
  Quote,
  Cpu,
  Bot,
  User,
  AlertCircle,
  CheckCircle2,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  Database,
  RefreshCw,
} from 'lucide-react';
import { chatWithPaper } from '../api/client';

export default function ChatInterface({
  selectedPaper,
  papers = [],
  indexStatusMap = {},
  onIndexPaper,
}) {
  const [inputQuestion, setInputQuestion] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [expandedCitationId, setExpandedCitationId] = useState(null);

  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      sender: 'assistant',
      text: "Welcome to ResearchMate AI! Select a research paper from the library to ask factual questions grounded directly in the document's contents. Answers include verifiable page numbers and supporting excerpts.",
      citations: [],
      timestamp: 'System Ready',
    },
  ]);

  const samplePrompts = [
    'What is the core methodology proposed in this paper?',
    'What datasets and benchmarks were evaluated?',
    'Summarize the primary contributions and findings.',
    'Are there any stated limitations or future research directions?',
  ];

  const currentPaperStatus = selectedPaper ? indexStatusMap[selectedPaper.id] : null;
  const isCurrentIndexed = currentPaperStatus?.isIndexed;
  const isCurrentIndexing = currentPaperStatus?.isIndexing;

  const handleSendMessage = async (textToSend) => {
    const query = (textToSend || inputQuestion).trim();
    if (!query || isLoading) return;

    if (!selectedPaper) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          sender: 'user',
          text: query,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
        {
          id: (Date.now() + 1).toString(),
          sender: 'assistant',
          text: "Please select a research paper from the library first to ask grounded questions.",
          citations: [],
          isError: true,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
      setInputQuestion('');
      return;
    }

    if (!isCurrentIndexed) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          sender: 'user',
          text: query,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
        {
          id: (Date.now() + 1).toString(),
          sender: 'assistant',
          text: `Paper "${selectedPaper.title || selectedPaper.original_name}" has not been indexed into vector storage yet. Please click the "Index Paper" button above or in the library to enable question-answering.`,
          citations: [],
          needsIndex: true,
          paperId: selectedPaper.id,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
      setInputQuestion('');
      return;
    }

    // Add user query message
    const userMsg = {
      id: Date.now().toString(),
      sender: 'user',
      text: query,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputQuestion('');
    setIsLoading(true);

    try {
      const response = await chatWithPaper(selectedPaper.id, query);

      const assistantMsg = {
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        text: response.answer,
        citations: response.citations || [],
        hasSufficientEvidence: response.has_sufficient_evidence,
        evidenceStatus: response.evidence_status || (response.has_sufficient_evidence ? 'supported' : 'insufficient_evidence'),
        confidence: response.confidence || 'high',
        modelUsed: response.model_used,
        retrievalLatencyMs: response.retrieval_latency_ms,
        generationLatencyMs: response.generation_latency_ms,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const errorMsg = {
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        text: err.message || "Failed to generate answer. Ensure Ollama is running and paper is indexed.",
        citations: [],
        isError: true,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const toggleCitation = (citationKey) => {
    setExpandedCitationId((prev) => (prev === citationKey ? null : citationKey));
  };

  return (
    <div
      className="glass-panel"
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: 'calc(100vh - 130px)',
        minHeight: '600px',
      }}
    >
      {/* Chat Header */}
      <div
        style={{
          padding: '1rem 1.5rem',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: 'rgba(15, 23, 42, 0.4)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: '36px',
              height: '36px',
              borderRadius: 'var(--radius-sm)',
              background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.2) 0%, rgba(139, 92, 246, 0.2) 100%)',
              color: 'var(--accent-primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <MessageSquare size={18} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <h2 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>
                Research Q&A Assistant
              </h2>
              <span className="badge badge-accent">RAG Engine</span>
            </div>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: 0 }}>
              {selectedPaper ? (
                <span>
                  Active Context: <strong style={{ color: '#ffffff' }}>{selectedPaper.title || selectedPaper.original_name}</strong> ({selectedPaper.page_count} pages)
                </span>
              ) : papers.length > 0 ? (
                'Select a paper from the library to focus research queries'
              ) : (
                'Upload a paper to begin conversational analysis'
              )}
            </p>
          </div>
        </div>

        {/* Ollama Model Indicator */}
        <div className="badge badge-subtle" title="Active LLM model">
          <Cpu size={13} style={{ color: 'var(--accent-secondary)' }} />
          <span>Ollama (qwen2.5:3b)</span>
        </div>
      </div>

      {/* Index Status Warning / Readiness Banner */}
      {selectedPaper && (
        <div
          style={{
            padding: '0.625rem 1.25rem',
            background: isCurrentIndexed
              ? 'rgba(16, 185, 129, 0.08)'
              : 'rgba(245, 158, 11, 0.08)',
            borderBottom: isCurrentIndexed
              ? '1px solid rgba(16, 185, 129, 0.2)'
              : '1px solid rgba(245, 158, 11, 0.2)',
            fontSize: '0.75rem',
            color: isCurrentIndexed ? '#a7f3d0' : '#fde68a',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            {isCurrentIndexed ? (
              <>
                <Database size={14} style={{ color: '#10b981' }} />
                <span>
                  <strong>Index Ready:</strong> {currentPaperStatus?.chunkCount || 0} chunks indexed in FAISS with Sentence Transformers embeddings.
                </span>
              </>
            ) : isCurrentIndexing ? (
              <>
                <RefreshCw size={14} className="spin" style={{ color: '#f59e0b' }} />
                <span>Indexing paper text and generating vector embeddings...</span>
              </>
            ) : (
              <>
                <AlertCircle size={14} style={{ color: '#f59e0b' }} />
                <span>This paper is not indexed yet. Index it to enable grounded retrieval.</span>
              </>
            )}
          </div>

          {!isCurrentIndexed && !isCurrentIndexing && onIndexPaper && (
            <button
              onClick={() => onIndexPaper(selectedPaper.id)}
              className="btn btn-secondary"
              style={{
                fontSize: '0.6875rem',
                padding: '0.2rem 0.6rem',
                borderRadius: 'var(--radius-full)',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.25rem',
                borderColor: '#f59e0b',
                color: '#fde68a',
              }}
            >
              <Sparkles size={11} />
              Index Paper Now
            </button>
          )}
        </div>
      )}

      {/* Messages Feed */}
      <div
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '1.25rem 1.5rem',
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
        }}
      >
        {messages.map((msg) => {
          const isUser = msg.sender === 'user';

          return (
            <div
              key={msg.id}
              className="animate-fade-in"
              style={{
                display: 'flex',
                gap: '0.75rem',
                alignItems: 'flex-start',
                flexDirection: isUser ? 'row-reverse' : 'row',
              }}
            >
              {/* Avatar */}
              <div
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: '50%',
                  background: isUser ? 'var(--accent-primary)' : 'rgba(139, 92, 246, 0.2)',
                  color: isUser ? '#ffffff' : 'var(--accent-secondary)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                {isUser ? <User size={16} /> : <Bot size={16} />}
              </div>

              {/* Message Bubble */}
              <div
                style={{
                  maxWidth: '82%',
                  background: isUser
                    ? 'var(--accent-primary)'
                    : msg.isError
                    ? 'rgba(239, 68, 68, 0.15)'
                    : 'rgba(15, 23, 42, 0.8)',
                  color: '#ffffff',
                  padding: '0.875rem 1.125rem',
                  borderRadius: 'var(--radius-md)',
                  border: isUser
                    ? 'none'
                    : msg.isError
                    ? '1px solid rgba(239, 68, 68, 0.3)'
                    : '1px solid var(--border-subtle)',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                <div style={{ fontSize: '0.875rem', lineHeight: 1.6, whiteSpace: 'pre-wrap' }}>
                  {msg.text}
                </div>

                {/* Grounding & Evidence Sufficiency Status Banner */}
                {!isUser && msg.evidenceStatus && (
                  <div style={{ marginTop: '0.625rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {msg.evidenceStatus === 'supported' && (
                      <span
                        style={{
                          fontSize: '0.6875rem',
                          fontWeight: 600,
                          padding: '0.2rem 0.5rem',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(16, 185, 129, 0.15)',
                          border: '1px solid rgba(16, 185, 129, 0.3)',
                          color: '#34d399',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.3rem',
                        }}
                      >
                        <ShieldCheck size={12} /> Supported by Document Evidence
                      </span>
                    )}

                    {msg.evidenceStatus === 'partially_supported' && (
                      <span
                        style={{
                          fontSize: '0.6875rem',
                          fontWeight: 600,
                          padding: '0.2rem 0.5rem',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(245, 158, 11, 0.15)',
                          border: '1px solid rgba(245, 158, 11, 0.3)',
                          color: '#fbbf24',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.3rem',
                        }}
                      >
                        <AlertCircle size={12} /> Partially Supported / Limited Context
                      </span>
                    )}

                    {msg.evidenceStatus === 'insufficient_evidence' && (
                      <span
                        style={{
                          fontSize: '0.6875rem',
                          fontWeight: 600,
                          padding: '0.2rem 0.5rem',
                          borderRadius: 'var(--radius-sm)',
                          background: 'rgba(239, 68, 68, 0.15)',
                          border: '1px solid rgba(239, 68, 68, 0.3)',
                          color: '#f87171',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.3rem',
                        }}
                      >
                        <AlertCircle size={12} /> Insufficient Evidence in Paper
                      </span>
                    )}

                    {msg.confidence && msg.confidence !== 'none' && (
                      <span
                        style={{
                          fontSize: '0.6875rem',
                          color: 'var(--text-muted)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                        }}
                      >
                        Confidence: <strong style={{ color: msg.confidence === 'high' ? '#34d399' : '#fbbf24' }}>{msg.confidence.toUpperCase()}</strong>
                      </span>
                    )}

                    {msg.retrievalLatencyMs && (
                      <span style={{ fontSize: '0.625rem', color: 'var(--text-muted)', opacity: 0.8 }}>
                        ({msg.retrievalLatencyMs}ms retrieval)
                      </span>
                    )}
                  </div>
                )}

                {/* Index Button Helper in Error Message */}
                {msg.needsIndex && onIndexPaper && (
                  <div style={{ marginTop: '0.75rem' }}>
                    <button
                      onClick={() => onIndexPaper(msg.paperId)}
                      className="btn btn-primary"
                      style={{ fontSize: '0.75rem', padding: '0.35rem 0.75rem' }}
                    >
                      <Sparkles size={13} />
                      Index This Paper
                    </button>
                  </div>
                )}

                {/* Verifiable Page Citations */}
                {msg.citations && msg.citations.length > 0 && (
                  <div
                    style={{
                      marginTop: '0.75rem',
                      paddingTop: '0.625rem',
                      borderTop: '1px solid rgba(255, 255, 255, 0.1)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.5rem',
                    }}
                  >
                    <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                      <Quote size={12} /> Verifiable Grounded Citations:
                    </div>

                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                      {msg.citations.map((cite, idx) => {
                        const citationKey = `${msg.id}_cite_${idx}`;
                        const isExpanded = expandedCitationId === citationKey;

                        return (
                          <div key={idx} style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
                            <button
                              onClick={() => toggleCitation(citationKey)}
                              className="badge badge-accent"
                              style={{
                                fontSize: '0.75rem',
                                padding: '0.25rem 0.6rem',
                                cursor: 'pointer',
                                background: isExpanded ? 'rgba(99, 102, 241, 0.35)' : 'rgba(99, 102, 241, 0.18)',
                                border: '1px solid rgba(99, 102, 241, 0.4)',
                                color: '#ffffff',
                                display: 'inline-flex',
                                alignItems: 'center',
                                justifyContent: 'space-between',
                                width: 'fit-content',
                                gap: '0.5rem',
                              }}
                              title="Click to inspect source passage excerpt"
                            >
                              <span>
                                Page {cite.page_number} {' · '}
                                <span style={{ opacity: 0.85, fontSize: '0.6875rem', color: '#a5b4fc' }}>
                                  {cite.relevance_label || 'High Relevance'}
                                </span>
                                {cite.section_heading && (
                                  <span style={{ opacity: 0.65, fontSize: '0.6875rem', marginLeft: '0.35rem' }}>
                                    ({cite.section_heading.slice(0, 25)}{cite.section_heading.length > 25 ? '...' : ''})
                                  </span>
                                )}
                              </span>
                              {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                            </button>

                            {/* Expandable Supporting Excerpt */}
                            {isExpanded && (
                              <div
                                style={{
                                  marginTop: '0.35rem',
                                  padding: '0.6rem 0.75rem',
                                  background: 'rgba(11, 15, 25, 0.7)',
                                  borderRadius: 'var(--radius-sm)',
                                  border: '1px solid var(--border-medium)',
                                  fontSize: '0.75rem',
                                  color: 'var(--text-secondary)',
                                  lineHeight: 1.5,
                                  fontStyle: 'italic',
                                }}
                              >
                                "{cite.excerpt}"
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div
                  style={{
                    fontSize: '0.6875rem',
                    color: isUser ? 'rgba(255, 255, 255, 0.7)' : 'var(--text-muted)',
                    marginTop: '0.375rem',
                    textAlign: isUser ? 'right' : 'left',
                  }}
                >
                  {msg.timestamp}
                </div>
              </div>
            </div>
          );
        })}

        {/* Loading Bubble */}
        {isLoading && (
          <div
            className="animate-fade-in"
            style={{
              display: 'flex',
              gap: '0.75rem',
              alignItems: 'flex-start',
            }}
          >
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: '50%',
                background: 'rgba(139, 92, 246, 0.2)',
                color: 'var(--accent-secondary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Bot size={16} />
            </div>
            <div
              style={{
                background: 'rgba(15, 23, 42, 0.8)',
                padding: '0.875rem 1.125rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border-subtle)',
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                fontSize: '0.8125rem',
                color: 'var(--text-muted)',
              }}
            >
              <RefreshCw size={14} className="spin" style={{ color: 'var(--accent-primary)' }} />
              <span>Retrieving passages & synthesizing grounded answer with Ollama...</span>
            </div>
          </div>
        )}
      </div>

      {/* Suggested Questions */}
      <div
        style={{
          padding: '0.75rem 1.5rem',
          borderTop: '1px solid var(--border-subtle)',
          background: 'rgba(15, 23, 42, 0.3)',
        }}
      >
        <div style={{ fontSize: '0.6875rem', color: 'var(--text-muted)', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
          <Sparkles size={12} /> Suggested Research Queries:
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', overflowX: 'auto', paddingBottom: '0.25rem' }}>
          {samplePrompts.map((prompt, idx) => (
            <button
              key={idx}
              onClick={() => handleSendMessage(prompt)}
              disabled={isLoading}
              className="btn btn-secondary"
              style={{
                fontSize: '0.75rem',
                padding: '0.35rem 0.75rem',
                borderRadius: 'var(--radius-full)',
                whiteSpace: 'nowrap',
                fontWeight: 500,
              }}
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Input Box */}
      <div
        style={{
          padding: '1rem 1.5rem',
          borderTop: '1px solid var(--border-subtle)',
          background: 'rgba(11, 15, 25, 0.6)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.75rem',
            background: 'rgba(15, 23, 42, 0.8)',
            border: '1px solid var(--border-medium)',
            borderRadius: 'var(--radius-md)',
            padding: '0.5rem 0.75rem',
            transition: 'border-color var(--transition-fast)',
          }}
        >
          <input
            type="text"
            value={inputQuestion}
            onChange={(e) => setInputQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            placeholder={
              selectedPaper
                ? `Ask a question about "${selectedPaper.title || selectedPaper.original_name}"...`
                : "Ask any research question (or select a paper above)..."
            }
            style={{
              flex: 1,
              background: 'transparent',
              border: 'none',
              outline: 'none',
              color: 'var(--text-primary)',
              fontSize: '0.875rem',
              fontFamily: 'inherit',
            }}
          />

          <button
            onClick={() => handleSendMessage()}
            disabled={!inputQuestion.trim() || isLoading}
            className="btn btn-primary"
            style={{
              padding: '0.5rem 0.875rem',
              fontSize: '0.8125rem',
            }}
            title="Send query"
          >
            <span>Ask</span>
            <Send size={14} />
          </button>
        </div>
      </div>
    </div>
  );
}
