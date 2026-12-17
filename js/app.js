// JimmyFlow Main Application Controller
// Connects Shape Palette, File Sidebar, Topbar, Context-Aware Inspector, Search, Modals, and Keyboard Shortcuts.

(function () {
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  const store = new JF.Store();
  let renderer = null;
  let searchMatches = [];
  let searchIdx = 0;
  let selectedTemplate = 'blank';
  let addClickOffset = 0;

  let toastTimer = null;
  function showToast(msg, ms = 2400) {
    const el = $('#toast');
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add('hidden'), ms);
  }

  function hideContextMenu() {
    $('#context-menu').classList.add('hidden');
  }

  function hideAllPopups() {
    hideContextMenu();
    $('#io-menu').classList.add('hidden');
  }

  // ---- Build Shape Palette ----
  function buildShapePalette() {
    const container = $('#shape-palette');
    const categories = [
      { key: 'basic', label: '基本流程圖形' },
      { key: 'data', label: '資料與文件' },
      { key: 'structure', label: '泳道與標註' }
    ];
    container.innerHTML = '';

    for (const cat of categories) {
      const catEl = document.createElement('div');
      catEl.className = 'palette-cat';
      catEl.textContent = cat.label;
      container.appendChild(catEl);

      const grid = document.createElement('div');
      grid.className = 'palette-grid';

      for (const shape of JF.SHAPES.filter(s => s.category === cat.key)) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'shape-item';
        btn.draggable = true;
        btn.title = `拖曳或點擊新增「${shape.name}」`;
        btn.innerHTML = `<svg viewBox="0 0 36 24">${shape.preview}</svg><span>${shape.name}</span>`;

        btn.addEventListener('dragstart', (e) => {
          e.dataTransfer.setData('application/x-jimmyflow-shape', shape.key);
          e.dataTransfer.effectAllowed = 'copy';
        });

        btn.addEventListener('click', () => {
          const center = renderer.getViewportCenterWorld();
          const off = (addClickOffset % 6) * 24;
          addClickOffset++;
          const node = store.addNode(shape.key, center.x + off - 40, center.y + off - 40);
          if (node) {
            setTimeout(() => renderer.startInlineEditNode(node.id), 30);
          }
        });

        grid.appendChild(btn);
      }
      container.appendChild(grid);
    }

    // Populate node-type dropdown in inspector
    const typeSelect = $('#insp-node-type');
    typeSelect.innerHTML = JF.SHAPES.map(s => `<option value="${s.key}">${s.name}</option>`).join('');
  }

  // ---- Build Color Swatches ----
  function buildSwatchGrid(containerSel, colors, onPick) {
    const el = $(containerSel);
    el.innerHTML = '';
    for (const color of colors) {
      const btn = document.createElement('button');
      btn.type = 'button';
      let cls = 'swatch';
      if (color === '') cls += ' none';
      else if (color === 'transparent') cls += ' transparent';
      btn.className = cls;
      btn.dataset.color = color;
      if (color && color !== 'transparent') btn.style.background = color;
      btn.title = color === '' ? '使用主題預設' : (color === 'transparent' ? '透明' : color);
      btn.addEventListener('click', () => onPick(color));
      el.appendChild(btn);
    }
  }

  // ---- Render File List ----
  function renderFilesList() {
    const list = $('#diagrams-list');
    list.innerHTML = '';
    const curId = store.currentDiagram?.id;
    for (const item of store.diagramsList) {
      const row = document.createElement('div');
      row.className = 'diagram-item' + (item.id === curId ? ' active' : '');

      const title = document.createElement('div');
      title.className = 'diagram-item-title';
      title.textContent = item.title || item.id;
      row.appendChild(title);

      const meta = document.createElement('div');
      meta.className = 'diagram-item-meta';
      const time = (item.updatedAt || '').replace('T', ' ').slice(5, 16);
      meta.textContent = `${item.nodeCount || 0} 圖形 · ${item.edgeCount || 0} 連線 · ${time}`;
      row.appendChild(meta);

      if (store.serverMode) {
        const acts = document.createElement('div');
        acts.className = 'diagram-item-actions';

        const dupBtn = document.createElement('button');
        dupBtn.className = 'mini-act-btn';
        dupBtn.title = '建立複本';
        dupBtn.textContent = '❐';
        dupBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          store.duplicateDiagram(item.id).then(() => showToast('已建立流程圖複本'));
        });

        const delBtn = document.createElement('button');
        delBtn.className = 'mini-act-btn';
        delBtn.title = '刪除檔案';
        delBtn.textContent = '🗑';
        delBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          if (confirm(`確定要刪除「${item.title}」？\n（將刪除 ./diagrams/${item.id}.json）`)) {
            store.deleteDiagram(item.id).then(() => showToast('已刪除流程圖'));
          }
        });

        acts.appendChild(dupBtn);
        acts.appendChild(delBtn);
        row.appendChild(acts);
      }

      row.addEventListener('click', () => {
        if (item.id !== curId) store.loadDiagram(item.id);
      });
      list.appendChild(row);
    }
  }

  // ---- Sync Topbar & Inspector ----
  function syncUI() {
    const d = store.currentDiagram;
    if (!d) return;

    const titleInput = $('#diagram-title-input');
    if (document.activeElement !== titleInput) {
      titleInput.value = d.title || '';
    }
    $('#select-theme').value = d.theme || 'light';
    $('#select-edge-type').value = d.defaultEdgeType || 'orthogonal';
    $('#status-pill').textContent = store.statusText;
    $('#btn-toggle-snap').classList.toggle('active', !!d.snapToGrid);
    $('#btn-shutdown').classList.toggle('hidden', !(store.serverMode && store.allowShutdown));

    // Sync background pattern buttons
    $$('#bg-pattern-buttons button').forEach(b => {
      b.classList.toggle('active', b.dataset.bg === (d.bgPattern || 'grid'));
    });

    // Context-aware Inspector
    const selNodes = store.getSelectedNodes();
    const selEdge = store.getSelectedEdge();

    $('#insp-node').classList.add('hidden');
    $('#insp-edge').classList.add('hidden');
    $('#insp-canvas').classList.add('hidden');

    if (selNodes.length > 0) {
      $('#inspector-title').textContent = selNodes.length === 1 ? '節點屬性' : `已選取 ${selNodes.length} 個節點`;
      $('#insp-node').classList.remove('hidden');
      $('#insp-align-section').classList.toggle('hidden', selNodes.length < 2);

      const n = selNodes[0];
      const st = n.style || {};
      $('#insp-node-type').value = n.type || 'process';
      if (document.activeElement !== $('#insp-w')) $('#insp-w').value = Math.round(n.w);
      if (document.activeElement !== $('#insp-h')) $('#insp-h').value = Math.round(n.h);
      $('#insp-font-size').value = st.fontSize ? String(st.fontSize) : '';
      $('#insp-bold').classList.toggle('active', !!st.bold);
      $('#insp-italic').classList.toggle('active', !!st.italic);
      $('#insp-stroke-dash').value = st.strokeDash || 'solid';
      $('#insp-stroke-width').value = st.strokeWidth !== undefined ? String(st.strokeWidth) : '1.8';

      if (document.activeElement !== $('#insp-note')) $('#insp-note').value = n.note || '';

      $$('#swatch-fill .swatch').forEach(s => s.classList.toggle('active', s.dataset.color === (st.fill || '')));
      $$('#swatch-stroke .swatch').forEach(s => s.classList.toggle('active', s.dataset.color === (st.stroke || '')));
      $$('#swatch-text .swatch').forEach(s => s.classList.toggle('active', s.dataset.color === (st.textColor || '')));
    } else if (selEdge) {
      $('#inspector-title').textContent = '連線屬性';
      $('#insp-edge').classList.remove('hidden');

      const st = selEdge.style || {};
      if (document.activeElement !== $('#insp-edge-label')) $('#insp-edge-label').value = selEdge.label || '';
      $$('#insp-edge-type-btns button').forEach(b => {
        b.classList.toggle('active', b.dataset.etype === (selEdge.type || 'orthogonal'));
      });
      $('#insp-edge-dash').value = st.dashed ? 'dashed' : 'solid';
      $('#insp-edge-width').value = String(st.strokeWidth || 2);

      const arrowMode = selEdge.arrowEnd === 'none'
        ? 'none'
        : (selEdge.arrowStart === 'arrow' ? 'both' : 'single');
      $$('#insp-edge-arrow-btns button').forEach(b => {
        b.classList.toggle('active', b.dataset.arrow === arrowMode);
      });

      $('#insp-edge-from-port').value = selEdge.fromPort || 'auto';
      $('#insp-edge-to-port').value = selEdge.toPort || 'auto';
      $$('#swatch-edge-color .swatch').forEach(s => s.classList.toggle('active', s.dataset.color === (st.stroke || '')));
    } else {
      $('#inspector-title').textContent = '畫布設定';
      $('#insp-canvas').classList.remove('hidden');
    }
  }

  // ---- Context Menu ----
  function openContextMenu(info) {
    const menu = $('#context-menu');
    menu.innerHTML = '';

    const addItem = (label, keyHint, onClick, danger = false) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      if (danger) btn.className = 'danger';
      btn.innerHTML = `<span>${label}</span>${keyHint ? `<span class="ctx-key">${keyHint}</span>` : ''}`;
      btn.addEventListener('click', () => { hideContextMenu(); onClick(); });
      menu.appendChild(btn);
    };
    const addSep = () => {
      const d = document.createElement('div');
      d.className = 'ctx-sep';
      menu.appendChild(d);
    };

    if (info.kind === 'node') {
      const ids = Array.from(store.selectedNodeIds);
      addItem('編輯文字', '雙擊', () => renderer.startInlineEditNode(info.id));
      addItem('複製並貼上', 'Ctrl+D', () => store.duplicateSelection());
      addSep();
      addItem('移至最上層', '', () => store.bringToFront(ids));
      addItem('移至最下層', '', () => store.sendToBack(ids));
      if (ids.length >= 2) {
        addSep();
        addItem('水平置中對齊', '', () => store.alignSelected('centerH'));
        addItem('垂直置中對齊', '', () => store.alignSelected('centerV'));
      }
      addSep();
      addItem('刪除選取節點', 'Del', () => store.deleteSelection(), true);
    } else if (info.kind === 'edge') {
      addItem('編輯連線標籤', '雙擊', () => renderer.startInlineEditEdge(info.id));
      addItem('反轉箭頭方向', '', () => store.reverseEdge(info.id));
      addSep();
      addItem('切換為直角折線', '', () => store.updateEdge(info.id, { type: 'orthogonal' }));
      addItem('切換為平滑曲線', '', () => store.updateEdge(info.id, { type: 'bezier' }));
      addItem('切換為直線', '', () => store.updateEdge(info.id, { type: 'straight' }));
      addSep();
      addItem('刪除此連線', 'Del', () => store.deleteSelection(), true);
    } else {
      const pt = info.worldPt;
      addItem('＋ 新增處理步驟', '', () => {
        const n = store.addNode('process', pt.x, pt.y);
        if (n) setTimeout(() => renderer.startInlineEditNode(n.id), 30);
      });
      addItem('＋ 新增條件判斷（菱形）', '', () => {
        const n = store.addNode('decision', pt.x, pt.y);
        if (n) setTimeout(() => renderer.startInlineEditNode(n.id), 30);
      });
      addItem('＋ 新增開始 / 結束', '', () => {
        const n = store.addNode('terminator', pt.x, pt.y);
        if (n) setTimeout(() => renderer.startInlineEditNode(n.id), 30);
      });
      addItem('＋ 新增泳道分組框', '', () => {
        const n = store.addNode('group', pt.x, pt.y);
        if (n) setTimeout(() => renderer.startInlineEditNode(n.id), 30);
      });
      if (store.clipboard) {
        addSep();
        addItem('貼上', 'Ctrl+V', () => store.pasteSelection(20, 20));
      }
      addSep();
      addItem('↓ 自動縱向排版', '', () => { store.autoLayout('TB'); renderer.fitToScreen(); });
      addItem('→ 自動橫向排版', '', () => { store.autoLayout('LR'); renderer.fitToScreen(); });
      addItem('適應畫面大小', 'Ctrl+0', () => renderer.fitToScreen());
    }

    menu.classList.remove('hidden');
    const mw = menu.offsetWidth || 190;
    const mh = menu.offsetHeight || 220;
    menu.style.left = `${Math.min(window.innerWidth - mw - 10, info.clientX)}px`;
    menu.style.top = `${Math.min(window.innerHeight - mh - 10, info.clientY)}px`;
  }

  // ---- Search ----
  function runSearch() {
    const q = $('#search-input').value;
    searchMatches = store.searchNodes(q);
    searchIdx = 0;
    renderer.searchHighlightIds = new Set(searchMatches.map(n => n.id));
    focusSearchHit();
  }

  function focusSearchHit() {
    if (!searchMatches.length) {
      $('#search-count').textContent = '0/0';
      renderer.searchActiveId = null;
      renderer.render();
      return;
    }
    searchIdx = ((searchIdx % searchMatches.length) + searchMatches.length) % searchMatches.length;
    const target = searchMatches[searchIdx];
    $('#search-count').textContent = `${searchIdx + 1}/${searchMatches.length}`;
    renderer.searchActiveId = target.id;
    store.selectNode(target.id, false);
    renderer.centerOnNode(target.id);
    renderer.render();
  }

  // ---- Bind Controls ----
  function bindControls() {
    // Sidebar & Inspector toggles
    $('#btn-toggle-sidebar').addEventListener('click', () => $('#sidebar').classList.toggle('collapsed'));
    $('#btn-toggle-inspector').addEventListener('click', () => $('#inspector').classList.toggle('collapsed'));

    // Sidebar tabs
    $('#tab-shapes').addEventListener('click', () => {
      $('#tab-shapes').classList.add('active');
      $('#tab-files').classList.remove('active');
      $('#panel-shapes').classList.remove('hidden');
      $('#panel-files').classList.add('hidden');
    });
    $('#tab-files').addEventListener('click', () => {
      $('#tab-files').classList.add('active');
      $('#tab-shapes').classList.remove('active');
      $('#panel-files').classList.remove('hidden');
      $('#panel-shapes').classList.add('hidden');
    });

    // Title edit
    $('#diagram-title-input').addEventListener('change', (e) => {
      const val = e.target.value.trim();
      if (val) store.setMeta({ title: val });
    });

    // Tool modes
    const setTool = (mode) => {
      renderer.setToolMode(mode);
      $('#btn-tool-select').classList.toggle('active', mode === 'select');
      $('#btn-tool-pan').classList.toggle('active', mode === 'pan');
    };
    $('#btn-tool-select').addEventListener('click', () => setTool('select'));
    $('#btn-tool-pan').addEventListener('click', () => setTool('pan'));

    // Topbar actions
    $('#btn-undo').addEventListener('click', () => store.undo());
    $('#btn-redo').addEventListener('click', () => store.redo());
    $('#btn-duplicate').addEventListener('click', () => {
      if (!store.duplicateSelection()) showToast('請先選取至少一個節點');
    });
    $('#btn-delete').addEventListener('click', () => store.deleteSelection());

    const doLayout = (dir) => {
      store.autoLayout(dir);
      renderer.fitToScreen();
      showToast(dir === 'TB' ? '已完成由上而下自動排版' : '已完成由左而右自動排版');
    };
    $('#btn-layout-tb').addEventListener('click', () => doLayout('TB'));
    $('#btn-layout-lr').addEventListener('click', () => doLayout('LR'));
    $('#insp-layout-tb').addEventListener('click', () => doLayout('TB'));
    $('#insp-layout-lr').addEventListener('click', () => doLayout('LR'));

    $('#select-edge-type').addEventListener('change', (e) => {
      const val = e.target.value;
      store.setMeta({ defaultEdgeType: val });
      if (store.selectedEdgeId) {
        store.updateEdge(store.selectedEdgeId, { type: val }, false);
      }
    });
    $('#select-theme').addEventListener('change', (e) => store.setMeta({ theme: e.target.value }));

    // Bottom floating controls
    $('#btn-toggle-snap').addEventListener('click', () => {
      const cur = !!store.currentDiagram?.snapToGrid;
      store.setMeta({ snapToGrid: !cur }, false);
      showToast(!cur ? '已開啟網格吸附' : '已關閉網格吸附');
    });
    $('#btn-zoom-out').addEventListener('click', () => renderer.setZoom(renderer.scale / 1.15));
    $('#btn-zoom-in').addEventListener('click', () => renderer.setZoom(renderer.scale * 1.15));
    $('#btn-zoom-reset').addEventListener('click', () => renderer.setZoom(1));
    $('#btn-fit').addEventListener('click', () => renderer.fitToScreen());

    // Canvas bg pattern
    $$('#bg-pattern-buttons button').forEach(btn => {
      btn.addEventListener('click', () => store.setMeta({ bgPattern: btn.dataset.bg }));
    });

    // ---- Node Inspector Controls ----
    const selectedIds = () => Array.from(store.selectedNodeIds);

    $$('#insp-align-section button[data-align]').forEach(btn => {
      btn.addEventListener('click', () => store.alignSelected(btn.dataset.align));
    });
    $$('#insp-align-section button[data-dist]').forEach(btn => {
      btn.addEventListener('click', () => {
        if (!store.distributeSelected(btn.dataset.dist)) {
          showToast('等距分布需要選取 3 個以上節點');
        }
      });
    });

    $('#insp-node-type').addEventListener('change', (e) => {
      const newType = e.target.value;
      store.updateNodes(selectedIds(), { type: newType });
    });

    $('#insp-w').addEventListener('change', (e) => {
      const v = Math.max(48, Math.min(1200, Number(e.target.value) || 160));
      store.updateNodes(selectedIds(), { w: v });
    });
    $('#insp-h').addEventListener('change', (e) => {
      const v = Math.max(34, Math.min(1200, Number(e.target.value) || 60));
      store.updateNodes(selectedIds(), { h: v });
    });
    $('#btn-front').addEventListener('click', () => store.bringToFront(selectedIds()));
    $('#btn-back').addEventListener('click', () => store.sendToBack(selectedIds()));

    $('#insp-font-size').addEventListener('change', (e) => {
      store.updateNodes(selectedIds(), { style: { fontSize: e.target.value ? Number(e.target.value) : '' } });
    });
    $('#insp-bold').addEventListener('click', () => {
      const first = store.getSelectedNodes()[0];
      if (!first) return;
      store.updateNodes(selectedIds(), { style: { bold: !(first.style && first.style.bold) } });
    });
    $('#insp-italic').addEventListener('click', () => {
      const first = store.getSelectedNodes()[0];
      if (!first) return;
      store.updateNodes(selectedIds(), { style: { italic: !(first.style && first.style.italic) } });
    });
    $('#insp-stroke-dash').addEventListener('change', (e) => {
      store.updateNodes(selectedIds(), { style: { strokeDash: e.target.value } });
    });
    $('#insp-stroke-width').addEventListener('change', (e) => {
      store.updateNodes(selectedIds(), { style: { strokeWidth: Number(e.target.value) } });
    });
    $('#insp-note').addEventListener('change', (e) => {
      store.updateNodes(selectedIds(), { note: e.target.value });
    });
    $('#btn-reset-node-style').addEventListener('click', () => {
      const ids = selectedIds();
      if (!ids.length) return;
      store.pushHistory();
      ids.forEach(id => {
        const n = store.getNode(id);
        if (n) n.style = {};
      });
      store.scheduleSave();
      store.emit('change');
    });

    buildSwatchGrid('#swatch-fill', JF.FILL_SWATCHES, (c) => {
      store.updateNodes(selectedIds(), { style: { fill: c } });
    });
    buildSwatchGrid('#swatch-stroke', JF.STROKE_SWATCHES, (c) => {
      store.updateNodes(selectedIds(), { style: { stroke: c } });
    });
    buildSwatchGrid('#swatch-text', JF.STROKE_SWATCHES, (c) => {
      store.updateNodes(selectedIds(), { style: { textColor: c } });
    });

    // ---- Edge Inspector Controls ----
    $('#insp-edge-label').addEventListener('input', (e) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { label: e.target.value }, false);
    });
    $$('#quick-edge-labels button').forEach(btn => {
      btn.addEventListener('click', () => {
        if (!store.selectedEdgeId) return;
        const lbl = btn.dataset.lbl;
        $('#insp-edge-label').value = lbl;
        store.updateEdge(store.selectedEdgeId, { label: lbl });
      });
    });
    $$('#insp-edge-type-btns button').forEach(btn => {
      btn.addEventListener('click', () => {
        if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { type: btn.dataset.etype });
      });
    });
    $('#insp-edge-dash').addEventListener('change', (e) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { style: { dashed: e.target.value === 'dashed' } });
    });
    $('#insp-edge-width').addEventListener('change', (e) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { style: { strokeWidth: Number(e.target.value) } });
    });
    $$('#insp-edge-arrow-btns button').forEach(btn => {
      btn.addEventListener('click', () => {
        if (!store.selectedEdgeId) return;
        const mode = btn.dataset.arrow;
        if (mode === 'single') store.updateEdge(store.selectedEdgeId, { arrowStart: 'none', arrowEnd: 'arrow' });
        else if (mode === 'both') store.updateEdge(store.selectedEdgeId, { arrowStart: 'arrow', arrowEnd: 'arrow' });
        else store.updateEdge(store.selectedEdgeId, { arrowStart: 'none', arrowEnd: 'none' });
      });
    });
    $('#btn-reverse-edge').addEventListener('click', () => {
      if (store.selectedEdgeId) store.reverseEdge(store.selectedEdgeId);
    });
    $('#insp-edge-from-port').addEventListener('change', (e) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { fromPort: e.target.value });
    });
    $('#insp-edge-to-port').addEventListener('change', (e) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { toPort: e.target.value });
    });
    buildSwatchGrid('#swatch-edge-color', JF.STROKE_SWATCHES, (c) => {
      if (store.selectedEdgeId) store.updateEdge(store.selectedEdgeId, { style: { stroke: c } });
    });
    $('#btn-delete-edge').addEventListener('click', () => store.deleteSelection());

    // ---- Import / Export Menu ----
    $('#btn-io-menu').addEventListener('click', (e) => {
      e.stopPropagation();
      $('#io-menu').classList.toggle('hidden');
    });
    $$('#io-menu button[data-export]').forEach(btn => {
      btn.addEventListener('click', async () => {
        $('#io-menu').classList.add('hidden');
        try {
          const res = await JF.Exporter.exportDiagram(store, btn.dataset.export);
          showToast(`已開始下載 ${res.filename || res.path}`);
        } catch (err) {
          showToast('匯出失敗：' + err.message);
        }
      });
    });

    // ---- Modals ----
    $$('.modal-close').forEach(btn => {
      btn.addEventListener('click', () => btn.closest('.modal-backdrop').classList.add('hidden'));
    });
    $$('.modal-backdrop').forEach(bg => {
      bg.addEventListener('click', (e) => {
        if (e.target === bg) bg.classList.add('hidden');
      });
    });

    // New Diagram Modal
    $('#btn-new-diagram').addEventListener('click', () => {
      $('#new-diagram-title').value = '';
      $('#modal-new').classList.remove('hidden');
      $('#new-diagram-title').focus();
    });
    $$('.tpl-card').forEach(card => {
      card.addEventListener('click', () => {
        $$('.tpl-card').forEach(c => c.classList.remove('selected'));
        card.classList.add('selected');
        selectedTemplate = card.dataset.tpl;
      });
    });
    $('#btn-confirm-new').addEventListener('click', async () => {
      const title = $('#new-diagram-title').value.trim();
      $('#modal-new').classList.add('hidden');
      await store.createNewDiagram(selectedTemplate, title);
      renderer.fitToScreen();
      showToast('已建立新流程圖');
    });

    // Import Modal
    $('#btn-open-import').addEventListener('click', () => {
      $('#io-menu').classList.add('hidden');
      $('#import-file-input').value = '';
      $('#import-text').value = '';
      $('#modal-import').classList.remove('hidden');
    });
    $('#import-file-input').addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => { $('#import-text').value = reader.result || ''; };
      reader.readAsText(file, 'utf-8');
    });
    $('#btn-confirm-import').addEventListener('click', async () => {
      const raw = $('#import-text').value.trim();
      if (!raw) { showToast('請先選擇檔案或貼上內容'); return; }
      try {
        let diag;
        if (raw.startsWith('{')) {
          const parsed = JSON.parse(raw);
          if (!Array.isArray(parsed.nodes)) throw new Error('JSON 格式不含 nodes 欄位');
          diag = parsed;
        } else {
          diag = JF.Exporter.fromMermaid(raw, '匯入的流程圖');
          if (!diag.nodes.length) throw new Error('未能解析出任何流程節點，請確認 Mermaid 語法');
        }
        $('#modal-import').classList.add('hidden');
        await store.importDiagramObject(diag);
        renderer.fitToScreen();
        showToast(`已匯入流程圖（${diag.nodes.length} 個圖形、${diag.edges.length} 條連線）`);
      } catch (err) {
        showToast('匯入失敗：' + err.message, 3200);
      }
    });

    // Search
    const closeSearch = () => {
      $('#search-bar').classList.add('hidden');
      renderer.searchHighlightIds.clear();
      renderer.searchActiveId = null;
      renderer.render();
    };
    $('#btn-search').addEventListener('click', () => {
      $('#search-bar').classList.remove('hidden');
      $('#search-input').focus();
      $('#search-input').select();
    });
    $('#search-input').addEventListener('input', runSearch);
    $('#search-input').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); searchIdx += e.shiftKey ? -1 : 1; focusSearchHit(); }
      else if (e.key === 'Escape') closeSearch();
    });
    $('#btn-search-prev').addEventListener('click', () => { searchIdx--; focusSearchHit(); });
    $('#btn-search-next').addEventListener('click', () => { searchIdx++; focusSearchHit(); });
    $('#btn-search-close').addEventListener('click', closeSearch);

    // Shortcuts & Shutdown
    $('#btn-shortcuts').addEventListener('click', () => $('#modal-shortcuts').classList.remove('hidden'));
    $('#btn-shutdown').addEventListener('click', async () => {
      if (!confirm('確定要安全關閉 JimmyFlow 本機程式？')) return;
      if (store.dirty) await store.saveNow();
      try { await fetch('/api/shutdown', { method: 'POST' }); } catch (_) {}
      document.body.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:100vh;font-family:sans-serif;color:#334155;flex-direction:column;gap:8px;"><h2>JimmyFlow 已安全關閉</h2><p>所有流程圖皆已儲存於本資料夾 ./diagrams/，您現在可以關閉此分頁。</p></div>';
    });

    window.addEventListener('click', (e) => {
      if (!e.target.closest('.dropdown')) $('#io-menu').classList.add('hidden');
      if (!e.target.closest('#context-menu')) hideContextMenu();
    });
  }

  // ---- Global Keyboard Shortcuts ----
  function bindKeyboard() {
    const isTyping = (target) => {
      if (!target) return false;
      const tag = target.tagName;
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable;
    };

    window.addEventListener('keydown', (e) => {
      if (isTyping(e.target)) return;
      const ctrl = e.ctrlKey || e.metaKey;

      if (e.code === 'Space' && !e.repeat) {
        e.preventDefault();
        renderer.spacePressed = true;
        renderer.updateCursor();
        return;
      }

      if (ctrl && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) store.redo(); else store.undo();
        return;
      }
      if (ctrl && e.key.toLowerCase() === 'y') { e.preventDefault(); store.redo(); return; }
      if (ctrl && e.key.toLowerCase() === 's') { e.preventDefault(); store.saveNow().then(() => showToast('已立即存檔')); return; }
      if (ctrl && e.key.toLowerCase() === 'f') {
        e.preventDefault();
        $('#search-bar').classList.remove('hidden');
        $('#search-input').focus();
        $('#search-input').select();
        return;
      }
      if (ctrl && e.key === '0') { e.preventDefault(); renderer.fitToScreen(); return; }
      if (ctrl && e.key.toLowerCase() === 'a') { e.preventDefault(); store.selectAll(); return; }
      if (ctrl && e.key.toLowerCase() === 'c') {
        if (store.copySelection()) showToast('已複製選取圖形');
        return;
      }
      if (ctrl && e.key.toLowerCase() === 'v') {
        if (store.pasteSelection()) showToast('已貼上');
        return;
      }
      if (ctrl && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        store.duplicateSelection();
        return;
      }

      if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault();
        store.deleteSelection();
        return;
      }
      if (e.key === 'v' || e.key === 'V') {
        renderer.setToolMode('select');
        $('#btn-tool-select').classList.add('active');
        $('#btn-tool-pan').classList.remove('active');
        return;
      }
      if (e.key === 'h' || e.key === 'H') {
        renderer.setToolMode('pan');
        $('#btn-tool-pan').classList.add('active');
        $('#btn-tool-select').classList.remove('active');
        return;
      }
      if (e.key === 'F2' || e.key === 'Enter') {
        const nodes = store.getSelectedNodes();
        if (nodes.length === 1) {
          e.preventDefault();
          renderer.startInlineEditNode(nodes[0].id);
        } else if (store.selectedEdgeId) {
          e.preventDefault();
          renderer.startInlineEditEdge(store.selectedEdgeId);
        }
        return;
      }
      if (e.key === '?') {
        $('#modal-shortcuts').classList.remove('hidden');
        return;
      }
      if (e.key === 'Escape') {
        hideAllPopups();
        $$('.modal-backdrop').forEach(m => m.classList.add('hidden'));
        store.clearSelection();
        return;
      }

      // Arrow keys nudge selected nodes
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key) && store.selectedNodeIds.size > 0) {
        e.preventDefault();
        const step = e.shiftKey ? 20 : 5;
        const dx = e.key === 'ArrowLeft' ? -step : (e.key === 'ArrowRight' ? step : 0);
        const dy = e.key === 'ArrowUp' ? -step : (e.key === 'ArrowDown' ? step : 0);
        store.pushHistory();
        for (const n of store.getSelectedNodes()) {
          n.x += dx;
          n.y += dy;
        }
        store.scheduleSave();
        store.emit('change');
      }
    });

    window.addEventListener('keyup', (e) => {
      if (e.code === 'Space') {
        renderer.spacePressed = false;
        renderer.updateCursor();
      }
    });
  }

  // ---- Bootstrap ----
  async function boot() {
    buildShapePalette();

    renderer = new JF.Renderer($('#canvas-container'), store, {
      onZoomChange: (scale) => {
        $('#btn-zoom-reset').textContent = `${Math.round(scale * 100)}%`;
      },
      onContextMenu: openContextMenu,
      onCanvasPointerDown: hideAllPopups
    });

    bindControls();
    bindKeyboard();

    store.subscribe((ev) => {
      if (ev === 'list') {
        renderFilesList();
        return;
      }
      if (ev === 'status') {
        $('#status-pill').textContent = store.statusText;
        return;
      }
      renderer.render();
      syncUI();
      if (ev === 'loaded') {
        renderFilesList();
        requestAnimationFrame(() => renderer.fitToScreen());
      } else if (ev === 'synced') {
        renderFilesList();
        showToast('已同步外部檔案變更');
      }
    });

    await store.init();
  }

  document.addEventListener('DOMContentLoaded', boot);
})();
