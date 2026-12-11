/**
 * ResearchMate AI - API Client
 * Centralized HTTP service for backend communication.
 */

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export const getApiBaseUrl = () => API_BASE_URL;

/**
 * Perform a typed fetch with JSON handling and detailed error extraction.
 */
async function request(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        Accept: 'application/json',
        ...(options.headers || {}),
      },
    });

    const isJson = response.headers.get('content-type')?.includes('application/json');
    const data = isJson ? await response.json() : null;

    if (!response.ok) {
      const errorMessage =
        data?.error ||
        data?.detail ||
        (Array.isArray(data?.details) ? data.details[0]?.msg : null) ||
        `Request failed with status ${response.status}`;
      const error = new Error(errorMessage);
      error.status = response.status;
      error.data = data;
      throw error;
    }

    return data;
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      const connError = new Error(`Cannot connect to backend at ${API_BASE_URL}. Ensure FastAPI is running.`);
      connError.status = 0;
      throw connError;
    }
    throw err;
  }
}

/**
 * Health Check Endpoint
 * GET /api/health
 */
export async function checkHealth() {
  return request('/api/health');
}

/**
 * Fetch all uploaded research papers
 * GET /api/papers
 */
export async function fetchPapers() {
  return request('/api/papers');
}

/**
 * Upload a PDF file to the backend
 * POST /api/papers/upload
 */
export async function uploadPaperFile(file) {
  const formData = new FormData();
  formData.append('file', file);

  return request('/api/papers/upload', {
    method: 'POST',
    body: formData,
    // Do NOT set Content-Type header; browser must set boundary automatically
  });
}

/**
 * Delete a paper from the library
 * DELETE /api/papers/:id
 */
export async function deletePaper(paperId) {
  return request(`/api/papers/${paperId}`, {
    method: 'DELETE',
  });
}

/**
 * Trigger vector indexing for a paper
 * POST /api/papers/:id/index
 */
export async function indexPaper(paperId) {
  return request(`/api/papers/${paperId}/index`, {
    method: 'POST',
  });
}

/**
 * Get vector index status for a paper
 * GET /api/papers/:id/index-status
 */
export async function getIndexStatus(paperId) {
  return request(`/api/papers/${paperId}/index-status`);
}

/**
 * Ask a question grounded in a paper
 * POST /api/papers/:id/chat
 */
export async function chatWithPaper(paperId, message) {
  return request(`/api/papers/${paperId}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ message }),
  });
}
