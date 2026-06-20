document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const dbStatusText = document.getElementById('db-status-text');
    const storageModeText = document.getElementById('storage-mode-text');
    const totalChunksBadge = document.getElementById('total-chunks-badge');
    const activeSelectionBadge = document.getElementById('active-selection-badge');
    
    const thresholdSlider = document.getElementById('threshold-slider');
    const thresholdVal = document.getElementById('threshold-val');
    const limitSlider = document.getElementById('limit-slider');
    const limitVal = document.getElementById('limit-val');
    
    const fileListContainer = document.getElementById('file-list-container');
    const indexLocalBtn = document.getElementById('index-local-btn');
    
    const uploadZone = document.getElementById('upload-zone');
    const fileInput = document.getElementById('file-input');
    const uploadStatus = document.getElementById('upload-status');
    
    const queryInput = document.getElementById('query-input');
    const searchBtn = document.getElementById('search-btn');
    const searchProgress = document.getElementById('search-progress');
    
    const resultsMeta = document.getElementById('results-meta');
    const resultsCount = document.getElementById('results-count');
    const resultsContainer = document.getElementById('results-container');
    const viewContextBtn = document.getElementById('view-context-btn');
    
    const contextModal = document.getElementById('context-modal');
    const contextTextarea = document.getElementById('context-textarea');
    const closeModalBtn = document.getElementById('close-modal-btn');
    const closeModalBtn2 = document.getElementById('close-modal-btn-2');
    const copyContextBtn = document.getElementById('copy-context-btn');

    // Global App State
    let compiledContext = '';
    let indexedFilesList = [];
    
    // API Helper Base URL (relative as we serve static from same server)
    const API_BASE = '';

    // Initialize UI
    init();

    function init() {
        // Fetch Initial System Status & Documents
        fetchStatus();
        fetchDocuments();

        // Slider Listeners
        thresholdSlider.addEventListener('input', (e) => {
            thresholdVal.textContent = parseFloat(e.target.value).toFixed(2);
        });
        
        limitSlider.addEventListener('input', (e) => {
            limitVal.textContent = e.target.value;
        });

        // Query Execution Listeners
        searchBtn.addEventListener('click', executeQuery);
        queryInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') executeQuery();
        });

        // Index Local Data Directory Listener
        indexLocalBtn.addEventListener('click', triggerIndexLocal);

        // Modal Listeners
        viewContextBtn.addEventListener('click', () => {
            contextTextarea.value = compiledContext;
            contextModal.style.display = 'flex';
        });
        
        const closeModal = () => {
            contextModal.style.display = 'none';
        };
        closeModalBtn.addEventListener('click', closeModal);
        closeModalBtn2.addEventListener('click', closeModal);
        contextModal.addEventListener('click', (e) => {
            if (e.target === contextModal) closeModal();
        });

        copyContextBtn.addEventListener('click', () => {
            contextTextarea.select();
            document.execCommand('copy');
            const originalText = copyContextBtn.textContent;
            copyContextBtn.textContent = 'COPIED TO CLIPBOARD!';
            copyContextBtn.style.backgroundColor = '#ffffff';
            copyContextBtn.style.color = '#000000';
            setTimeout(() => {
                copyContextBtn.textContent = originalText;
                copyContextBtn.style.backgroundColor = '';
                copyContextBtn.style.color = '';
            }, 2000);
        });

        // Compute diagnostics initialized

        // File Ingestion Upload Zone Drag/Click Handlers
        uploadZone.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', handleFileSelect);
        
        uploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragover');
        });

        uploadZone.addEventListener('dragleave', () => {
            uploadZone.classList.remove('dragover');
        });

        uploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragover');
            if (e.dataTransfer.files.length > 0) {
                uploadFile(e.dataTransfer.files[0]);
            }
        });
    }

    // API calls

    // 1. Fetch server & vector DB status
    async function fetchStatus() {
        try {
            const res = await fetch(`${API_BASE}/api/status`);
            const data = await res.json();
            
            if (data.status === 'online') {
                dbStatusText.textContent = 'QDRANT LIVE';
                dbStatusText.className = 'status-text';
                document.querySelector('.pulsing-dot').style.backgroundColor = 'var(--color-accent)';
                totalChunksBadge.textContent = data.total_chunks || '0';
                storageModeText.textContent = (data.storage_mode || 'LOCAL DISK').toUpperCase();
                indexedFilesList = data.indexed_files || [];
                
                // Render hardware specifications if present
                if (data.hardware_specs) {
                    const specs = data.hardware_specs;
                    document.getElementById('spec-device').textContent = specs.device || '-';
                    document.getElementById('spec-cpu').textContent = specs.cpu_name || '-';
                    document.getElementById('spec-cores').textContent = specs.cpu_cores || '-';
                    document.getElementById('spec-gpu').textContent = specs.gpu_name || '-';
                    document.getElementById('spec-vram').textContent = specs.gpu_name !== 'NONE' ? `${specs.gpu_vram_gb} GB` : 'N/A';
                    document.getElementById('spec-torch').textContent = specs.torch_version || '-';
                }
            } else {
                showErrorStatus(data.message || 'Error status response');
            }
        } catch (err) {
            showErrorStatus(err.message || 'Network error connecting to backend API');
        }
    }

    function showErrorStatus(message) {
        dbStatusText.textContent = 'DB OFFLINE';
        dbStatusText.className = 'status-text status-error';
        document.querySelector('.pulsing-dot').style.backgroundColor = 'var(--color-error)';
        storageModeText.textContent = 'UNKNOWN';
        console.error('System status fetch failed:', message);
    }

    // 2. Fetch and render document list
    async function fetchDocuments() {
        try {
            const res = await fetch(`${API_BASE}/api/documents`);
            const files = await res.json();
            
            renderFileList(files);
        } catch (err) {
            fileListContainer.innerHTML = `<div class="loading-state text-error" style="padding: 10px; font-size:11px;">FAILED TO LOAD FILE REGISTRY: ${err.message}</div>`;
        }
    }

    // 3. Render files list with custom checkboxes and metadata
    function renderFileList(files) {
        if (!files || files.length === 0) {
            fileListContainer.innerHTML = '<div class="loading-state" style="padding: 12px; font-size: 11px; color: var(--color-text-muted);">NO FILES DISCOVERED IN DATA/</div>';
            updateActiveSelectionBadge();
            return;
        }

        fileListContainer.innerHTML = '';
        
        files.forEach(file => {
            const item = document.createElement('div');
            const isIndexing = file.status === "indexing";
            item.className = `file-item ${file.indexed ? 'indexed' : 'unindexed'} ${isIndexing ? 'indexing' : ''}`;
            item.dataset.filename = file.name;

            // Checkbox for context filtering (disabled if file is not indexed or currently indexing)
            let checkboxHTML = '';
            let statusTagHTML = '';
            
            if (isIndexing) {
                checkboxHTML = `<label class="custom-checkbox" title="Indexing in progress...">
                     <input type="checkbox" disabled>
                     <span class="checkbox-mark" style="opacity: 0.3; background: #1a1a1a; border-color: var(--color-warning);"></span>
                   </label>`;
                statusTagHTML = `<span class="file-status-tag" style="border-color: var(--color-warning); color: var(--color-warning);">INDEXING...</span>`;
            } else if (file.indexed) {
                checkboxHTML = `<label class="custom-checkbox">
                     <input type="checkbox" class="file-filter-checkbox" value="${file.name}" checked>
                     <span class="checkbox-mark"></span>
                   </label>`;
                statusTagHTML = `<span class="file-status-tag indexed">INDEXED</span>`;
            } else {
                checkboxHTML = `<label class="custom-checkbox" title="Click 'INDEX DATA DIR' or upload to index.">
                     <input type="checkbox" disabled>
                     <span class="checkbox-mark" style="opacity: 0.3; background: #1a1a1a;"></span>
                   </label>`;
                statusTagHTML = `<span class="file-status-tag">LOCAL</span>`;
            }

            // Size display
            const sizeKB = file.size_bytes ? `${(file.size_bytes / 1024).toFixed(1)} KB` : 'N/A';

            item.innerHTML = `
                <div class="file-item-left">
                    ${checkboxHTML}
                    <span class="file-name ${isIndexing ? 'text-muted' : ''}" title="${file.name}">${file.name}</span>
                </div>
                <div class="file-meta-pills">
                    ${statusTagHTML}
                    ${isIndexing ? '' : `
                    <button class="delete-file-btn" data-filename="${file.name}" title="Remove file from server & database">
                        <svg viewBox="0 0 24 24" width="12" height="12" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">
                            <polyline points="3 6 5 6 21 6"></polyline>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                        </svg>
                    </button>
                    `}
                </div>
            `;

            // Filter checkbox change listener
            const filterCheckbox = item.querySelector('.file-filter-checkbox');
            if (filterCheckbox) {
                filterCheckbox.addEventListener('change', updateActiveSelectionBadge);
            }

            // Delete button listener
            const deleteBtn = item.querySelector('.delete-file-btn');
            if (deleteBtn) {
                deleteBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    if (confirm(`Remove "${file.name}" from database and delete its local file from disk? This action is permanent.`)) {
                        deleteDocument(file.name);
                    }
                });
            }

            fileListContainer.appendChild(item);
        });

        // Trigger dynamic polling if any files are currently indexing
        const anyIndexing = files.some(file => file.status === "indexing");
        if (anyIndexing) {
            if (window.indexingPollTimer) clearTimeout(window.indexingPollTimer);
            window.indexingPollTimer = setTimeout(() => {
                fetchStatus();
                fetchDocuments();
            }, 3000);
        }

        updateActiveSelectionBadge();
    }

    // 4. Update the Active Selection badge text
    function updateActiveSelectionBadge() {
        const checkmarked = document.querySelectorAll('.file-filter-checkbox:checked');
        const totalIndexed = document.querySelectorAll('.file-filter-checkbox');
        
        if (totalIndexed.length === 0) {
            activeSelectionBadge.textContent = 'NO DOCUMENTS';
        } else if (checkmarked.length === totalIndexed.length) {
            activeSelectionBadge.textContent = 'ALL FILES';
        } else if (checkmarked.length === 0) {
            activeSelectionBadge.textContent = 'NO ACTIVE FILES';
        } else {
            activeSelectionBadge.textContent = `${checkmarked.length}/${totalIndexed.length} FILES`;
        }
    }

    // 5. Ingest / Upload a single file
    function handleFileSelect(e) {
        if (e.target.files.length > 0) {
            uploadFile(e.target.files[0]);
        }
    }

    async function uploadFile(file) {
        const formData = new FormData();
        formData.append('file', file);

        uploadStatus.className = 'upload-status status-loading';
        uploadStatus.textContent = `INGESTING ${file.name.toUpperCase()}...`;

        try {
            const res = await fetch(`${API_BASE}/api/upload`, {
                method: 'POST',
                body: formData
            });

            const data = await res.json();
            
            if (res.ok) {
                uploadStatus.className = 'upload-status status-success';
                uploadStatus.textContent = data.message;
                fetchStatus();
                fetchDocuments();
            } else {
                uploadStatus.className = 'upload-status status-error';
                uploadStatus.textContent = `INDEXING FAILED: ${data.detail || 'Server error'}`;
            }
        } catch (err) {
            uploadStatus.className = 'upload-status status-error';
            uploadStatus.textContent = `UPLOAD ERROR: ${err.message}`;
        }
    }

    // 6. Ingest all local data/ files not yet in database
    async function triggerIndexLocal() {
        indexLocalBtn.disabled = true;
        const originalText = indexLocalBtn.textContent;
        indexLocalBtn.textContent = 'PROCESSING...';

        try {
            const res = await fetch(`${API_BASE}/api/index-local`, { method: 'POST' });
            const data = await res.json();
            
            if (res.ok) {
                alert(data.message);
                fetchStatus();
                fetchDocuments();
            } else {
                alert(`Error indexing data files: ${data.detail || 'Server error'}`);
            }
        } catch (err) {
            alert(`Network error: ${err.message}`);
        } finally {
            indexLocalBtn.disabled = false;
            indexLocalBtn.textContent = originalText;
        }
    }

    // 7. Delete document vectors and file from server
    async function deleteDocument(filename) {
        try {
            const res = await fetch(`${API_BASE}/api/delete`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename })
            });

            if (res.ok) {
                fetchStatus();
                fetchDocuments();
            } else {
                const data = await res.json();
                alert(`Failed to delete document: ${data.detail || 'Server error'}`);
            }
        } catch (err) {
            alert(`Deletion network error: ${err.message}`);
        }
    }

    // 8. Execute query semantic search retrieval
    async function executeQuery() {
        const query = queryInput.value.trim();
        if (!query) return;

        // Collect parameters from controls
        const score_threshold = parseFloat(thresholdSlider.value);
        const k = parseInt(limitSlider.value);
        
        // Get list of selected documents to query against
        const selected_files = Array.from(document.querySelectorAll('.file-filter-checkbox:checked'))
            .map(cb => cb.value);

        // Loading states
        searchBtn.disabled = true;
        searchProgress.classList.add('active');
        resultsMeta.style.display = 'none';
        
        resultsContainer.innerHTML = `
            <div class="loading-state" style="margin: auto; display:flex; flex-direction:column; align-items:center; gap:8px;">
                <span class="status-loading font-monospace" style="font-size:12px;">RETRIEVING MATCHING PASSAGES...</span>
            </div>
        `;

        try {
            const res = await fetch(`${API_BASE}/api/query`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    query,
                    k,
                    score_threshold,
                    selected_files: selected_files.length > 0 ? selected_files : null
                })
            });

            const data = await res.json();
            
            if (res.ok) {
                // Store context response
                compiledContext = data.context || '';
                
                // Show metadata panel
                resultsMeta.style.display = 'flex';
                resultsCount.textContent = `FOUND ${data.total_matches} PASSAGE${data.total_matches === 1 ? '' : 'S'} IN ${selected_files.length > 0 ? selected_files.length : 'ALL'} FILE${selected_files.length === 1 ? '' : 'S'}`;
                
                // Render results
                renderResults(data.results);
            } else {
                resultsContainer.innerHTML = `
                    <div class="empty-state font-monospace text-error" style="border-color: var(--color-error); max-width:100%;">
                        <div class="terminal-prompt" style="color:var(--color-error)">ERROR // QUERY_FAILED</div>
                        <p class="empty-state-desc">${data.detail || 'An error occurred during retrieval'}</p>
                    </div>
                `;
            }
        } catch (err) {
            resultsContainer.innerHTML = `
                <div class="empty-state font-monospace text-error" style="border-color: var(--color-error); max-width:100%;">
                    <div class="terminal-prompt" style="color:var(--color-error)">ERROR // NETWORK_FAIL</div>
                    <p class="empty-state-desc">${err.message}</p>
                </div>
            `;
        } finally {
            searchBtn.disabled = false;
            searchProgress.classList.remove('active');
        }
    }

    // 9. Render result cards on screen
    function renderResults(results) {
        if (!results || results.length === 0) {
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <div class="terminal-prompt">RAG_ENGINE_V1.5 // NO_MATCHES</div>
                    <p class="empty-state-desc">No text passages exceeded the active similarity score threshold (${thresholdSlider.value}) in the selected documents.</p>
                </div>
            `;
            return;
        }

        resultsContainer.innerHTML = '';

        results.forEach(result => {
            const card = document.createElement('article');
            card.className = 'result-card';
            
            const matchScorePct = Math.round(result.score * 100);

            card.innerHTML = `
                <div class="result-card-header">
                    <div class="result-meta-left">
                        <span class="result-source-file">${result.source_file}</span>
                        <span class="result-page-tag">Page ${result.page_number}</span>
                    </div>
                    <span class="result-score-badge">Similarity: ${matchScorePct}%</span>
                </div>
                <div class="result-card-body">
                    ${escapeHTML(result.text)}
                </div>
                <div class="result-card-footer">
                    <button class="btn-ghost btn-xs copy-chunk-btn">COPY PASSAGE</button>
                </div>
            `;

            // Copy passage button listener
            const copyBtn = card.querySelector('.copy-chunk-btn');
            copyBtn.addEventListener('click', () => {
                navigator.clipboard.writeText(result.text).then(() => {
                    const originalText = copyBtn.textContent;
                    copyBtn.textContent = 'COPIED!';
                    copyBtn.style.color = 'var(--color-accent)';
                    setTimeout(() => {
                        copyBtn.textContent = originalText;
                        copyBtn.style.color = '';
                    }, 1500);
                });
            });

            resultsContainer.appendChild(card);
        });
    }

    // Helper: Escape raw HTML strings safely
    function escapeHTML(str) {
        return str
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }
});
