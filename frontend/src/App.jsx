import React, { useState, useEffect, useCallback } from 'react';
import Header from './components/Header';
import PaperUpload from './components/PaperUpload';
import PaperLibrary from './components/PaperLibrary';
import ChatInterface from './components/ChatInterface';
import Toast from './components/Toast';
import {
  checkHealth,
  fetchPapers,
  deletePaper as apiDeletePaper,
  getIndexStatus,
  indexPaper as apiIndexPaper,
} from './api/client';

export default function App() {
  const [backendStatus, setBackendStatus] = useState('checking');
  const [backendInfo, setBackendInfo] = useState(null);
  const [isRefreshingHealth, setIsRefreshingHealth] = useState(false);

  const [papers, setPapers] = useState([]);
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [isLoadingPapers, setIsLoadingPapers] = useState(false);

  // Map of paper_id -> { isIndexed: bool, chunkCount: number, isIndexing: bool }
  const [indexStatusMap, setIndexStatusMap] = useState({});

  const [toasts, setToasts] = useState([]);

  // Toast notification helper
  const addToast = useCallback((toast) => {
    const id = Date.now().toString() + Math.random().toString(36).substring(2, 6);
    const newToast = { id, ...toast };
    setToasts((prev) => [...prev, newToast]);

    // Auto dismiss after 5 seconds
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  }, []);

  const dismissToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Health check query
  const refreshHealth = useCallback(async (isManual = false) => {
    if (isManual) setIsRefreshingHealth(true);
    try {
      const data = await checkHealth();
      setBackendStatus('online');
      setBackendInfo(data);
      if (isManual) {
        addToast({
          type: 'success',
          title: 'Backend Connected',
          message: `${data.app_name} (${data.version}) is healthy and online.`,
        });
      }
      return true;
    } catch (err) {
      setBackendStatus('offline');
      setBackendInfo(null);
      if (isManual) {
        addToast({
          type: 'error',
          title: 'Connection Failed',
          message: err.message || 'Could not connect to FastAPI backend server.',
        });
      }
      return false;
    } finally {
      if (isManual) setIsRefreshingHealth(false);
    }
  }, [addToast]);

  // Fetch index status for a list of papers
  const loadIndexStatuses = useCallback(async (paperList) => {
    if (!paperList || paperList.length === 0) return;
    for (const paper of paperList) {
      try {
        const status = await getIndexStatus(paper.id);
        setIndexStatusMap((prev) => ({
          ...prev,
          [paper.id]: {
            isIndexed: status.is_indexed,
            chunkCount: status.chunk_count,
            isIndexing: false,
          },
        }));
      } catch {
        // Leave unindexed on failure
      }
    }
  }, []);

  // Load paper library
  const loadPapers = useCallback(async () => {
    setIsLoadingPapers(true);
    try {
      const res = await fetchPapers();
      if (res && Array.isArray(res.papers)) {
        setPapers(res.papers);
        // Default select the first paper if none is active
        setSelectedPaper((current) => {
          if (!current && res.papers.length > 0) {
            return res.papers[0];
          }
          if (current && !res.papers.find((p) => p.id === current.id)) {
            return res.papers[0] || null;
          }
          return current;
        });

        // Load indexing statuses asynchronously
        loadIndexStatuses(res.papers);
      }
    } catch {
      // If backend is down, this will silently fail without spamming toasts on first load
    } finally {
      setIsLoadingPapers(false);
    }
  }, [loadIndexStatuses]);

  // Initial load
  useEffect(() => {
    async function init() {
      const isOnline = await refreshHealth(false);
      if (isOnline) {
        await loadPapers();
      }
    }
    init();

    const interval = setInterval(() => {
      refreshHealth(false);
    }, 30000);

    return () => clearInterval(interval);
  }, [refreshHealth, loadPapers]);

  // Handle indexing paper
  const handleIndexPaper = async (paperId) => {
    setIndexStatusMap((prev) => ({
      ...prev,
      [paperId]: { ...(prev[paperId] || {}), isIndexing: true },
    }));

    try {
      const res = await apiIndexPaper(paperId);
      setIndexStatusMap((prev) => ({
        ...prev,
        [paperId]: {
          isIndexed: true,
          chunkCount: res.chunk_count,
          isIndexing: false,
        },
      }));
      addToast({
        type: 'success',
        title: 'Indexing Complete',
        message: `Indexed ${res.chunk_count} chunks from ${res.page_count} pages with FAISS.`,
      });
    } catch (err) {
      setIndexStatusMap((prev) => ({
        ...prev,
        [paperId]: { ...(prev[paperId] || {}), isIndexing: false },
      }));
      addToast({
        type: 'error',
        title: 'Indexing Failed',
        message: err.message || 'Could not index paper.',
      });
    }
  };

  // Handle successful file upload
  const handleUploadSuccess = (newPaper) => {
    setPapers((prev) => [newPaper, ...prev]);
    setSelectedPaper(newPaper);
    setIndexStatusMap((prev) => ({
      ...prev,
      [newPaper.id]: { isIndexed: false, chunkCount: 0, isIndexing: false },
    }));
    addToast({
      type: 'success',
      title: 'Upload Complete',
      message: `"${newPaper.title || newPaper.original_name}" (${newPaper.page_count} pages) is now ready.`,
    });
  };

  // Handle paper deletion
  const handleDeletePaper = async (paperId, title) => {
    if (!window.confirm(`Are you sure you want to remove "${title}" from your library?`)) {
      return;
    }

    try {
      await apiDeletePaper(paperId);
      setPapers((prev) => prev.filter((p) => p.id !== paperId));
      setIndexStatusMap((prev) => {
        const copy = { ...prev };
        delete copy[paperId];
        return copy;
      });
      if (selectedPaper?.id === paperId) {
        setSelectedPaper((prev) => {
          const remaining = papers.filter((p) => p.id !== paperId);
          return remaining[0] || null;
        });
      }
      addToast({
        type: 'info',
        title: 'Paper Removed',
        message: `"${title}" has been deleted along with any vector indexes.`,
      });
    } catch (err) {
      addToast({
        type: 'error',
        title: 'Deletion Failed',
        message: err.message || 'Could not delete paper.',
      });
    }
  };

  return (
    <div className="app-container">
      {/* Top Navbar */}
      <Header
        backendStatus={backendStatus}
        backendInfo={backendInfo}
        onRefreshHealth={() => refreshHealth(true)}
        paperCount={papers.length}
        isRefreshing={isRefreshingHealth}
      />

      {/* Main Dashboard Layout */}
      <main className="main-content">
        <div className="dashboard-grid">
          {/* Left Column: Upload & Document Library */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            <PaperUpload
              maxUploadSizeMb={backendInfo?.max_upload_size_mb || 15}
              onUploadSuccess={handleUploadSuccess}
              backendOnline={backendStatus === 'online'}
            />

            <PaperLibrary
              papers={papers}
              selectedPaper={selectedPaper}
              onSelectPaper={setSelectedPaper}
              onDeletePaper={handleDeletePaper}
              isLoading={isLoadingPapers}
              onRefresh={loadPapers}
              indexStatusMap={indexStatusMap}
              onIndexPaper={handleIndexPaper}
            />
          </div>

          {/* Right Column: Grounded Chat Assistant Workspace */}
          <ChatInterface
            selectedPaper={selectedPaper}
            papers={papers}
            indexStatusMap={indexStatusMap}
            onIndexPaper={handleIndexPaper}
          />
        </div>
      </main>

      {/* Floating System Toasts */}
      <Toast toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
