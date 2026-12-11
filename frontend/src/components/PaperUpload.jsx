import React, { useState, useRef } from 'react';
import { UploadCloud, FileCheck2, AlertCircle, Loader2, Sparkles, XCircle } from 'lucide-react';
import { uploadPaperFile } from '../api/client';

export default function PaperUpload({
  maxUploadSizeMb = 15,
  onUploadSuccess,
  backendOnline,
}) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [latestSuccess, setLatestSuccess] = useState(null);
  const fileInputRef = useRef(null);

  const validateFile = (file) => {
    // 1. Check extension
    const fileName = file.name.toLowerCase();
    if (!fileName.endsWith('.pdf')) {
      return `Only PDF documents are supported. Selected file: "${file.name}"`;
    }

    // 2. Check size
    const maxBytes = maxUploadSizeMb * 1024 * 1024;
    if (file.size > maxBytes) {
      const actualMb = (file.size / (1024 * 1024)).toFixed(2);
      return `File exceeds the ${maxUploadSizeMb} MB limit (Selected: ${actualMb} MB).`;
    }

    if (file.size === 0) {
      return 'The selected file is empty (0 bytes).';
    }

    return null;
  };

  const handleProcessFile = async (file) => {
    if (!file) return;

    // Reset states
    setUploadError(null);
    setLatestSuccess(null);

    // Client-side pre-flight validation
    const validationError = validateFile(file);
    if (validationError) {
      setUploadError(validationError);
      return;
    }

    // Backend availability check
    if (!backendOnline) {
      setUploadError('Backend server is offline. Please start the FastAPI backend before uploading.');
      return;
    }

    setIsUploading(true);

    try {
      const response = await uploadPaperFile(file);
      if (response && response.paper) {
        setLatestSuccess(response.paper);
        onUploadSuccess?.(response.paper);
      }
    } catch (err) {
      setUploadError(err.message || 'Failed to upload research paper. Please check server logs.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      handleProcessFile(file);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isUploading) setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    if (isUploading) return;
    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleProcessFile(file);
    }
  };

  return (
    <div className="glass-panel" style={{ padding: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div
            style={{
              width: '32px',
              height: '32px',
              borderRadius: 'var(--radius-sm)',
              background: 'rgba(99, 102, 241, 0.15)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--accent-primary)',
            }}
          >
            <UploadCloud size={18} />
          </div>
          <h2 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>
            Upload Research Paper
          </h2>
        </div>
        <span className="badge badge-subtle">PDF format only</span>
      </div>

      {/* Drag & Drop Area */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !isUploading && fileInputRef.current?.click()}
        style={{
          border: `2px dashed ${
            isDragging
              ? 'var(--accent-primary)'
              : uploadError
              ? 'rgba(244, 63, 94, 0.5)'
              : 'rgba(255, 255, 255, 0.12)'
          }`,
          borderRadius: 'var(--radius-md)',
          background: isDragging
            ? 'rgba(99, 102, 241, 0.08)'
            : 'rgba(15, 23, 42, 0.4)',
          padding: '2rem 1.5rem',
          textAlign: 'center',
          cursor: isUploading ? 'not-allowed' : 'pointer',
          transition: 'all var(--transition-normal)',
          position: 'relative',
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          style={{ display: 'none' }}
          onChange={handleFileChange}
          disabled={isUploading}
        />

        {isUploading ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem' }}>
            <Loader2 size={36} className="spin" style={{ color: 'var(--accent-primary)' }} />
            <div>
              <p style={{ fontWeight: 600, fontSize: '0.9375rem', marginBottom: '0.25rem' }}>
                Validating & Extracting PDF...
              </p>
              <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                PyMuPDF is inspecting document structure and page metadata.
              </p>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem' }}>
            <div
              style={{
                width: '48px',
                height: '48px',
                borderRadius: '50%',
                background: isDragging ? 'var(--accent-primary)' : 'rgba(255, 255, 255, 0.05)',
                color: isDragging ? '#ffffff' : 'var(--accent-secondary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transition: 'all var(--transition-fast)',
              }}
            >
              <UploadCloud size={24} />
            </div>

            <div>
              <p style={{ fontWeight: 600, fontSize: '0.9375rem', marginBottom: '0.25rem' }}>
                <span style={{ color: 'var(--accent-secondary)' }}>Click to browse</span> or drag & drop paper
              </p>
              <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Supports scientific articles up to {maxUploadSizeMb} MB
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Error State Banner */}
      {uploadError && (
        <div
          className="animate-fade-in"
          style={{
            marginTop: '1rem',
            padding: '0.875rem 1rem',
            background: 'var(--danger-bg)',
            border: '1px solid var(--danger-border)',
            borderRadius: 'var(--radius-md)',
            color: '#fecdd3',
            fontSize: '0.8125rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.625rem',
          }}
        >
          <AlertCircle size={18} style={{ color: 'var(--danger)', flexShrink: 0, marginTop: '2px' }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <span style={{ fontWeight: 600, display: 'block', color: '#ffffff', marginBottom: '2px' }}>
              Validation Error
            </span>
            <span>{uploadError}</span>
          </div>
          <button
            onClick={(e) => {
              e.stopPropagation();
              setUploadError(null);
            }}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              padding: '2px',
            }}
            title="Dismiss error"
          >
            <XCircle size={16} />
          </button>
        </div>
      )}

      {/* Success State Card */}
      {latestSuccess && (
        <div
          className="animate-fade-in"
          style={{
            marginTop: '1rem',
            padding: '1rem',
            background: 'var(--success-bg)',
            border: '1px solid var(--success-border)',
            borderRadius: 'var(--radius-md)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
            <FileCheck2 size={18} style={{ color: 'var(--success)' }} />
            <span style={{ fontWeight: 700, fontSize: '0.875rem', color: '#a7f3d0' }}>
              Paper Successfully Ingested
            </span>
          </div>

          <div
            style={{
              background: 'rgba(0, 0, 0, 0.25)',
              padding: '0.75rem',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.8125rem',
            }}
          >
            <div style={{ fontWeight: 600, color: '#ffffff', marginBottom: '0.25rem', wordBreak: 'break-word' }}>
              {latestSuccess.title || latestSuccess.original_name}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', color: 'var(--text-secondary)', fontSize: '0.75rem' }}>
              <span>Pages: <strong style={{ color: '#ffffff' }}>{latestSuccess.page_count}</strong></span>
              <span>Size: <strong style={{ color: '#ffffff' }}>{latestSuccess.file_size_formatted}</strong></span>
              {latestSuccess.author && (
                <span>Author: <strong style={{ color: '#ffffff' }}>{latestSuccess.author}</strong></span>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
