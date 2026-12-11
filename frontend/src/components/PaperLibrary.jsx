import React from 'react';
import {
  Library,
  FileText,
  Trash2,
  CheckCircle,
  Clock,
  Layers,
  HardDrive,
  RefreshCw,
  FolderOpen,
  Database,
  Sparkles,
} from 'lucide-react';

export default function PaperLibrary({
  papers = [],
  selectedPaper,
  onSelectPaper,
  onDeletePaper,
  isLoading,
  onRefresh,
  indexStatusMap = {},
  onIndexPaper,
}) {
  const formatDate = (isoString) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return 'Recently';
    }
  };

  return (
    <div className="glass-panel" style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '1rem',
          paddingBottom: '0.75rem',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div
            style={{
              width: '32px',
              height: '32px',
              borderRadius: 'var(--radius-sm)',
              background: 'rgba(139, 92, 246, 0.15)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--accent-secondary)',
            }}
          >
            <Library size={18} />
          </div>
          <div>
            <h2 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>
              Paper Library
            </h2>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span className="badge badge-accent">
            {papers.length} {papers.length === 1 ? 'Paper' : 'Papers'}
          </span>
          <button
            onClick={onRefresh}
            className="btn btn-ghost"
            style={{ padding: '0.35rem', color: 'var(--text-muted)' }}
            title="Refresh library"
            disabled={isLoading}
          >
            <RefreshCw size={14} className={isLoading ? 'spin' : ''} />
          </button>
        </div>
      </div>

      {/* Loading State */}
      {isLoading && papers.length === 0 && (
        <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          <RefreshCw size={28} className="spin" style={{ margin: '0 auto 0.75rem', color: 'var(--accent-primary)' }} />
          <p style={{ fontSize: '0.875rem' }}>Loading paper collection...</p>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && papers.length === 0 && (
        <div
          style={{
            padding: '2.5rem 1.5rem',
            textAlign: 'center',
            background: 'rgba(15, 23, 42, 0.3)',
            borderRadius: 'var(--radius-md)',
            border: '1px dashed var(--border-subtle)',
          }}
        >
          <div
            style={{
              width: '52px',
              height: '52px',
              borderRadius: '50%',
              background: 'rgba(255, 255, 255, 0.04)',
              color: 'var(--text-muted)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 1rem',
            }}
          >
            <FolderOpen size={26} />
          </div>
          <h3 style={{ fontSize: '0.9375rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.375rem' }}>
            No research papers uploaded yet
          </h3>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', maxWidth: '280px', margin: '0 auto' }}>
            Drag and drop a PDF file above to inspect its metadata, extract page counts, and start querying.
          </p>
        </div>
      )}

      {/* Papers List */}
      {papers.length > 0 && (
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '0.75rem',
            maxHeight: '440px',
            overflowY: 'auto',
            paddingRight: '0.25rem',
          }}
        >
          {papers.map((paper) => {
            const isSelected = selectedPaper?.id === paper.id;
            const status = indexStatusMap[paper.id];
            const isIndexing = status?.isIndexing;
            const isIndexed = status?.isIndexed;

            return (
              <div
                key={paper.id}
                onClick={() => onSelectPaper(paper)}
                style={{
                  padding: '0.875rem 1rem',
                  borderRadius: 'var(--radius-md)',
                  background: isSelected
                    ? 'rgba(99, 102, 241, 0.12)'
                    : 'rgba(15, 23, 42, 0.6)',
                  border: `1px solid ${
                    isSelected ? 'var(--accent-primary)' : 'var(--border-subtle)'
                  }`,
                  cursor: 'pointer',
                  transition: 'all var(--transition-fast)',
                  position: 'relative',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.75rem' }}>
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem', flex: 1, minWidth: 0 }}>
                    <div
                      style={{
                        width: '34px',
                        height: '34px',
                        borderRadius: 'var(--radius-sm)',
                        background: isSelected
                          ? 'var(--accent-primary)'
                          : 'rgba(255, 255, 255, 0.05)',
                        color: isSelected ? '#ffffff' : 'var(--text-secondary)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        flexShrink: 0,
                        marginTop: '2px',
                      }}
                    >
                      <FileText size={18} />
                    </div>

                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div
                        style={{
                          fontWeight: 600,
                          fontSize: '0.875rem',
                          color: isSelected ? '#ffffff' : 'var(--text-primary)',
                          marginBottom: '0.25rem',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                        title={paper.title || paper.original_name}
                      >
                        {paper.title || paper.original_name}
                      </div>

                      <div
                        style={{
                          fontSize: '0.75rem',
                          color: 'var(--text-muted)',
                          marginBottom: '0.5rem',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {paper.original_name}
                      </div>

                      {/* Metadata Badges & Index Status */}
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
                        <span className="badge badge-subtle" style={{ fontSize: '0.6875rem', padding: '0.15rem 0.45rem' }}>
                          <Layers size={11} />
                          {paper.page_count} {paper.page_count === 1 ? 'page' : 'pages'}
                        </span>
                        <span className="badge badge-subtle" style={{ fontSize: '0.6875rem', padding: '0.15rem 0.45rem' }}>
                          <HardDrive size={11} />
                          {paper.file_size_formatted}
                        </span>
                        <span className="badge badge-subtle" style={{ fontSize: '0.6875rem', padding: '0.15rem 0.45rem' }}>
                          <Clock size={11} />
                          {formatDate(paper.upload_timestamp)}
                        </span>

                        {/* Real Index Status Badge */}
                        {isIndexing ? (
                          <span
                            className="badge badge-accent"
                            style={{ fontSize: '0.6875rem', padding: '0.15rem 0.5rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}
                          >
                            <RefreshCw size={10} className="spin" />
                            Indexing...
                          </span>
                        ) : isIndexed ? (
                          <span
                            className="badge badge-online"
                            style={{ fontSize: '0.6875rem', padding: '0.15rem 0.5rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}
                            title={`Indexed with ${status.chunkCount || 0} chunks`}
                          >
                            <Database size={10} />
                            Indexed ({status.chunkCount || 0} chunks)
                          </span>
                        ) : (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              if (onIndexPaper) onIndexPaper(paper.id);
                            }}
                            className="btn btn-secondary"
                            style={{
                              fontSize: '0.6875rem',
                              padding: '0.15rem 0.5rem',
                              borderRadius: 'var(--radius-full)',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '0.25rem',
                              background: 'rgba(99, 102, 241, 0.15)',
                              borderColor: 'var(--accent-primary)',
                              color: '#c7d2fe',
                            }}
                            title="Index document for vector search"
                          >
                            <Sparkles size={11} style={{ color: 'var(--accent-primary)' }} />
                            Index Paper
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Actions */}
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '0.5rem' }}>
                    {isSelected && (
                      <span
                        className="badge badge-online"
                        style={{ fontSize: '0.6875rem', padding: '0.15rem 0.5rem' }}
                      >
                        <CheckCircle size={11} />
                        Active
                      </span>
                    )}

                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeletePaper(paper.id, paper.title || paper.original_name);
                      }}
                      className="btn btn-danger-ghost"
                      style={{ padding: '0.3rem', borderRadius: 'var(--radius-sm)' }}
                      title="Delete paper from library"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
