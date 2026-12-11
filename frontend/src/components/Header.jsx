import React from 'react';
import { BookOpen, RefreshCw, ExternalLink, HardDrive, FileText } from 'lucide-react';
import { getApiBaseUrl } from '../api/client';

export default function Header({
  backendStatus,
  backendInfo,
  onRefreshHealth,
  paperCount,
  isRefreshing,
}) {
  const apiBaseUrl = getApiBaseUrl();

  const getStatusBadge = () => {
    if (backendStatus === 'online') {
      return (
        <span className="badge badge-online" title={`FastAPI operational at ${apiBaseUrl}`}>
          <span className="pulse-dot online"></span>
          Backend Online ({backendInfo?.version || 'v0.1.0'})
        </span>
      );
    }
    if (backendStatus === 'checking') {
      return (
        <span className="badge badge-checking">
          <span className="pulse-dot checking"></span>
          Connecting to API...
        </span>
      );
    }
    return (
      <span className="badge badge-offline" title={`Cannot reach ${apiBaseUrl}`}>
        <span className="pulse-dot offline"></span>
        Backend Offline
      </span>
    );
  };

  return (
    <header
      style={{
        borderBottom: '1px solid var(--border-subtle)',
        background: 'rgba(11, 15, 25, 0.85)',
        backdropFilter: 'blur(16px)',
        position: 'sticky',
        top: 0,
        zIndex: 100,
        padding: '0.875rem 2rem',
      }}
    >
      <div
        style={{
          maxWidth: '1440px',
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        {/* Brand & Stage */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem' }}>
          <div
            style={{
              width: '42px',
              height: '42px',
              borderRadius: 'var(--radius-md)',
              background: 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 4px 14px rgba(99, 102, 241, 0.4)',
            }}
          >
            <BookOpen size={22} color="#ffffff" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <h1 style={{ fontSize: '1.25rem', fontWeight: 800, letterSpacing: '-0.02em', margin: 0 }}>
                ResearchMate <span className="gradient-text">AI</span>
              </h1>
              <span className="badge badge-accent">Stage 1</span>
            </div>
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', margin: 0 }}>
              Scientific Paper Assistant & Knowledge Ingestion
            </p>
          </div>
        </div>

        {/* Status & Actions */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          {/* Quick Metrics */}
          <div className="badge badge-subtle" title="Active papers in local session">
            <FileText size={14} style={{ color: 'var(--accent-secondary)' }} />
            <span>{paperCount} {paperCount === 1 ? 'Paper' : 'Papers'}</span>
          </div>

          <div className="badge badge-subtle" title="Maximum upload size allowed">
            <HardDrive size={14} style={{ color: 'var(--info)' }} />
            <span>Limit: {backendInfo?.max_upload_size_mb || 15} MB</span>
          </div>

          {/* Backend Health Badge */}
          {getStatusBadge()}

          {/* Ping Recheck Button */}
          <button
            className="btn btn-secondary"
            onClick={onRefreshHealth}
            disabled={isRefreshing}
            title="Refresh backend status"
            style={{ padding: '0.4rem 0.65rem', fontSize: '0.8125rem' }}
          >
            <RefreshCw size={14} className={isRefreshing ? 'spin' : ''} />
            <span>Ping</span>
          </button>

          {/* Swagger Docs Link */}
          {backendStatus === 'online' && (
            <a
              href={`${apiBaseUrl}/docs`}
              target="_blank"
              rel="noreferrer"
              className="btn btn-ghost"
              style={{ padding: '0.4rem 0.75rem', fontSize: '0.8125rem', gap: '0.375rem' }}
              title="Open FastAPI Swagger Interactive Docs"
            >
              <span>API Docs</span>
              <ExternalLink size={13} />
            </a>
          )}
        </div>
      </div>
    </header>
  );
}
