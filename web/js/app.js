/**
 * LANShare Client Application
 * Real-Time Local Network Synchronization, WebSockets, Clipboard API & File Management
 */

(function () {
  "use strict";

  // State
  const state = {
    clientId: getOrCreateClientId(),
    deviceName: getOrCreateDeviceName(),
    texts: [],
    files: [],
    images: [],
    clipboard: { content: "", content_type: "text", image_file_id: null },
    serverInfo: { primary_ip: "127.0.0.1", port: 8080, lan_url: "http://127.0.0.1:8080", all_urls: [] },
    devices: [],
    activeTab: "all",
    searchQuery: "",
    isWsConnected: false,
    debounceTimers: {},
    currentLightboxFileId: null,
    currentRenameFileId: null,
    currentRenameFileType: "file",
    currentRenameOriginalName: "",
    recentlyUploadedIds: new Set()
  };

  let ws = null;
  let qrCodeInstance = null;
  let reconnectTimeout = null;
  let reconnectAttempts = 0;

  // DOM Elements
  const el = {
    statusBadge: document.getElementById("statusBadge"),
    statusText: document.getElementById("statusText"),
    lanUrlBadge: document.getElementById("lanUrlBadge"),
    headerLanUrl: document.getElementById("headerLanUrl"),
    deviceCountBadge: document.getElementById("deviceCountBadge"),
    deviceCountText: document.getElementById("deviceCountText"),
    toastContainer: document.getElementById("toastContainer"),
    dragOverlay: document.getElementById("dragOverlay"),
    dropzone: document.getElementById("dropzone"),
    filePickerInput: document.getElementById("filePickerInput"),
    searchInput: document.getElementById("searchInput"),
    
    // Clipboard
    clipboardInput: document.getElementById("clipboardInput"),
    clipboardImagePreview: document.getElementById("clipboardImagePreview"),
    clipboardImgTag: document.getElementById("clipboardImgTag"),
    clipboardTime: document.getElementById("clipboardTime"),
    btnCopyClipboard: document.getElementById("btnCopyClipboard"),
    btnPasteFromDevice: document.getElementById("btnPasteFromDevice"),
    btnPasteImageFromDevice: document.getElementById("btnPasteImageFromDevice"),
    clipboardImagePicker: document.getElementById("clipboardImagePicker"),
    btnClearClipboard: document.getElementById("btnClearClipboard"),

    // Text
    textGrid: document.getElementById("textGrid"),
    textEmpty: document.getElementById("textEmpty"),
    btnNewText: document.getElementById("btnNewText"),
    textCountBadge: document.getElementById("textCountBadge"),
    tabCountText: document.getElementById("tabCountText"),

    // Images
    imageGrid: document.getElementById("imageGrid"),
    imageEmpty: document.getElementById("imageEmpty"),
    imageCountBadge: document.getElementById("imageCountBadge"),
    tabCountImages: document.getElementById("tabCountImages"),

    // Files
    fileList: document.getElementById("fileList"),
    fileEmpty: document.getElementById("fileEmpty"),
    fileCountBadge: document.getElementById("fileCountBadge"),
    tabCountFiles: document.getElementById("tabCountFiles"),

    // Connect & QR
    qrCodeContainer: document.getElementById("qrCodeContainer"),
    lanUrlChips: document.getElementById("lanUrlChips"),

    // Modals
    devicesModal: document.getElementById("devicesModal"),
    settingsModal: document.getElementById("settingsModal"),
    lightboxModal: document.getElementById("lightboxModal"),
    lightboxImg: document.getElementById("lightboxImg"),
    btnLightboxCopy: document.getElementById("btnLightboxCopy"),
    btnLightboxDownload: document.getElementById("btnLightboxDownload"),
    btnLightboxRename: document.getElementById("btnLightboxRename"),
    renameModal: document.getElementById("renameModal"),
    renameModalTitle: document.getElementById("renameModalTitle"),
    renameInput: document.getElementById("renameInput"),
    renameExtensionHint: document.getElementById("renameExtensionHint"),
    btnConfirmRename: document.getElementById("btnConfirmRename"),
    myDeviceNameInput: document.getElementById("myDeviceNameInput"),
    connectedDevicesList: document.getElementById("connectedDevicesList"),
    btnSaveDeviceName: document.getElementById("btnSaveDeviceName"),
    btnOpenDevices: document.getElementById("btnOpenDevices"),
    btnOpenSettings: document.getElementById("btnOpenSettings"),
    btnSaveSettings: document.getElementById("btnSaveSettings"),
    btnOpenPurgeModal: document.getElementById("btnOpenPurgeModal"),
    purgeConfirmModal: document.getElementById("purgeConfirmModal"),
    chkPurgeTexts: document.getElementById("chkPurgeTexts"),
    chkPurgeFiles: document.getElementById("chkPurgeFiles"),
    chkPurgeClipboard: document.getElementById("chkPurgeClipboard"),
    btnConfirmPurge: document.getElementById("btnConfirmPurge"),
    settingRetention: document.getElementById("settingRetention"),
    settingMaxFileSize: document.getElementById("settingMaxFileSize"),
    settingTheme: document.getElementById("settingTheme"),
    settingPin: document.getElementById("settingPin"),

    // Updates
    headerUpdatePill: document.getElementById("headerUpdatePill"),
    headerUpdatePillText: document.getElementById("headerUpdatePillText"),
    updateModal: document.getElementById("updateModal"),
    updateModalCurrentVer: document.getElementById("updateModalCurrentVer"),
    updateModalLatestVer: document.getElementById("updateModalLatestVer"),
    updateModalNotes: document.getElementById("updateModalNotes"),
    updateModalNotesSection: document.getElementById("updateModalNotesSection"),
    updateModalGithubLink: document.getElementById("updateModalGithubLink"),
    btnApplyUpdateNow: document.getElementById("btnApplyUpdateNow"),
    settingCheckUpdates: document.getElementById("settingCheckUpdates"),
    btnCheckUpdatesNow: document.getElementById("btnCheckUpdatesNow"),
    updateStatusBadge: document.getElementById("updateStatusBadge")
  };

  // ==========================================
  // Helper & Utility Functions
  // ==========================================

  function getOrCreateClientId() {
    let cid = localStorage.getItem("lanshare_client_id");
    if (!cid) {
      cid = "client_" + Math.random().toString(36).substring(2, 9) + Date.now().toString(36);
      localStorage.setItem("lanshare_client_id", cid);
    }
    return cid;
  }

  function getOrCreateDeviceName() {
    let name = localStorage.getItem("lanshare_device_name");
    if (!name) {
      const ua = navigator.userAgent;
      if (/Windows/i.test(ua)) name = "Windows PC";
      else if (/iPhone|iPad|iPod/i.test(ua)) name = "Apple Device";
      else if (/Android/i.test(ua)) name = "Android Device";
      else if (/Macintosh|Mac OS/i.test(ua)) name = "MacBook";
      else if (/Linux/i.test(ua)) name = "Linux Host";
      else name = "LAN Peer";
      localStorage.setItem("lanshare_device_name", name);
    }
    return name;
  }

  function formatBytes(bytes) {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB", "TB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + " " + sizes[i];
  }

  function formatTime(isoString) {
    if (!isoString) return "";
    try {
      const d = new Date(isoString);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch {
      return "";
    }
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    el.toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateX(100%)";
      toast.style.transition = "all 0.25s ease";
      setTimeout(() => toast.remove(), 250);
    }, 2500);
  }

  async function copyTextToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        showToast("Copied to clipboard!", "success");
        return true;
      } catch (err) {
        // Fall back to execCommand if writeText fails
      }
    }

    // Fallback for non-HTTPS local IPs (including Android & iOS mobile browsers)
    try {
      const textArea = document.createElement("textarea");
      textArea.value = text;
      textArea.setAttribute("readonly", "");
      textArea.style.position = "fixed";
      textArea.style.top = "0";
      textArea.style.left = "0";
      textArea.style.width = "2em";
      textArea.style.height = "2em";
      textArea.style.padding = "0";
      textArea.style.border = "none";
      textArea.style.outline = "none";
      textArea.style.boxShadow = "none";
      textArea.style.background = "transparent";
      textArea.style.fontSize = "16px";
      textArea.style.opacity = "0.01";
      document.body.appendChild(textArea);

      textArea.focus();
      textArea.select();
      textArea.setSelectionRange(0, text.length);

      const successful = document.execCommand("copy");
      document.body.removeChild(textArea);

      if (successful) {
        showToast("Copied to clipboard!", "success");
        return true;
      }
    } catch (err) {
      // execCommand failed
    }

    // Secondary fallback: if direct copy is blocked by the mobile browser on HTTP,
    // select the text in the active box so user can tap native "Copy" popup
    if (el.clipboardInput && el.clipboardInput.value === text) {
      el.clipboardInput.focus();
      el.clipboardInput.select();
      showToast("Tap 'Copy' in the selection popup", "info");
      return false;
    }

    showToast("Failed to copy to clipboard", "error");
    return false;
  }

  async function copyImageToClipboard(imageUrl) {
    try {
      if (!navigator.clipboard || !window.ClipboardItem) {
        throw new Error("ClipboardItem API not supported");
      }
      const response = await fetch(imageUrl);
      const blob = await response.blob();
      
      // Ensure PNG blob for ClipboardItem compatibility
      const pngBlob = blob.type === "image/png" ? blob : await convertBlobToPng(blob);
      await navigator.clipboard.write([
        new ClipboardItem({ "image/png": pngBlob })
      ]);
      showToast("Image copied to clipboard!", "success");
    } catch (err) {
      showToast("Image copying not supported in this browser. Use Download.", "error");
    }
  }

  function convertBlobToPng(blob) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = img.width;
        canvas.height = img.height;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0);
        canvas.toBlob((pngBlob) => {
          if (pngBlob) resolve(pngBlob);
          else reject(new Error("Canvas conversion failed"));
        }, "image/png");
      };
      img.onerror = reject;
      img.src = URL.createObjectURL(blob);
    });
  }

  // ==========================================
  // WebSocket Manager & Sync Engine
  // ==========================================

  function initWebSocket() {
    if (ws) {
      try { ws.close(); } catch {}
    }

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws?client_id=${encodeURIComponent(state.clientId)}&device_name=${encodeURIComponent(state.deviceName)}`;

    el.statusBadge.className = "status-badge connecting";
    el.statusText.textContent = "CONNECTING";

    ws = new WebSocket(wsUrl);

    ws.onopen = function () {
      state.isWsConnected = true;
      reconnectAttempts = 0;
      el.statusBadge.className = "status-badge";
      el.statusText.textContent = "ONLINE";
      console.log("[LANShare] WebSocket connected");
    };

    ws.onmessage = function (event) {
      try {
        const msg = JSON.parse(event.data);
        handleServerEvent(msg.type, msg.data);
      } catch (err) {
        console.error("[LANShare] Error parsing WS message:", err);
      }
    };

    ws.onclose = function () {
      state.isWsConnected = false;
      el.statusBadge.className = "status-badge offline";
      el.statusText.textContent = "OFFLINE";
      scheduleReconnect();
    };

    ws.onerror = function (err) {
      console.warn("[LANShare] WebSocket error:", err);
      ws.close();
    };
  }

  function scheduleReconnect() {
    if (reconnectTimeout) clearTimeout(reconnectTimeout);
    reconnectAttempts++;
    const delay = Math.min(1000 * Math.pow(1.5, reconnectAttempts), 10000);
    reconnectTimeout = setTimeout(() => {
      console.log(`[LANShare] Attempting reconnect #${reconnectAttempts}...`);
      initWebSocket();
      fetchInitialState();
    }, delay);
  }

  function handleServerEvent(type, data) {
    switch (type) {
      case "connection_established":
        if (data.lan_info) updateLanInfo(data.lan_info);
        if (data.devices) updateConnectedDevices(data.devices);
        break;

      case "device_connected":
      case "device_disconnected":
      case "device_updated":
        if (data.devices) updateConnectedDevices(data.devices);
        break;

      case "text_created":
        addOrUpdateTextInState(data);
        renderTexts();
        break;

      case "text_updated":
        addOrUpdateTextInState(data);
        updateTextCardInDOM(data);
        break;

      case "text_deleted":
        removeTextFromState(data.id);
        renderTexts();
        break;

      case "text_reordered":
        fetchTexts();
        break;

      case "clipboard_updated":
        state.clipboard = data;
        renderClipboard();
        break;

      case "clipboard_cleared":
        state.clipboard = { content: "", content_type: "text", image_file_id: null };
        renderClipboard();
        break;

      case "file_uploaded":
      case "image_uploaded":
        fetchFiles();
        break;

      case "file_renamed":
        updateFileInState(data);
        renderFilesAndImages();
        if (state.currentLightboxFileId === data.id) {
          el.btnLightboxDownload.setAttribute("download", data.original_name);
        }
        showToast(`File renamed to "${data.original_name}"`, "info");
        break;

      case "file_deleted":
        removeFileFromState(data.id, data.file_type);
        renderFilesAndImages();
        break;

      case "texts_purged":
        state.texts = [];
        renderTexts();
        showToast("All shared texts were cleared", "info");
        break;

      case "files_purged":
        state.files = [];
        state.images = [];
        renderFilesAndImages();
        showToast("All files and images were cleared", "info");
        break;

      case "update_available":
        displayUpdateAlert(data);
        break;

      case "settings_updated":
        if (data.theme) {
          document.documentElement.setAttribute("data-theme", data.theme);
          localStorage.setItem("lanshare_theme", data.theme);
          if (el.settingTheme) el.settingTheme.value = data.theme;
        }
        if (data.check_for_updates !== undefined && el.settingCheckUpdates) {
          el.settingCheckUpdates.checked = !!data.check_for_updates;
        }
        break;
    }
  }

  // ==========================================
  // Data Fetching & Sync
  // ==========================================

  async function fetchInitialState() {
    try {
      const [statusRes, textsRes, filesRes, clipRes] = await Promise.all([
        fetch("/api/status").then(r => r.json()),
        fetch("/api/texts").then(r => r.json()),
        fetch("/api/files").then(r => r.json()),
        fetch("/api/clipboard").then(r => r.json())
      ]);

      updateLanInfo(statusRes);
      if (statusRes.devices) updateConnectedDevices(statusRes.devices);
      if (statusRes.config) {
        if (statusRes.config.theme) {
          document.documentElement.setAttribute("data-theme", statusRes.config.theme);
          localStorage.setItem("lanshare_theme", statusRes.config.theme);
          if (el.settingTheme) el.settingTheme.value = statusRes.config.theme;
        }
        if (statusRes.config.retention_hours !== undefined && el.settingRetention) {
          el.settingRetention.value = statusRes.config.retention_hours;
        }
        if (statusRes.config.max_file_size_mb !== undefined && el.settingMaxFileSize) {
          el.settingMaxFileSize.value = statusRes.config.max_file_size_mb;
        }
        if (statusRes.config.check_for_updates !== undefined && el.settingCheckUpdates) {
          el.settingCheckUpdates.checked = !!statusRes.config.check_for_updates;
        }
      }

      state.texts = textsRes || [];
      renderTexts();

      splitFilesAndImages(filesRes || []);
      renderFilesAndImages();

      state.clipboard = clipRes || { content: "", content_type: "text", image_file_id: null };
      renderClipboard();

      // Check update status if enabled
      if (!statusRes.config || statusRes.config.check_for_updates !== false) {
        fetchUpdateStatus(false);
      }
    } catch (err) {
      console.warn("[LANShare] Failed to fetch state:", err);
    }
  }

  async function fetchTexts() {
    try {
      const texts = await fetch("/api/texts").then(r => r.json());
      state.texts = texts || [];
      renderTexts();
    } catch {}
  }

  async function fetchFiles() {
    try {
      const files = await fetch("/api/files").then(r => r.json());
      splitFilesAndImages(files || []);
      renderFilesAndImages();
    } catch {}
  }

  function splitFilesAndImages(items) {
    state.files = items.filter(f => f.file_type === "file");
    state.images = items.filter(f => f.file_type === "image");
  }

  function addOrUpdateTextInState(item) {
    const idx = state.texts.findIndex(t => t.id === item.id);
    if (idx >= 0) state.texts[idx] = item;
    else state.texts.unshift(item);
    sortTextsInState();
  }

  function removeTextFromState(id) {
    state.texts = state.texts.filter(t => t.id !== id);
  }

  function removeFileFromState(id, type) {
    if (type === "image") {
      state.images = state.images.filter(i => i.id !== id);
    } else {
      state.files = state.files.filter(f => f.id !== id);
    }
  }

  function updateFileInState(item) {
    if (item.file_type === "image") {
      const idx = state.images.findIndex(i => i.id === item.id);
      if (idx >= 0) state.images[idx] = item;
      else state.images.unshift(item);
    } else {
      const idx = state.files.findIndex(f => f.id === item.id);
      if (idx >= 0) state.files[idx] = item;
      else state.files.unshift(item);
    }
  }

  function sortTextsInState() {
    state.texts.sort((a, b) => {
      if (a.is_pinned !== b.is_pinned) return b.is_pinned - a.is_pinned;
      if (a.order_index !== b.order_index) return a.order_index - b.order_index;
      return new Date(b.updated_at) - new Date(a.updated_at);
    });
  }

  function updateLanInfo(info) {
    state.serverInfo = info;
    const lanUrl = info.lan_url || `http://${info.primary_ip}:${info.port}`;
    const cleanDisplay = lanUrl.replace(/^https?:\/\//, "");

    el.headerLanUrl.textContent = cleanDisplay;

    // Render QR Code
    renderQrCode(lanUrl);

    // Render LAN IP chips
    el.lanUrlChips.innerHTML = "";
    const urls = info.all_urls && info.all_urls.length > 0 ? info.all_urls : [lanUrl];
    urls.forEach(url => {
      const chip = document.createElement("div");
      chip.className = "url-chip";
      chip.textContent = url;
      chip.title = "Click to copy URL";
      chip.onclick = () => copyTextToClipboard(url);
      el.lanUrlChips.appendChild(chip);
    });
  }

  function renderQrCode(url) {
    if (!el.qrCodeContainer || typeof QRCode === "undefined") return;
    el.qrCodeContainer.innerHTML = "";
    qrCodeInstance = new QRCode(el.qrCodeContainer, {
      text: url,
      width: 160,
      height: 160,
      colorDark: "#0a0d12",
      colorLight: "#ffffff"
    });
  }

  function updateConnectedDevices(devices) {
    state.devices = devices || [];
    const count = state.devices.length;
    el.deviceCountText.textContent = `${count} ${count === 1 ? 'device' : 'devices'}`;
    
    // Render list in modal
    el.connectedDevicesList.innerHTML = "";
    state.devices.forEach(d => {
      const row = document.createElement("div");
      row.style.display = "flex";
      row.style.alignItems = "center";
      row.style.justifyContent = "space-between";
      row.style.padding = "0.4rem 0.6rem";
      row.style.background = "var(--bg-card)";
      row.style.borderRadius = "var(--radius-sm)";
      row.style.fontSize = "0.8rem";
      row.style.fontFamily = "var(--font-mono)";

      const isMe = d.client_id === state.clientId;
      row.innerHTML = `
        <span style="color: ${isMe ? 'var(--accent-cyan)' : 'var(--text-primary)'}">
          ● ${escapeHtml(d.device_name)} ${isMe ? '(You)' : ''}
        </span>
        <span style="color: var(--text-muted)">${escapeHtml(d.ip)}</span>
      `;
      el.connectedDevicesList.appendChild(row);
    });
  }

  // ==========================================
  // Clipboard UI & Actions
  // ==========================================

  function renderClipboard() {
    const cb = state.clipboard;
    if (cb.content_type === "image" && cb.image_file_id) {
      el.clipboardInput.style.display = "none";
      el.clipboardImagePreview.style.display = "flex";
      el.clipboardImgTag.src = `/api/images/${cb.image_file_id}/preview`;
    } else {
      el.clipboardImagePreview.style.display = "none";
      el.clipboardInput.style.display = "block";
      // Avoid overwriting if user is actively focused and typing
      if (document.activeElement !== el.clipboardInput) {
        el.clipboardInput.value = cb.content || "";
      }
    }
    el.clipboardTime.textContent = cb.updated_at ? `Synced ${formatTime(cb.updated_at)}` : "Ready";
  }

  function handleClipboardInput() {
    const content = el.clipboardInput.value;
    clearTimeout(state.debounceTimers["clipboard"]);
    state.debounceTimers["clipboard"] = setTimeout(async () => {
      try {
        const res = await fetch("/api/clipboard", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            content: content,
            content_type: "text",
            image_file_id: null,
            client_id: state.clientId
          })
        });
        const data = await res.json();
        state.clipboard = data;
        el.clipboardTime.textContent = `Synced ${formatTime(data.updated_at)}`;
      } catch (err) {
        console.error("Clipboard sync error:", err);
      }
    }, 250);
  }

  async function clearClipboard() {
    try {
      await fetch(`/api/clipboard?client_id=${state.clientId}`, { method: "DELETE" });
      state.clipboard = { content: "", content_type: "text", image_file_id: null };
      el.clipboardInput.value = "";
      renderClipboard();
      showToast("Shared clipboard cleared", "info");
    } catch {
      showToast("Failed to clear clipboard", "error");
    }
  }

  async function pasteFromDevice() {
    if (navigator.clipboard && navigator.clipboard.readText && window.isSecureContext) {
      try {
        const text = await navigator.clipboard.readText();
        if (text) {
          el.clipboardInput.value = text;
          handleClipboardInput();
          showToast("Pasted from device to shared clipboard!", "success");
          return;
        }
      } catch (err) {
        // Fall through to guide user
      }
    }

    // Fallback when clipboard read is blocked by browser (HTTP LAN or permission denied)
    if (el.clipboardInput) {
      el.clipboardInput.focus();
      const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
      if (isMobile) {
        showToast("Tap & hold inside the box, then tap 'Paste'", "info");
      } else {
        showToast("Browser blocked clipboard read. Press Ctrl+V inside the box.", "info");
      }
    }
  }

  async function uploadAndSetClipboardImage(blobOrFile, mimeType) {
    try {
      const ext = (mimeType && mimeType.split("/")[1]) || "png";
      const filename = blobOrFile.name || `clipboard_image_${Date.now()}.${ext}`;
      const file = new File([blobOrFile], filename, { type: mimeType || "image/png" });

      const formData = new FormData();
      formData.append("file", file);
      formData.append("client_id", state.clientId);

      showToast("Uploading clipboard image...", "info");

      const res = await fetch("/api/upload", {
        method: "POST",
        body: formData
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Upload failed");
      }

      const uploaded = await res.json();

      // Update shared clipboard to display this image
      const clipRes = await fetch("/api/clipboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          content: "",
          content_type: "image",
          image_file_id: uploaded.id,
          client_id: state.clientId
        })
      });

      if (!clipRes.ok) {
        throw new Error("Failed to set shared clipboard");
      }

      const data = await clipRes.json();
      state.clipboard = data;
      renderClipboard();
      fetchFiles();
      showToast("Clipboard image shared to all devices!", "success");
      return true;
    } catch (err) {
      showToast(`Image share failed: ${err.message}`, "error");
      return false;
    }
  }

  async function pasteImageFromDevice() {
    // 1. Try modern Async Clipboard API to read clipboard image directly
    if (navigator.clipboard && navigator.clipboard.read) {
      try {
        const items = await navigator.clipboard.read();
        let foundBlob = null;
        let foundMime = null;

        for (const item of items) {
          const imgType = item.types.find(t => t.startsWith("image/"));
          if (imgType) {
            foundBlob = await item.getType(imgType);
            foundMime = imgType;
            break;
          }
        }

        if (foundBlob) {
          await uploadAndSetClipboardImage(foundBlob, foundMime);
          return;
        } else {
          showToast("No image found on your clipboard. Copy a screenshot or image first!", "warning");
          return;
        }
      } catch (err) {
        console.warn("navigator.clipboard.read unavailable or permission denied:", err);
      }
    }

    // 2. Fallback when browser blocks programmatic clipboard read (e.g. mobile HTTP without flags):
    // Directly trigger Android / device photo picker right to Recent Screenshots / Photos
    if (el.clipboardImagePicker) {
      showToast("Select recent screenshot/image to share", "info");
      el.clipboardImagePicker.click();
    } else {
      showToast("Direct clipboard reading requires HTTPS or Chrome flags.", "error");
    }
  }

  // ==========================================
  // Shared Text UI & Actions
  // ==========================================

  function renderTexts() {
    const filtered = filterItems(state.texts, ["title", "content"]);
    el.textCountBadge.textContent = state.texts.length;
    el.tabCountText.textContent = state.texts.length;

    if (filtered.length === 0) {
      el.textGrid.innerHTML = "";
      el.textEmpty.style.display = "block";
      return;
    }

    el.textEmpty.style.display = "none";
    el.textGrid.innerHTML = "";

    filtered.forEach(item => {
      const card = createTextCardElement(item);
      el.textGrid.appendChild(card);
    });
  }

  function createTextCardElement(item) {
    const card = document.createElement("div");
    card.className = `text-card ${item.is_pinned ? 'pinned' : ''}`;
    card.id = `text-card-${item.id}`;

    card.innerHTML = `
      <div class="text-card-header">
        <input type="text" class="text-card-title" value="${escapeHtml(item.title)}" placeholder="Note Title" data-id="${item.id}">
        <span class="text-card-meta">${formatTime(item.updated_at)}</span>
      </div>
      <textarea class="text-card-body" placeholder="Write shared text..." data-id="${item.id}">${escapeHtml(item.content)}</textarea>
      <div class="text-card-actions">
        <div class="text-card-btn-group">
          <button class="btn btn-primary btn-sm btn-copy-text" data-id="${item.id}">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
            COPY
          </button>
          <button class="btn ${item.is_pinned ? 'btn-emerald' : 'btn-secondary'} btn-sm btn-pin-text" data-id="${item.id}">
            ${item.is_pinned ? '★ PINNED' : '☆ PIN'}
          </button>
        </div>
        <button class="btn btn-danger btn-sm btn-delete-text" data-id="${item.id}">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
        </button>
      </div>
    `;

    // Event listeners
    const titleInput = card.querySelector(".text-card-title");
    const bodyTextarea = card.querySelector(".text-card-body");
    const btnCopy = card.querySelector(".btn-copy-text");
    const btnPin = card.querySelector(".btn-pin-text");
    const btnDelete = card.querySelector(".btn-delete-text");

    titleInput.addEventListener("input", () => debounceTextUpdate(item.id, titleInput.value, bodyTextarea.value));
    bodyTextarea.addEventListener("input", () => debounceTextUpdate(item.id, titleInput.value, bodyTextarea.value));

    btnCopy.addEventListener("click", () => copyTextToClipboard(bodyTextarea.value));
    btnPin.addEventListener("click", () => togglePinText(item.id, !item.is_pinned));
    btnDelete.addEventListener("click", () => deleteText(item.id));

    return card;
  }

  function updateTextCardInDOM(item) {
    const card = document.getElementById(`text-card-${item.id}`);
    if (!card) {
      renderTexts();
      return;
    }

    const titleInput = card.querySelector(".text-card-title");
    const bodyTextarea = card.querySelector(".text-card-body");
    const metaSpan = card.querySelector(".text-card-meta");
    const btnPin = card.querySelector(".btn-pin-text");

    // Only update contents if not actively typing in them
    if (document.activeElement !== titleInput && titleInput.value !== item.title) {
      titleInput.value = item.title;
    }
    if (document.activeElement !== bodyTextarea && bodyTextarea.value !== item.content) {
      bodyTextarea.value = item.content;
    }

    metaSpan.textContent = formatTime(item.updated_at);
    if (item.is_pinned) {
      card.classList.add("pinned");
      btnPin.className = "btn btn-emerald btn-sm btn-pin-text";
      btnPin.textContent = "★ PINNED";
    } else {
      card.classList.remove("pinned");
      btnPin.className = "btn btn-secondary btn-sm btn-pin-text";
      btnPin.textContent = "☆ PIN";
    }
  }

  function debounceTextUpdate(id, title, content) {
    clearTimeout(state.debounceTimers[id]);
    state.debounceTimers[id] = setTimeout(async () => {
      try {
        const res = await fetch(`/api/texts/${id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: title,
            content: content,
            client_id: state.clientId
          })
        });
        const updated = await res.json();
        addOrUpdateTextInState(updated);
      } catch (err) {
        console.error("Error updating text:", err);
      }
    }, 250);
  }

  async function createNewText() {
    try {
      const res = await fetch("/api/texts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: "New Note",
          content: "",
          is_pinned: false,
          client_id: state.clientId
        })
      });
      const newItem = await res.json();
      addOrUpdateTextInState(newItem);
      renderTexts();
      
      // Focus new textarea
      setTimeout(() => {
        const newCard = document.getElementById(`text-card-${newItem.id}`);
        if (newCard) {
          const ta = newCard.querySelector(".text-card-body");
          if (ta) ta.focus();
        }
      }, 50);
    } catch {
      showToast("Failed to create new text note", "error");
    }
  }

  async function togglePinText(id, isPinned) {
    try {
      const res = await fetch(`/api/texts/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          is_pinned: isPinned,
          client_id: state.clientId
        })
      });
      const updated = await res.json();
      addOrUpdateTextInState(updated);
      renderTexts();
    } catch {
      showToast("Failed to toggle pin", "error");
    }
  }

  async function deleteText(id) {
    try {
      await fetch(`/api/texts/${id}?client_id=${state.clientId}`, { method: "DELETE" });
      removeTextFromState(id);
      renderTexts();
      showToast("Text note deleted", "info");
    } catch {
      showToast("Failed to delete note", "error");
    }
  }

  // ==========================================
  // Images & Files UI & Actions
  // ==========================================

  function renderFilesAndImages() {
    renderImages();
    renderFiles();
  }

  function renderImages() {
    const filtered = filterItems(state.images, ["original_name"]);
    el.imageCountBadge.textContent = state.images.length;
    el.tabCountImages.textContent = state.images.length;

    if (filtered.length === 0) {
      el.imageGrid.innerHTML = "";
      el.imageEmpty.style.display = "block";
      return;
    }

    el.imageEmpty.style.display = "none";
    el.imageGrid.innerHTML = "";

    filtered.forEach(img => {
      const card = document.createElement("div");
      const isNew = state.recentlyUploadedIds.has(img.id);
      card.className = `image-card ${isNew ? 'just-uploaded' : ''}`;
      const previewUrl = `/api/images/${img.id}/preview`;
      const downloadUrl = `/api/files/${img.id}/download`;

      card.innerHTML = `
        <div class="image-thumb-container" data-id="${img.id}">
          <img class="image-thumb" src="${previewUrl}" alt="${escapeHtml(img.original_name)}" loading="lazy">
        </div>
        <div class="image-info">
          <div class="image-filename" title="Click to rename: ${escapeHtml(img.original_name)}">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="opacity: 0.7; flex-shrink: 0;"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            <span style="overflow: hidden; text-overflow: ellipsis;">${escapeHtml(img.original_name)}</span>
          </div>
          <div class="image-meta">${formatBytes(img.size_bytes)} • ${formatTime(img.created_at)}</div>
          <div class="image-actions">
            <button class="btn btn-secondary btn-sm btn-rename-img" data-id="${img.id}" title="Rename this image">RENAME</button>
            <button class="btn btn-primary btn-sm btn-copy-img" data-url="${previewUrl}">COPY</button>
            <a href="${downloadUrl}" download="${escapeHtml(img.original_name)}" class="btn btn-secondary btn-sm" title="Download as ${escapeHtml(img.original_name)}">DL</a>
            <button class="btn btn-danger btn-sm btn-del-img" data-id="${img.id}" title="Delete image">✕</button>
          </div>
        </div>
      `;

      card.querySelector(".image-thumb-container").onclick = () => openLightbox(img.id, previewUrl, downloadUrl, img.original_name);
      card.querySelector(".image-filename").onclick = () => openRenameModal(img.id, img.original_name, "image");
      card.querySelector(".btn-rename-img").onclick = () => openRenameModal(img.id, img.original_name, "image");
      card.querySelector(".btn-copy-img").onclick = () => copyImageToClipboard(previewUrl);
      card.querySelector(".btn-del-img").onclick = () => deleteFile(img.id);

      el.imageGrid.appendChild(card);
    });
  }

  function renderFiles() {
    const filtered = filterItems(state.files, ["original_name"]);
    el.fileCountBadge.textContent = state.files.length;
    el.tabCountFiles.textContent = state.files.length;

    if (filtered.length === 0) {
      el.fileList.innerHTML = "";
      el.fileEmpty.style.display = "block";
      return;
    }

    el.fileEmpty.style.display = "none";
    el.fileList.innerHTML = "";

    filtered.forEach(file => {
      const row = document.createElement("div");
      const isNew = state.recentlyUploadedIds.has(file.id);
      row.className = `file-row ${isNew ? 'just-uploaded' : ''}`;
      const ext = file.original_name.split('.').pop().substring(0, 4).toUpperCase();
      const downloadUrl = `/api/files/${file.id}/download`;

      row.innerHTML = `
        <div class="file-details">
          <div class="file-icon">${escapeHtml(ext)}</div>
          <div class="file-name-meta">
            <div class="file-name" title="Click to rename: ${escapeHtml(file.original_name)}">
              <span style="overflow: hidden; text-overflow: ellipsis;">${escapeHtml(file.original_name)}</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="opacity: 0.7; flex-shrink: 0;"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            </div>
            <div class="file-meta">${formatBytes(file.size_bytes)} • ${formatTime(file.created_at)}</div>
          </div>
        </div>
        <div class="file-row-actions">
          <button class="btn btn-secondary btn-sm btn-rename-file" data-id="${file.id}" title="Rename this file">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            RENAME
          </button>
          <a href="${downloadUrl}" download="${escapeHtml(file.original_name)}" class="btn btn-primary btn-sm" title="Download as ${escapeHtml(file.original_name)}">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>
            DOWNLOAD
          </a>
          <button class="btn btn-danger btn-sm btn-del-file" data-id="${file.id}" title="Delete file">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
          </button>
        </div>
      `;

      row.querySelector(".file-name").onclick = () => openRenameModal(file.id, file.original_name, "file");
      row.querySelector(".btn-rename-file").onclick = () => openRenameModal(file.id, file.original_name, "file");
      row.querySelector(".btn-del-file").onclick = () => deleteFile(file.id);
      el.fileList.appendChild(row);
    });
  }

  async function deleteFile(id) {
    try {
      await fetch(`/api/files/${id}?client_id=${state.clientId}`, { method: "DELETE" });
      removeFileFromState(id, "file");
      removeFileFromState(id, "image");
      renderFilesAndImages();
      showToast("Deleted file", "info");
    } catch {
      showToast("Failed to delete file", "error");
    }
  }

  // ==========================================
  // Uploads, Drag & Drop, Paste Interceptor
  // ==========================================

  async function uploadFiles(fileList) {
    if (!fileList || fileList.length === 0) return;

    for (let i = 0; i < fileList.length; i++) {
      const file = fileList[i];
      const formData = new FormData();
      formData.append("file", file);
      formData.append("client_id", state.clientId);

      showToast(`Uploading ${file.name}...`, "info");

      try {
        const res = await fetch("/api/upload", {
          method: "POST",
          body: formData
        });

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || "Upload failed");
        }

        const uploaded = await res.json();
        state.recentlyUploadedIds.add(uploaded.id);
        setTimeout(() => state.recentlyUploadedIds.delete(uploaded.id), 5000);
        showToast(`Uploaded ${uploaded.original_name}`, "success");
      } catch (err) {
        showToast(`Upload failed: ${err.message}`, "error");
      }
    }

    fetchFiles();
  }

  function setupDragAndDrop() {
    let dragCounter = 0;

    window.addEventListener("dragenter", (e) => {
      e.preventDefault();
      dragCounter++;
      el.dragOverlay.classList.add("active");
    });

    window.addEventListener("dragleave", (e) => {
      e.preventDefault();
      dragCounter--;
      if (dragCounter <= 0) {
        dragCounter = 0;
        el.dragOverlay.classList.remove("active");
      }
    });

    window.addEventListener("dragover", (e) => {
      e.preventDefault();
    });

    window.addEventListener("drop", (e) => {
      e.preventDefault();
      dragCounter = 0;
      el.dragOverlay.classList.remove("active");
      if (e.dataTransfer && e.dataTransfer.files) {
        uploadFiles(e.dataTransfer.files);
      }
    });

    // Dropzone click & drag
    el.dropzone.onclick = () => el.filePickerInput.click();
    el.filePickerInput.onchange = () => {
      if (el.filePickerInput.files) uploadFiles(el.filePickerInput.files);
    };
  }

  function setupGlobalPaste() {
    window.addEventListener("paste", async (e) => {
      // If user is typing in a textarea or text input, let default text paste work
      const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : "";
      const isInput = activeTag === "input" || activeTag === "textarea";

      const items = (e.clipboardData || e.originalEvent.clipboardData).items;
      let hasFile = false;

      for (let item of items) {
        if (item.kind === "file") {
          hasFile = true;
          const file = item.getAsFile();
          if (file) {
            e.preventDefault();
            if (file.type.startsWith("image/")) {
              uploadAndSetClipboardImage(file, file.type);
            } else {
              const filename = file.name || `pasted_file_${Date.now()}`;
              const namedFile = new File([file], filename, { type: file.type });
              uploadFiles([namedFile]);
            }
          }
        }
      }

      // If text pasted outside input fields, send to shared clipboard
      if (!hasFile && !isInput) {
        const text = (e.clipboardData || window.clipboardData).getData('text');
        if (text) {
          e.preventDefault();
          el.clipboardInput.value = text;
          handleClipboardInput();
          showToast("Pasted text to shared clipboard", "success");
        }
      }
    });
  }

  // ==========================================
  // Filtering, Search & Tabs
  // ==========================================

  function filterItems(list, fields) {
    if (!state.searchQuery) return list;
    const query = state.searchQuery.toLowerCase();
    return list.filter(item => {
      return fields.some(f => item[f] && item[f].toLowerCase().includes(query));
    });
  }

  function setupSearchAndTabs() {
    el.searchInput.addEventListener("input", (e) => {
      state.searchQuery = e.target.value.trim();
      renderTexts();
      renderFilesAndImages();
    });

    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.onclick = () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        state.activeTab = btn.dataset.tab;
        applyTabFilter(state.activeTab);
      };
    });
  }

  function applyTabFilter(tab) {
    const sections = {
      clipboard: document.getElementById("section-clipboard"),
      text: document.getElementById("section-text"),
      images: document.getElementById("section-images"),
      files: document.getElementById("section-files"),
      connect: document.getElementById("section-connect")
    };

    if (tab === "all") {
      Object.values(sections).forEach(s => s && (s.style.display = "block"));
    } else {
      Object.entries(sections).forEach(([key, s]) => {
        if (s) s.style.display = key === tab ? "block" : "none";
      });
    }
  }

  // ==========================================
  // Modals & Lightbox
  // ==========================================

  function openLightbox(fileId, previewUrl, downloadUrl, originalName) {
    state.currentLightboxFileId = fileId;
    el.lightboxImg.src = previewUrl;
    el.btnLightboxDownload.href = downloadUrl;
    el.btnLightboxDownload.setAttribute("download", originalName || "");
    el.lightboxModal.classList.add("active");
  }

  function openRenameModal(fileId, currentName, fileType) {
    state.currentRenameFileId = fileId;
    state.currentRenameFileType = fileType;
    state.currentRenameOriginalName = currentName;

    el.renameModalTitle.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
      <span>RENAME ${fileType.toUpperCase()}</span>
    `;

    const ext = currentName.includes(".") ? "." + currentName.split(".").pop() : "";
    el.renameExtensionHint.textContent = ext 
      ? `Original extension (${ext}) will be preserved automatically if not typed.` 
      : "Enter a filename.";

    el.renameInput.value = currentName;
    el.renameModal.classList.add("active");

    setTimeout(() => {
      el.renameInput.focus();
      const dotIdx = currentName.lastIndexOf(".");
      if (dotIdx > 0) {
        el.renameInput.setSelectionRange(0, dotIdx);
      } else {
        el.renameInput.select();
      }
    }, 60);
  }

  async function submitRename() {
    const fileId = state.currentRenameFileId;
    if (!fileId) return;

    const newName = el.renameInput.value.trim();
    if (!newName) {
      showToast("Please enter a valid filename", "error");
      return;
    }

    try {
      const res = await fetch(`/api/files/${fileId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newName,
          client_id: state.clientId
        })
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Rename failed");
      }

      const updated = await res.json();
      updateFileInState(updated);
      renderFilesAndImages();

      // If Lightbox is open for this file, update its download link
      if (state.currentLightboxFileId === fileId) {
        el.btnLightboxDownload.href = `/api/files/${fileId}/download`;
        el.btnLightboxDownload.setAttribute("download", updated.original_name);
      }

      el.renameModal.classList.remove("active");
      showToast(`Renamed to "${updated.original_name}"`, "success");
    } catch (err) {
      showToast(`Rename failed: ${err.message}`, "error");
    }
  }

  // ==========================================
  // Software Updates
  // ==========================================

  function displayUpdateAlert(info) {
    if (!info) return;

    if (info.update_available) {
      if (el.headerUpdatePill) {
        el.headerUpdatePill.classList.remove("hidden");
        if (el.headerUpdatePillText) {
          el.headerUpdatePillText.textContent = info.latest_version
            ? `UPDATE AVAILABLE (${info.latest_version})`
            : "UPDATE AVAILABLE";
        }
      }
      if (el.updateModalCurrentVer) {
        el.updateModalCurrentVer.textContent = info.current_version ? `v${info.current_version}` : "v1.0.0";
      }
      if (el.updateModalLatestVer) {
        el.updateModalLatestVer.textContent = info.latest_version
          ? (info.latest_version.startsWith("v") ? info.latest_version : `v${info.latest_version}`)
          : "v...";
      }
      if (el.updateModalNotes) {
        el.updateModalNotes.textContent = info.release_notes || "A new update is ready for LANShare. Click Install Update Now to automatically apply.";
      }
      if (el.updateModalGithubLink && info.release_url) {
        el.updateModalGithubLink.href = info.release_url;
      }
      if (el.updateStatusBadge) {
        el.updateStatusBadge.textContent = `${info.latest_version} available`;
        el.updateStatusBadge.style.color = "var(--accent-red)";
      }
    } else {
      if (el.headerUpdatePill) {
        el.headerUpdatePill.classList.add("hidden");
      }
      if (el.updateStatusBadge) {
        el.updateStatusBadge.textContent = `Up to date (v${info.current_version || "1.0.0"})`;
        el.updateStatusBadge.style.color = "var(--accent-emerald)";
      }
    }
  }

  async function fetchUpdateStatus(force = false) {
    try {
      if (force && el.btnCheckUpdatesNow) {
        el.btnCheckUpdatesNow.disabled = true;
        if (el.updateStatusBadge) {
          el.updateStatusBadge.textContent = "Checking...";
          el.updateStatusBadge.style.color = "var(--text-muted)";
        }
      }

      const url = force ? "/api/updates/check" : "/api/updates/status";
      const method = force ? "POST" : "GET";
      const res = await fetch(url, { method });
      const data = await res.json();

      displayUpdateAlert(data);

      if (force) {
        if (data.update_available) {
          showToast(`Update ${data.latest_version} is available!`, "info");
          if (el.updateModal) el.updateModal.classList.add("active");
        } else if (data.error) {
          showToast(`Update check: ${data.error}`, "warning");
        } else {
          showToast(`LANShare is up to date! (v${data.current_version || "1.0.0"})`, "success");
        }
      }
    } catch (err) {
      console.warn("[LANShare] Update check failed:", err);
      if (force) {
        showToast("Could not contact update server", "error");
        if (el.updateStatusBadge) {
          el.updateStatusBadge.textContent = "Check failed";
          el.updateStatusBadge.style.color = "var(--accent-red)";
        }
      }
    } finally {
      if (force && el.btnCheckUpdatesNow) {
        el.btnCheckUpdatesNow.disabled = false;
      }
    }
  }

  async function applyUpdateNow() {
    try {
      if (el.btnApplyUpdateNow) {
        el.btnApplyUpdateNow.disabled = true;
        el.btnApplyUpdateNow.textContent = "LAUNCHING UPDATER...";
      }

      const res = await fetch("/api/updates/apply", { method: "POST" });
      const data = await res.json();

      if (res.ok) {
        showToast(data.message || "LANShare Updater has been launched!", "success");
        if (el.updateModal) el.updateModal.classList.remove("active");
      } else {
        showToast(data.detail || "Failed to trigger update launcher", "error");
        if (el.btnApplyUpdateNow) {
          el.btnApplyUpdateNow.disabled = false;
          el.btnApplyUpdateNow.textContent = "INSTALL UPDATE NOW";
        }
      }
    } catch (err) {
      showToast("Error triggering updater: " + err.message, "error");
      if (el.btnApplyUpdateNow) {
        el.btnApplyUpdateNow.disabled = false;
        el.btnApplyUpdateNow.textContent = "INSTALL UPDATE NOW";
      }
    }
  }

  function setupModals() {
    // Close modal buttons
    document.querySelectorAll(".btn-close-modal").forEach(btn => {
      btn.onclick = () => {
        document.querySelectorAll(".modal-overlay").forEach(m => m.classList.remove("active"));
      };
    });

    // Device modal
    el.btnOpenDevices.onclick = () => {
      el.myDeviceNameInput.value = state.deviceName;
      el.devicesModal.classList.add("active");
    };

    el.btnSaveDeviceName.onclick = () => {
      const newName = el.myDeviceNameInput.value.trim();
      if (newName) {
        state.deviceName = newName;
        localStorage.setItem("lanshare_device_name", newName);
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "update_device_name", data: { device_name: newName } }));
        }
        showToast("Device name saved", "success");
        el.devicesModal.classList.remove("active");
      }
    };

    // Settings modal
    el.btnOpenSettings.onclick = () => {
      const currentTheme = document.documentElement.getAttribute("data-theme") || localStorage.getItem("lanshare_theme") || "dark";
      if (el.settingTheme) el.settingTheme.value = currentTheme;
      el.settingsModal.classList.add("active");
    };

    // Open purge confirmation modal from settings
    if (el.btnOpenPurgeModal) {
      el.btnOpenPurgeModal.onclick = () => {
        el.settingsModal.classList.remove("active");
        el.purgeConfirmModal.classList.add("active");
      };
    }

    // Confirm Purge button
    if (el.btnConfirmPurge) {
      el.btnConfirmPurge.onclick = async () => {
        const clearTexts = el.chkPurgeTexts.checked;
        const clearFiles = el.chkPurgeFiles.checked;
        const clearClipboard = el.chkPurgeClipboard.checked;

        if (!clearTexts && !clearFiles && !clearClipboard) {
          showToast("Please select at least one item to delete", "info");
          return;
        }

        try {
          const res = await fetch("/api/purge", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              clear_texts: clearTexts,
              clear_files: clearFiles,
              clear_clipboard: clearClipboard,
              client_id: state.clientId
            })
          });

          if (clearTexts) { state.texts = []; renderTexts(); }
          if (clearFiles) { state.files = []; state.images = []; renderFilesAndImages(); }
          if (clearClipboard) { state.clipboard = { content: "", content_type: "text", image_file_id: null }; renderClipboard(); }

          showToast("Selected previous data permanently deleted!", "success");
          el.purgeConfirmModal.classList.remove("active");
        } catch (err) {
          showToast("Failed to delete data", "error");
        }
      };
    }

    el.btnSaveSettings.onclick = async () => {
      const payload = {
        retention_hours: parseInt(el.settingRetention.value, 10),
        max_file_size_mb: parseInt(el.settingMaxFileSize.value, 10),
        theme: el.settingTheme.value,
        check_for_updates: el.settingCheckUpdates ? el.settingCheckUpdates.checked : true
      };
      if (el.settingPin.value) {
        payload.pin = el.settingPin.value;
      }
      try {
        await fetch("/api/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        document.documentElement.setAttribute("data-theme", payload.theme);
        localStorage.setItem("lanshare_theme", payload.theme);
        showToast("Settings updated", "success");
        el.settingsModal.classList.remove("active");
      } catch {
        showToast("Failed to update settings", "error");
      }
    };

    // Updates
    if (el.headerUpdatePill) {
      el.headerUpdatePill.onclick = () => {
        if (el.updateModal) el.updateModal.classList.add("active");
      };
    }

    if (el.btnCheckUpdatesNow) {
      el.btnCheckUpdatesNow.onclick = () => fetchUpdateStatus(true);
    }

    if (el.btnApplyUpdateNow) {
      el.btnApplyUpdateNow.onclick = applyUpdateNow;
    }

    // Lightbox copy
    el.btnLightboxCopy.onclick = () => {
      if (state.currentLightboxFileId) {
        copyImageToClipboard(`/api/images/${state.currentLightboxFileId}/preview`);
      }
    };

    // Lightbox rename
    if (el.btnLightboxRename) {
      el.btnLightboxRename.onclick = () => {
        if (state.currentLightboxFileId) {
          const img = state.images.find(i => i.id === state.currentLightboxFileId);
          if (img) {
            openRenameModal(img.id, img.original_name, "image");
          }
        }
      };
    }

    // Rename confirmation
    if (el.btnConfirmRename) {
      el.btnConfirmRename.onclick = submitRename;
    }

    if (el.renameInput) {
      el.renameInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          submitRename();
        } else if (e.key === "Escape") {
          el.renameModal.classList.remove("active");
        }
      });
    }
  }

  function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
  }

  // ==========================================
  // Initialization
  // ==========================================

  function init() {
    const savedTheme = localStorage.getItem("lanshare_theme");
    if (savedTheme) {
      document.documentElement.setAttribute("data-theme", savedTheme);
      if (el.settingTheme) el.settingTheme.value = savedTheme;
    }
    setupDragAndDrop();
    setupGlobalPaste();
    setupSearchAndTabs();
    setupModals();

    // Clipboard bindings
    el.clipboardInput.addEventListener("input", handleClipboardInput);
    el.clipboardInput.addEventListener("paste", async (e) => {
      const items = (e.clipboardData || window.clipboardData)?.items;
      if (items) {
        for (let item of items) {
          if (item.kind === "file" && item.type.startsWith("image/")) {
            e.preventDefault();
            const file = item.getAsFile();
            if (file) {
              await uploadAndSetClipboardImage(file, file.type);
              return;
            }
          }
        }
      }
    });

    el.btnCopyClipboard.onclick = () => {
      if (state.clipboard.content_type === "image" && state.clipboard.image_file_id) {
        copyImageToClipboard(`/api/images/${state.clipboard.image_file_id}/preview`);
      } else {
        copyTextToClipboard(el.clipboardInput.value);
      }
    };
    el.btnClearClipboard.onclick = clearClipboard;
    el.btnPasteFromDevice.onclick = pasteFromDevice;

    if (el.btnPasteImageFromDevice) {
      el.btnPasteImageFromDevice.onclick = pasteImageFromDevice;
    }

    if (el.clipboardImagePicker) {
      el.clipboardImagePicker.onchange = async () => {
        const file = el.clipboardImagePicker.files && el.clipboardImagePicker.files[0];
        if (file) {
          await uploadAndSetClipboardImage(file, file.type);
        }
        el.clipboardImagePicker.value = "";
      };
    }

    // Text bindings
    el.btnNewText.onclick = createNewText;

    // Header URL copy
    el.lanUrlBadge.onclick = () => copyTextToClipboard(state.serverInfo.lan_url);

    // Initial Load
    fetchInitialState();
    initWebSocket();
  }

  // Start app when DOM ready
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

})();
