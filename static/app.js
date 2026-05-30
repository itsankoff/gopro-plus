(() => {
  const config = window.APP_CONFIG || {};
  const folderModal = document.getElementById('folder-modal');
  const folderList = document.getElementById('folder-list');
  const folderBreadcrumb = document.getElementById('folder-breadcrumb');
  const modalRootChips = document.getElementById('modal-root-chips');
  const currentBreadcrumb = document.getElementById('current-breadcrumb');
  const downloadsSearch = document.getElementById('downloads-search');
  const downloadsTableBody = document.getElementById('downloads-table-body');
  const useCurrentFolderButton = document.querySelector('[data-use-current-folder]');
  const parentFolderButton = document.querySelector('[data-go-parent]');
  const selectAllButton = document.querySelector('[data-select-all-downloads]');
  const rootButtons = document.querySelectorAll('[data-open-root]');
  const folderOpenButtons = document.querySelectorAll('[data-open-folder-picker]');
  const folderCloseButtons = document.querySelectorAll('[data-close-folder-picker]');
  const pathInputs = document.querySelectorAll('#download_path');
  const approvedLocationButtons = document.querySelectorAll('[data-select-path]');

  let currentFolderPath = config.currentPath || '';
  let parentFolderPath = '';

  function openFolderModal() {
    if (!folderModal) {
      return;
    }
    folderModal.classList.add('open');
    folderModal.setAttribute('aria-hidden', 'false');
  }

  function closeFolderModal() {
    if (!folderModal) {
      return;
    }
    folderModal.classList.remove('open');
    folderModal.setAttribute('aria-hidden', 'true');
  }

  function setDownloadPath(path) {
    pathInputs.forEach((input) => {
      input.value = path;
    });
    if (currentBreadcrumb) {
      currentBreadcrumb.textContent = path;
    }
    currentFolderPath = path;
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function renderRootShortcuts() {
    if (!modalRootChips) {
      return;
    }

    modalRootChips.innerHTML = '';
    const roots = config.browserRoots || [];
    roots.forEach((root) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'root-chip';
      button.textContent = root.label;
      button.addEventListener('click', () => loadFolders(root.path, true));
      modalRootChips.appendChild(button);
    });
  }

  async function loadFolders(path, fromRootShortcut = false) {
    if (!folderList) {
      return;
    }

    const url = path ? `${config.browseApiUrl}?path=${encodeURIComponent(path)}` : config.browseApiUrl;
    folderList.innerHTML = '<div class="muted">Loading folders...</div>';

    try {
      const response = await fetch(url, { headers: { Accept: 'application/json' } });
      const data = await response.json();

      if (!response.ok || data.error) {
        folderList.innerHTML = `<div class="alert error">${escapeHtml(data.error || 'Unable to load folders')}</div>`;
        return;
      }

      currentFolderPath = data.current_path || path || '';
      parentFolderPath = data.parent_path || '';
      if (folderBreadcrumb) {
        folderBreadcrumb.textContent = currentFolderPath || 'Root';
      }
      if (currentBreadcrumb) {
        currentBreadcrumb.textContent = currentFolderPath || 'Root';
      }

      const fragment = document.createDocumentFragment();

      if (Array.isArray(data.roots) && data.roots.length > 0 && !path) {
        data.roots.forEach((root) => {
          const row = document.createElement('div');
          row.className = 'folder-row';
          row.innerHTML = `
            <div>
              <strong>${escapeHtml(root.label)}</strong>
              <div class="muted">${escapeHtml(root.path)}</div>
            </div>
          `;
          const openButton = document.createElement('button');
          openButton.type = 'button';
          openButton.className = 'button secondary';
          openButton.textContent = 'Open';
          openButton.addEventListener('click', () => loadFolders(root.path));
          row.appendChild(openButton);
          fragment.appendChild(row);
        });
      }

      if (Array.isArray(data.folders) && data.folders.length > 0) {
        data.folders.forEach((folder) => {
          const row = document.createElement('div');
          row.className = 'folder-row';
          row.innerHTML = `
            <div>
              <strong>${escapeHtml(folder.name)}</strong>
              <div class="muted">${escapeHtml(folder.path)}</div>
            </div>
          `;
          const openButton = document.createElement('button');
          openButton.type = 'button';
          openButton.className = 'button secondary';
          openButton.textContent = 'Open';
          openButton.addEventListener('click', () => loadFolders(folder.path));
          row.appendChild(openButton);
          fragment.appendChild(row);
        });
      }

      if ((!data.folders || data.folders.length === 0) && (!data.roots || data.roots.length === 0)) {
        const empty = document.createElement('div');
        empty.className = 'muted';
        empty.textContent = 'No folders available in this location.';
        fragment.appendChild(empty);
      }

      folderList.innerHTML = '';
      folderList.appendChild(fragment);
    } catch (error) {
      folderList.innerHTML = `<div class="alert error">${escapeHtml(error.message)}</div>`;
    }
  }

  folderOpenButtons.forEach((button) => {
    button.addEventListener('click', () => {
      openFolderModal();
      loadFolders('');
    });
  });

  folderCloseButtons.forEach((button) => {
    button.addEventListener('click', closeFolderModal);
  });

  rootButtons.forEach((button) => {
    button.addEventListener('click', () => {
      openFolderModal();
      loadFolders(button.dataset.openRoot || '');
    });
  });

  approvedLocationButtons.forEach((button) => {
    button.addEventListener('click', () => setDownloadPath(button.dataset.selectPath || ''));
  });

  if (useCurrentFolderButton) {
    useCurrentFolderButton.addEventListener('click', () => {
      if (currentFolderPath) {
        setDownloadPath(currentFolderPath);
        closeFolderModal();
      }
    });
  }

  if (parentFolderButton) {
    parentFolderButton.addEventListener('click', () => {
      if (parentFolderPath) {
        loadFolders(parentFolderPath);
      }
    });
  }

  if (folderModal) {
    folderModal.addEventListener('click', (event) => {
      if (event.target === folderModal) {
        closeFolderModal();
      }
    });
  }

  if (downloadsSearch && downloadsTableBody) {
    downloadsSearch.addEventListener('input', () => {
      const query = downloadsSearch.value.toLowerCase().trim();
      downloadsTableBody.querySelectorAll('[data-file-row]').forEach((row) => {
        const name = row.dataset.fileName || '';
        row.style.display = name.includes(query) ? '' : 'none';
      });
    });
  }

  if (selectAllButton) {
    selectAllButton.addEventListener('click', () => {
      document.querySelectorAll('.download-select').forEach((checkbox) => {
        checkbox.checked = true;
      });
    });
  }

  /* ── Date selection for files-by-date section ──────────────────── */
  const dateSelectCheckboxes = document.querySelectorAll('.date-select');
  const selectAllDatesButton = document.getElementById('select-all-dates');
  const clearAllDatesButton = document.getElementById('clear-all-dates');
  const bulkDownloadBtn = document.getElementById('bulk-download-btn');
  const datesCountBadge = document.getElementById('dates-count-badge');
  const bulkDownloadText = document.getElementById('bulk-download-text');

  function updateDateCountBadge() {
    const checked = document.querySelectorAll('.date-select:checked');
    const count = checked.length;
    const total = dateSelectCheckboxes.length;
    
    if (datesCountBadge) {
      datesCountBadge.textContent = `${count} date${count !== 1 ? 's' : ''} selected`;
    }

    if (bulkDownloadBtn) {
      bulkDownloadBtn.disabled = count === 0;
      if (bulkDownloadText) {
        bulkDownloadText.textContent = count > 0 
          ? `Download selected (${count})` 
          : 'Download selected';
      }
    }
  }

  dateSelectCheckboxes.forEach((checkbox) => {
    checkbox.addEventListener('change', updateDateCountBadge);
  });

  if (selectAllDatesButton) {
    selectAllDatesButton.addEventListener('click', () => {
      dateSelectCheckboxes.forEach((checkbox) => {
        checkbox.checked = true;
      });
      updateDateCountBadge();
    });
  }

  if (clearAllDatesButton) {
    clearAllDatesButton.addEventListener('click', () => {
      dateSelectCheckboxes.forEach((checkbox) => {
        checkbox.checked = false;
      });
      updateDateCountBadge();
    });
  }

    /* ── Media index date selection ────────────────────────────── */
    const indexDateCheckboxes = document.querySelectorAll('.index-date-select');
    const selectAllIndexBtn  = document.getElementById('select-all-index');
    const clearAllIndexBtn   = document.getElementById('clear-all-index');
    const bulkIndexBtn       = document.getElementById('bulk-index-btn');
    const indexCountBadge    = document.getElementById('index-count-badge');
    const bulkIndexText      = document.getElementById('bulk-index-text');

    function updateIndexCount() {
      const checked = document.querySelectorAll('.index-date-select:checked');
      const count = checked.length;
      if (indexCountBadge) indexCountBadge.textContent = `${count} date${count !== 1 ? 's' : ''} selected`;
      if (bulkIndexBtn) {
        bulkIndexBtn.disabled = count === 0;
        if (bulkIndexText) {
          bulkIndexText.textContent = count > 0
            ? `Download selected dates (${count})`
            : 'Download selected dates';
        }
      }
    }

    indexDateCheckboxes.forEach((cb) => cb.addEventListener('change', updateIndexCount));

    if (selectAllIndexBtn) {
      selectAllIndexBtn.addEventListener('click', () => {
        indexDateCheckboxes.forEach((cb) => { cb.checked = true; });
        updateIndexCount();
      });
    }

    if (clearAllIndexBtn) {
      clearAllIndexBtn.addEventListener('click', () => {
        indexDateCheckboxes.forEach((cb) => { cb.checked = false; });
        updateIndexCount();
      });
    }

  renderRootShortcuts();
})();
