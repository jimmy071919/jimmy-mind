// JimmyFlow Store - Graph state, themes, flowchart templates, alignment, undo/redo, and folder-local persistence.
// Strictly avoids localStorage/IndexedDB so 100% of data stays inside this directory.

window.JF = window.JF || {};

JF.THEMES = {
  light: {
    name: '清爽簡約',
    isDark: false,
    bg: '#f8fafc',
    gridColor: '#e2e8f0',
    gridMajorColor: '#cbd5e1',
    nodeBg: '#ffffff',
    nodeBorder: '#64748b',
    nodeText: '#0f172a',
    edgeStroke: '#475569',
    edgeLabelBg: '#ffffff',
    edgeLabelText: '#334155',
    shadow: 'rgba(15, 23, 42, 0.08)'
  },
  dark: {
    name: '深夜專注',
    isDark: true,
    bg: '#0f172a',
    gridColor: '#1e293b',
    gridMajorColor: '#334155',
    nodeBg: '#1e293b',
    nodeBorder: '#64748b',
    nodeText: '#f1f5f9',
    edgeStroke: '#94a3b8',
    edgeLabelBg: '#1e293b',
    edgeLabelText: '#e2e8f0',
    shadow: 'rgba(0, 0, 0, 0.4)'
  },
  paper: {
    name: '溫暖紙張',
    isDark: false,
    bg: '#faf6ee',
    gridColor: '#ece3d2',
    gridMajorColor: '#d9cbb3',
    nodeBg: '#fffdf8',
    nodeBorder: '#78716c',
    nodeText: '#292524',
    edgeStroke: '#57534e',
    edgeLabelBg: '#fffdf8',
    edgeLabelText: '#44403c',
    shadow: 'rgba(68, 64, 60, 0.08)'
  },
  blueprint: {
    name: '工程藍圖',
    isDark: true,
    bg: '#0c2340',
    gridColor: '#153459',
    gridMajorColor: '#1f497a',
    nodeBg: '#102d52',
    nodeBorder: '#60a5fa',
    nodeText: '#e0f2fe',
    edgeStroke: '#93c5fd',
    edgeLabelBg: '#0c2340',
    edgeLabelText: '#bae6fd',
    shadow: 'rgba(0, 0, 0, 0.45)'
  }
};

JF.FILL_SWATCHES = [
  '', '#ffffff', '#f1f5f9', '#dbeafe', '#dcfce7', '#fef3c7', '#fce7f3', '#ede9fe', '#fee2e2',
  '#e0f2fe', '#fef9c3', '#1e293b', '#2563eb', '#16a34a', '#d97706', '#7c3aed', '#dc2626', 'transparent'
];

JF.STROKE_SWATCHES = [
  '', '#0f172a', '#475569', '#94a3b8', '#2563eb', '#0284c7', '#16a34a', '#d97706', '#dc2626',
  '#7c3aed', '#db2777', '#0d9488', '#ca8a04', '#ffffff', 'transparent'
];

JF.uid = function (prefix = 'n') {
  return prefix + '_' + Math.random().toString(36).slice(2, 7) + Date.now().toString(36).slice(-4);
};

JF.clone = function (obj) {
  return JSON.parse(JSON.stringify(obj));
};

JF.snap = function (val, grid = 20) {
  return Math.round(val / grid) * grid;
};

JF.createTemplateDiagram = function (templateKey = 'blank', customTitle = '') {
  const now = new Date().toISOString().slice(0, 19);
  const id = 'flow_' + Date.now().toString(36);
  const base = {
    id,
    title: customTitle || '未命名流程圖',
    createdAt: now,
    updatedAt: now,
    theme: 'light',
    bgPattern: 'grid',
    snapToGrid: true,
    defaultEdgeType: 'orthogonal',
    nodes: [],
    edges: []
  };

  const mkNode = (nid, type, x, y, w, h, text, style = {}, zIndex = 1) => ({
    id: nid, type, x, y, w, h, text, note: '', style, zIndex
  });
  const mkEdge = (from, fromPort, to, toPort, label = '', style = {}, type = 'orthogonal') => ({
    id: JF.uid('e'), from, fromPort, to, toPort, label, type, arrowStart: 'none', arrowEnd: 'arrow', style
  });

  if (templateKey === 'approval') {
    base.title = customTitle || '請假 / 報銷審批流程';
    base.nodes = [
      mkNode('a1', 'terminator', 320, 40, 160, 52, '提交申請單', { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' }, 1),
      mkNode('a2', 'process', 310, 140, 180, 60, '直屬主管初審', {}, 2),
      mkNode('a3', 'decision', 315, 250, 170, 96, '主管是否核准？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 3),
      mkNode('a4', 'process', 70, 268, 170, 60, '通知申請人補件/修改', { fill: '#fee2e2', stroke: '#dc2626', textColor: '#991b1b' }, 4),
      mkNode('a5', 'decision', 315, 400, 170, 96, '天數/金額\n超過門檻？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 5),
      mkNode('a6', 'process', 560, 418, 170, 60, '部門總監複審', { fill: '#ede9fe', stroke: '#7c3aed', textColor: '#5b21b6' }, 6),
      mkNode('a7', 'database', 325, 550, 150, 72, '系統歸檔紀錄', { fill: '#e0f2fe', stroke: '#0284c7', textColor: '#075985' }, 7),
      mkNode('a8', 'terminator', 320, 670, 160, 52, '流程結束', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 8)
    ];
    base.edges = [
      mkEdge('a1', 'bottom', 'a2', 'top'),
      mkEdge('a2', 'bottom', 'a3', 'top'),
      mkEdge('a3', 'left', 'a4', 'right', '退回', { stroke: '#dc2626' }),
      mkEdge('a4', 'top', 'a1', 'left', '重新送件', { stroke: '#dc2626', dashed: true }),
      mkEdge('a3', 'bottom', 'a5', 'top', '核准', { stroke: '#16a34a' }),
      mkEdge('a5', 'right', 'a6', 'left', '是', { stroke: '#7c3aed' }),
      mkEdge('a6', 'bottom', 'a7', 'right', '通過', { stroke: '#16a34a' }),
      mkEdge('a5', 'bottom', 'a7', 'top', '否', { stroke: '#16a34a' }),
      mkEdge('a7', 'bottom', 'a8', 'top')
    ];
  } else if (templateKey === 'sdlc') {
    base.title = customTitle || '軟體開發與發布流程';
    base.nodes = [
      mkNode('s1', 'terminator', 60, 180, 130, 52, '需求立案', { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' }, 1),
      mkNode('s2', 'document', 240, 172, 150, 68, 'PRD 規格設計', { fill: '#ede9fe', stroke: '#7c3aed', textColor: '#5b21b6' }, 2),
      mkNode('s3', 'subprocess', 440, 176, 150, 60, '功能開發實作', {}, 3),
      mkNode('s4', 'process', 640, 176, 150, 60, '自動化 / QA 測試', {}, 4),
      mkNode('s5', 'decision', 840, 158, 160, 96, '驗收是否通過？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 5),
      mkNode('s6', 'process', 640, 320, 150, 58, '修復 Bug 與重測', { fill: '#fee2e2', stroke: '#dc2626', textColor: '#991b1b' }, 6),
      mkNode('s7', 'terminator', 1060, 180, 140, 52, '部署上線', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 7)
    ];
    base.edges = [
      mkEdge('s1', 'right', 's2', 'left'),
      mkEdge('s2', 'right', 's3', 'left'),
      mkEdge('s3', 'right', 's4', 'left'),
      mkEdge('s4', 'right', 's5', 'left'),
      mkEdge('s5', 'right', 's7', 'left', '通過', { stroke: '#16a34a' }),
      mkEdge('s5', 'bottom', 's6', 'right', '發現問題', { stroke: '#dc2626' }),
      mkEdge('s6', 'left', 's3', 'bottom', '回報修正', { stroke: '#dc2626' })
    ];
  } else if (templateKey === 'order') {
    base.title = customTitle || '電商訂單處理流程';
    base.nodes = [
      mkNode('o1', 'terminator', 320, 40, 160, 52, '客戶建立訂單', { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' }, 1),
      mkNode('o2', 'io', 310, 140, 180, 60, '線上付款驗證', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 2),
      mkNode('o3', 'decision', 315, 250, 170, 92, '付款成功？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 3),
      mkNode('o4', 'terminator', 60, 270, 160, 52, '取消訂單', { fill: '#fee2e2', stroke: '#dc2626', textColor: '#991b1b' }, 4),
      mkNode('o5', 'database', 560, 260, 150, 72, '檢查倉儲庫存', { fill: '#e0f2fe', stroke: '#0284c7', textColor: '#075985' }, 5),
      mkNode('o6', 'decision', 550, 390, 170, 92, '庫存充足？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 6),
      mkNode('o7', 'delay', 310, 408, 170, 58, '觸發採購補貨', {}, 7),
      mkNode('o8', 'process', 550, 540, 170, 60, '揀貨包裝並出貨', {}, 8),
      mkNode('o9', 'terminator', 555, 650, 160, 52, '訂單完成', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 9)
    ];
    base.edges = [
      mkEdge('o1', 'bottom', 'o2', 'top'),
      mkEdge('o2', 'bottom', 'o3', 'top'),
      mkEdge('o3', 'left', 'o4', 'right', '失敗/逾時', { stroke: '#dc2626' }),
      mkEdge('o3', 'right', 'o5', 'left', '成功', { stroke: '#16a34a' }),
      mkEdge('o5', 'bottom', 'o6', 'top'),
      mkEdge('o6', 'left', 'o7', 'right', '缺貨', { stroke: '#d97706' }),
      mkEdge('o7', 'top', 'o5', 'left', '到貨通知', { stroke: '#d97706', dashed: true }),
      mkEdge('o6', 'bottom', 'o8', 'top', '有貨', { stroke: '#16a34a' }),
      mkEdge('o8', 'bottom', 'o9', 'top')
    ];
  } else if (templateKey === 'swimlane') {
    base.title = customTitle || '跨部門泳道協作流程';
    base.nodes = [
      mkNode('g1', 'group', 40, 40, 260, 540, '客戶端', { fill: 'rgba(219, 234, 254, 0.35)', stroke: '#60a5fa', strokeDash: 'dashed', textColor: '#1d4ed8' }, 0),
      mkNode('g2', 'group', 320, 40, 260, 540, '客服團隊', { fill: 'rgba(254, 243, 199, 0.35)', stroke: '#f59e0b', strokeDash: 'dashed', textColor: '#b45309' }, 0),
      mkNode('g3', 'group', 600, 40, 260, 540, '工程技術部', { fill: 'rgba(237, 233, 254, 0.35)', stroke: '#8b5cf6', strokeDash: 'dashed', textColor: '#6d28d9' }, 0),
      mkNode('w1', 'terminator', 90, 100, 160, 52, '回報問題工單', { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' }, 2),
      mkNode('w2', 'process', 370, 100, 160, 56, '初步檢核與分類', {}, 3),
      mkNode('w3', 'decision', 365, 210, 170, 92, '屬於技術異常？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 4),
      mkNode('w4', 'process', 650, 228, 160, 56, '問題排查與修復', { fill: '#ede9fe', stroke: '#7c3aed', textColor: '#5b21b6' }, 5),
      mkNode('w5', 'process', 370, 360, 160, 56, '回覆處理結果', {}, 6),
      mkNode('w6', 'terminator', 90, 470, 160, 52, '確認結案滿意度', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 7)
    ];
    base.edges = [
      mkEdge('w1', 'right', 'w2', 'left'),
      mkEdge('w2', 'bottom', 'w3', 'top'),
      mkEdge('w3', 'right', 'w4', 'left', '是', { stroke: '#7c3aed' }),
      mkEdge('w4', 'bottom', 'w5', 'right', '修復完成'),
      mkEdge('w3', 'bottom', 'w5', 'top', '否（一般諮詢）'),
      mkEdge('w5', 'bottom', 'w6', 'right')
    ];
  } else {
    base.nodes = [
      mkNode('b1', 'terminator', 320, 80, 160, 52, '開始', { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' }, 1),
      mkNode('b2', 'process', 320, 200, 160, 60, '步驟 1', {}, 2),
      mkNode('b3', 'decision', 315, 320, 170, 92, '條件判斷？', { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' }, 3),
      mkNode('b4', 'terminator', 320, 480, 160, 52, '結束', { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' }, 4)
    ];
    base.edges = [
      mkEdge('b1', 'bottom', 'b2', 'top'),
      mkEdge('b2', 'bottom', 'b3', 'top'),
      mkEdge('b3', 'bottom', 'b4', 'top', '是')
    ];
  }
  return base;
};

JF.Store = class Store {
  constructor() {
    this.serverMode = false;
    this.allowShutdown = false;
    this.baseDir = '';
    this.diagramsList = [];
    this.currentDiagram = null;
    this.selectedNodeIds = new Set();
    this.selectedEdgeId = null;
    this.undoStack = [];
    this.redoStack = [];
    this.clipboard = null;
    this.saveTimer = null;
    this.listeners = new Set();
    this.statusText = '初始化中...';
    this.dirty = false;
    this.currentMtimeNs = null;
    this._watchFiles = null;
    this._syncTimer = null;
  }

  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  emit(event = 'change') {
    for (const fn of this.listeners) {
      try { fn(event); } catch (e) { console.error(e); }
    }
  }

  async init() {
    try {
      const res = await fetch('/api/health', { cache: 'no-store' });
      if (res.ok) {
        const info = await res.json();
        this.serverMode = !!info.ok;
        this.allowShutdown = info.allowShutdown !== false;
        this.baseDir = info.baseDir || '';
      }
    } catch (_) {
      this.serverMode = false;
    }

    if (this.serverMode) {
      await this.refreshList();
      if (this.diagramsList.length > 0) {
        await this.loadDiagram(this.diagramsList[0].id);
      } else {
        const d = JF.createTemplateDiagram('blank', '我的第一張流程圖');
        this.currentDiagram = d;
        this.clearSelection();
        await this.saveNow();
        await this.refreshList();
        this.emit('loaded');
      }
      this.startLiveSync();
    } else {
      const d = JF.createTemplateDiagram('approval', '離線展示流程圖');
      this.currentDiagram = d;
      this.clearSelection();
      this.diagramsList = [{ id: d.id, title: d.title, nodeCount: d.nodes.length, edgeCount: d.edges.length, updatedAt: d.updatedAt }];
      this.statusText = '純檔案模式（執行 ./start.sh 可自動存檔至 ./diagrams/）';
      this.emit('loaded');
    }
  }

  async refreshList() {
    if (!this.serverMode) return;
    const res = await fetch('/api/diagrams', { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      this.diagramsList = data.diagrams || [];
      this.emit('list');
    }
  }

  normalizeDiagram(d) {
    if (!d.theme || !JF.THEMES[d.theme]) d.theme = 'light';
    if (!d.bgPattern) d.bgPattern = 'grid';
    if (d.snapToGrid === undefined) d.snapToGrid = true;
    if (!d.defaultEdgeType) d.defaultEdgeType = 'orthogonal';
    if (!Array.isArray(d.nodes)) d.nodes = [];
    if (!Array.isArray(d.edges)) d.edges = [];
    d.nodes.forEach((n, idx) => {
      if (!n.id) n.id = JF.uid('n');
      if (!n.type) n.type = 'process';
      n.x = Number(n.x) || 0;
      n.y = Number(n.y) || 0;
      n.w = Math.max(36, Number(n.w) || 160);
      n.h = Math.max(30, Number(n.h) || 60);
      if (typeof n.text !== 'string') n.text = '';
      if (!n.style || typeof n.style !== 'object') n.style = {};
      if (n.zIndex === undefined) n.zIndex = n.type === 'group' ? 0 : idx + 1;
    });
    const nodeSet = new Set(d.nodes.map(n => n.id));
    d.edges = d.edges.filter(e => e && nodeSet.has(e.from) && nodeSet.has(e.to));
    d.edges.forEach(e => {
      if (!e.id) e.id = JF.uid('e');
      if (!e.fromPort) e.fromPort = 'auto';
      if (!e.toPort) e.toPort = 'auto';
      if (!e.type) e.type = d.defaultEdgeType || 'orthogonal';
      if (!e.arrowStart) e.arrowStart = 'none';
      if (!e.arrowEnd) e.arrowEnd = 'arrow';
      if (typeof e.label !== 'string') e.label = '';
      if (!e.style || typeof e.style !== 'object') e.style = {};
    });
    return d;
  }

  async loadDiagram(id) {
    if (this.dirty && this.currentDiagram && this.serverMode) {
      await this.saveNow();
    }
    if (!this.serverMode) return;
    const res = await fetch(`/api/diagrams/${encodeURIComponent(id)}`, { cache: 'no-store' });
    if (!res.ok) throw new Error('無法載入流程圖');
    const raw = await res.json();
    this.currentMtimeNs = raw._mtimeNs || null;
    delete raw._mtimeNs;
    const data = this.normalizeDiagram(raw);
    this.currentDiagram = data;
    this.clearSelection(false);
    this.undoStack = [];
    this.redoStack = [];
    this.dirty = false;
    this.statusText = `已載入 ./diagrams/${id}.json`;
    this.emit('loaded');
  }

  async createNewDiagram(templateKey = 'blank', title = '') {
    if (this.dirty && this.currentDiagram && this.serverMode) {
      await this.saveNow();
    }
    const d = JF.createTemplateDiagram(templateKey, title);
    this.currentDiagram = d;
    this.clearSelection(false);
    this.undoStack = [];
    this.redoStack = [];
    if (this.serverMode) {
      await this.saveNow();
      await this.refreshList();
    } else {
      this.diagramsList.unshift({ id: d.id, title: d.title, nodeCount: d.nodes.length, edgeCount: d.edges.length, updatedAt: d.updatedAt });
    }
    this.emit('loaded');
  }

  async importDiagramObject(diagramObj) {
    if (this.dirty && this.currentDiagram && this.serverMode) {
      await this.saveNow();
    }
    const d = this.normalizeDiagram(diagramObj);
    d.id = 'flow_' + Date.now().toString(36);
    const now = new Date().toISOString().slice(0, 19);
    d.createdAt = now;
    d.updatedAt = now;
    this.currentDiagram = d;
    this.clearSelection(false);
    this.undoStack = [];
    this.redoStack = [];
    if (this.serverMode) {
      await this.saveNow();
      await this.refreshList();
    } else {
      this.diagramsList.unshift({ id: d.id, title: d.title, nodeCount: d.nodes.length, edgeCount: d.edges.length, updatedAt: d.updatedAt });
    }
    this.emit('loaded');
  }

  async duplicateDiagram(id) {
    if (!this.serverMode) return;
    const res = await fetch(`/api/diagrams/${encodeURIComponent(id)}`, { cache: 'no-store' });
    if (!res.ok) return;
    const data = await res.json();
    data.id = 'flow_' + Date.now().toString(36);
    data.title = (data.title || '未命名流程圖') + ' (複本)';
    data.createdAt = new Date().toISOString().slice(0, 19);
    await fetch(`/api/diagrams/${encodeURIComponent(data.id)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    await this.refreshList();
    await this.loadDiagram(data.id);
  }

  async deleteDiagram(id) {
    if (!this.serverMode) return;
    await fetch(`/api/diagrams/${encodeURIComponent(id)}`, { method: 'DELETE' });
    await this.refreshList();
    if (this.currentDiagram && this.currentDiagram.id === id) {
      if (this.diagramsList.length > 0) {
        await this.loadDiagram(this.diagramsList[0].id);
      } else {
        await this.createNewDiagram('blank', '未命名流程圖');
      }
    }
  }

  // ---- History ----
  pushHistory() {
    if (!this.currentDiagram) return;
    this.undoStack.push(JF.clone(this.currentDiagram));
    if (this.undoStack.length > 100) this.undoStack.shift();
    this.redoStack = [];
  }

  undo() {
    if (this.undoStack.length === 0) return false;
    this.redoStack.push(JF.clone(this.currentDiagram));
    this.currentDiagram = this.undoStack.pop();
    this.pruneSelection();
    this.scheduleSave();
    this.emit('change');
    return true;
  }

  redo() {
    if (this.redoStack.length === 0) return false;
    this.undoStack.push(JF.clone(this.currentDiagram));
    this.currentDiagram = this.redoStack.pop();
    this.pruneSelection();
    this.scheduleSave();
    this.emit('change');
    return true;
  }

  // ---- Save ----
  scheduleSave() {
    this.dirty = true;
    if (!this.serverMode) {
      this.statusText = '已變更（純檔案模式，請匯出保存）';
      this.emit('status');
      return;
    }
    this.statusText = '儲存中...';
    this.emit('status');
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.saveNow(), 450);
  }

  async saveNow() {
    clearTimeout(this.saveTimer);
    if (!this.currentDiagram || !this.serverMode) return;
    try {
      const res = await fetch(`/api/diagrams/${encodeURIComponent(this.currentDiagram.id)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.currentDiagram)
      });
      if (res.ok) {
        const info = await res.json();
        this.dirty = false;
        this.currentDiagram.updatedAt = info.updatedAt;
        if (info.mtimeNs) this.currentMtimeNs = info.mtimeNs;
        this.statusText = `已儲存至 ${info.path}`;
        this.emit('status');
        await this.refreshList();
      } else {
        this.statusText = '儲存失敗！';
        this.emit('status');
      }
    } catch (_) {
      this.statusText = '無法連線至本機伺服器';
      this.emit('status');
    }
  }

  // ---- Live Sync (reflect external MCP / file edits in open browser) ----
  startLiveSync(intervalMs = 1500) {
    if (!this.serverMode || this._syncTimer) return;
    this._syncTimer = setInterval(() => this._pollExternalChanges(), intervalMs);
  }

  async _pollExternalChanges() {
    if (!this.serverMode || document.hidden || this.dirty) return;
    const active = document.activeElement;
    if (active && (active.tagName === 'INPUT' || active.tagName === 'TEXTAREA' || active.isContentEditable)) {
      return;
    }
    try {
      const res = await fetch('/api/watch', { cache: 'no-store' });
      if (!res.ok) return;
      const { files = {} } = await res.json();
      const prev = this._watchFiles;
      this._watchFiles = files;
      if (!prev) return;

      const prevKeys = Object.keys(prev);
      const nextKeys = Object.keys(files);
      let listChanged = prevKeys.length !== nextKeys.length;
      if (!listChanged) {
        for (const k of nextKeys) {
          if (prev[k] !== files[k]) {
            listChanged = true;
            break;
          }
        }
      }
      if (!listChanged) return;

      await this.refreshList();

      const cur = this.currentDiagram;
      if (!cur) return;
      const diskMtime = files[cur.id];
      if (diskMtime === undefined) {
        if (this.diagramsList.length > 0) {
          await this.loadDiagram(this.diagramsList[0].id);
        }
        return;
      }
      if (this.currentMtimeNs && diskMtime === this.currentMtimeNs) return;

      const diagRes = await fetch(`/api/diagrams/${encodeURIComponent(cur.id)}`, { cache: 'no-store' });
      if (!diagRes.ok || this.dirty) return;
      const raw = await diagRes.json();
      const nextMtime = raw._mtimeNs || diskMtime;
      delete raw._mtimeNs;
      this.pushHistory();
      this.currentDiagram = this.normalizeDiagram(raw);
      this.currentMtimeNs = nextMtime;
      this.pruneSelection();
      this.statusText = `已同步外部更新 ./diagrams/${cur.id}.json`;
      this.emit('synced');
    } catch (_) {
      // Ignore transient network errors while polling
    }
  }

  // ---- Queries & Selection ----
  getNode(id) {
    return this.currentDiagram ? this.currentDiagram.nodes.find(n => n.id === id) || null : null;
  }

  getEdge(id) {
    return this.currentDiagram ? this.currentDiagram.edges.find(e => e.id === id) || null : null;
  }

  getSelectedNodes() {
    if (!this.currentDiagram) return [];
    return this.currentDiagram.nodes.filter(n => this.selectedNodeIds.has(n.id));
  }

  getSelectedEdge() {
    return this.selectedEdgeId ? this.getEdge(this.selectedEdgeId) : null;
  }

  pruneSelection() {
    const validNodes = new Set((this.currentDiagram?.nodes || []).map(n => n.id));
    for (const id of Array.from(this.selectedNodeIds)) {
      if (!validNodes.has(id)) this.selectedNodeIds.delete(id);
    }
    if (this.selectedEdgeId && !this.getEdge(this.selectedEdgeId)) {
      this.selectedEdgeId = null;
    }
  }

  clearSelection(emit = true) {
    this.selectedNodeIds.clear();
    this.selectedEdgeId = null;
    if (emit) this.emit('select');
  }

  selectNode(id, additive = false) {
    this.selectedEdgeId = null;
    if (!additive) this.selectedNodeIds.clear();
    if (id && this.getNode(id)) {
      if (additive && this.selectedNodeIds.has(id)) {
        this.selectedNodeIds.delete(id);
      } else {
        this.selectedNodeIds.add(id);
      }
    }
    this.emit('select');
  }

  selectNodes(ids) {
    this.selectedEdgeId = null;
    this.selectedNodeIds = new Set(ids.filter(id => !!this.getNode(id)));
    this.emit('select');
  }

  selectEdge(id) {
    this.selectedNodeIds.clear();
    this.selectedEdgeId = id && this.getEdge(id) ? id : null;
    this.emit('select');
  }

  selectAll() {
    if (!this.currentDiagram) return;
    this.selectedEdgeId = null;
    this.selectedNodeIds = new Set(this.currentDiagram.nodes.map(n => n.id));
    this.emit('select');
  }

  // ---- Diagram Meta ----
  setMeta(patch, recordHistory = true) {
    if (!this.currentDiagram) return;
    if (recordHistory) this.pushHistory();
    Object.assign(this.currentDiagram, patch);
    this.scheduleSave();
    this.emit('change');
  }

  // ---- Node CRUD ----
  nextZIndex(isContainer = false) {
    if (!this.currentDiagram || !this.currentDiagram.nodes.length) return isContainer ? 0 : 1;
    if (isContainer) {
      const minZ = Math.min(...this.currentDiagram.nodes.map(n => n.zIndex || 0));
      return Math.min(0, minZ - 1);
    }
    const maxZ = Math.max(...this.currentDiagram.nodes.map(n => n.zIndex || 0));
    return maxZ + 1;
  }

  addNode(type = 'process', x = 200, y = 200, overrides = {}) {
    if (!this.currentDiagram) return null;
    const shape = JF.getShape(type);
    const w = overrides.w || shape.defaultW;
    const h = overrides.h || shape.defaultH;
    const snapOn = this.currentDiagram.snapToGrid;
    const nx = snapOn ? JF.snap(x - w / 2, 10) : Math.round(x - w / 2);
    const ny = snapOn ? JF.snap(y - h / 2, 10) : Math.round(y - h / 2);

    this.pushHistory();
    const node = {
      id: JF.uid('n'),
      type: shape.key,
      x: nx,
      y: ny,
      w,
      h,
      text: overrides.text !== undefined ? overrides.text : shape.defaultText,
      note: overrides.note || '',
      style: overrides.style ? JF.clone(overrides.style) : {},
      zIndex: this.nextZIndex(!!shape.isContainer)
    };
    this.currentDiagram.nodes.push(node);
    this.selectedEdgeId = null;
    this.selectedNodeIds = new Set([node.id]);
    this.scheduleSave();
    this.emit('change');
    return node;
  }

  updateNodes(ids, patch, recordHistory = true) {
    if (!this.currentDiagram || !ids.length) return;
    if (recordHistory) this.pushHistory();
    for (const id of ids) {
      const node = this.getNode(id);
      if (!node) continue;
      if (patch.style) {
        node.style = Object.assign({}, node.style || {}, patch.style);
        const rest = Object.assign({}, patch);
        delete rest.style;
        Object.assign(node, rest);
      } else {
        Object.assign(node, patch);
      }
    }
    this.scheduleSave();
    this.emit('change');
  }

  // ---- Edge CRUD ----
  addEdge(fromId, fromPort, toId, toPort, overrides = {}, recordHistory = true) {
    if (!this.currentDiagram || !fromId || !toId || fromId === toId) return null;
    if (!this.getNode(fromId) || !this.getNode(toId)) return null;
    if (recordHistory) this.pushHistory();
    const edge = {
      id: JF.uid('e'),
      from: fromId,
      fromPort: fromPort || 'auto',
      to: toId,
      toPort: toPort || 'auto',
      label: overrides.label || '',
      type: overrides.type || this.currentDiagram.defaultEdgeType || 'orthogonal',
      arrowStart: overrides.arrowStart || 'none',
      arrowEnd: overrides.arrowEnd || 'arrow',
      style: overrides.style ? JF.clone(overrides.style) : {}
    };
    this.currentDiagram.edges.push(edge);
    this.selectedNodeIds.clear();
    this.selectedEdgeId = edge.id;
    this.scheduleSave();
    this.emit('change');
    return edge;
  }

  // Create a new connected node in one atomic history step (e.g., dragging a port to empty canvas)
  addConnectedNode(fromId, fromPort, type, centerX, centerY) {
    if (!this.currentDiagram || !this.getNode(fromId)) return null;
    const shape = JF.getShape(type);
    const w = shape.defaultW;
    const h = shape.defaultH;
    const snapOn = this.currentDiagram.snapToGrid;
    const nx = snapOn ? JF.snap(centerX - w / 2, 10) : Math.round(centerX - w / 2);
    const ny = snapOn ? JF.snap(centerY - h / 2, 10) : Math.round(centerY - h / 2);

    const opp = { top: 'bottom', bottom: 'top', left: 'right', right: 'left' };
    this.pushHistory();
    const node = {
      id: JF.uid('n'),
      type: shape.key,
      x: nx,
      y: ny,
      w,
      h,
      text: shape.defaultText,
      note: '',
      style: {},
      zIndex: this.nextZIndex(!!shape.isContainer)
    };
    this.currentDiagram.nodes.push(node);
    const edge = {
      id: JF.uid('e'),
      from: fromId,
      fromPort: fromPort || 'bottom',
      to: node.id,
      toPort: opp[fromPort] || 'top',
      label: '',
      type: this.currentDiagram.defaultEdgeType || 'orthogonal',
      arrowStart: 'none',
      arrowEnd: 'arrow',
      style: {}
    };
    this.currentDiagram.edges.push(edge);
    this.selectedEdgeId = null;
    this.selectedNodeIds = new Set([node.id]);
    this.scheduleSave();
    this.emit('change');
    return { node, edge };
  }

  updateEdge(edgeId, patch, recordHistory = true) {
    const edge = this.getEdge(edgeId);
    if (!edge) return;
    if (recordHistory) this.pushHistory();
    if (patch.style) {
      edge.style = Object.assign({}, edge.style || {}, patch.style);
      const rest = Object.assign({}, patch);
      delete rest.style;
      Object.assign(edge, rest);
    } else {
      Object.assign(edge, patch);
    }
    this.scheduleSave();
    this.emit('change');
  }

  reverseEdge(edgeId) {
    const edge = this.getEdge(edgeId);
    if (!edge) return;
    this.pushHistory();
    const tmpFrom = edge.from;
    const tmpPort = edge.fromPort;
    edge.from = edge.to;
    edge.fromPort = edge.toPort;
    edge.to = tmpFrom;
    edge.toPort = tmpPort;
    this.scheduleSave();
    this.emit('change');
  }

  deleteSelection() {
    if (!this.currentDiagram) return false;
    if (this.selectedEdgeId) {
      this.pushHistory();
      this.currentDiagram.edges = this.currentDiagram.edges.filter(e => e.id !== this.selectedEdgeId);
      this.selectedEdgeId = null;
      this.scheduleSave();
      this.emit('change');
      return true;
    }
    if (this.selectedNodeIds.size > 0) {
      this.pushHistory();
      const del = this.selectedNodeIds;
      this.currentDiagram.nodes = this.currentDiagram.nodes.filter(n => !del.has(n.id));
      this.currentDiagram.edges = this.currentDiagram.edges.filter(e => !del.has(e.from) && !del.has(e.to));
      this.selectedNodeIds.clear();
      this.scheduleSave();
      this.emit('change');
      return true;
    }
    return false;
  }

  // ---- Layer Order ----
  bringToFront(ids) {
    if (!ids.length || !this.currentDiagram) return;
    this.pushHistory();
    let maxZ = Math.max(0, ...this.currentDiagram.nodes.map(n => n.zIndex || 0));
    ids.forEach(id => {
      const n = this.getNode(id);
      if (n) n.zIndex = ++maxZ;
    });
    this.scheduleSave();
    this.emit('change');
  }

  sendToBack(ids) {
    if (!ids.length || !this.currentDiagram) return;
    this.pushHistory();
    let minZ = Math.min(0, ...this.currentDiagram.nodes.map(n => n.zIndex || 0));
    ids.forEach(id => {
      const n = this.getNode(id);
      if (n) n.zIndex = --minZ;
    });
    this.scheduleSave();
    this.emit('change');
  }

  // ---- Copy / Paste / Duplicate ----
  copySelection() {
    const nodes = this.getSelectedNodes();
    if (!nodes.length) return false;
    const idSet = new Set(nodes.map(n => n.id));
    const edges = this.currentDiagram.edges.filter(e => idSet.has(e.from) && idSet.has(e.to));
    this.clipboard = { nodes: JF.clone(nodes), edges: JF.clone(edges) };
    return true;
  }

  pasteSelection(offsetX = 30, offsetY = 30) {
    if (!this.clipboard || !this.clipboard.nodes.length || !this.currentDiagram) return false;
    this.pushHistory();
    const idMap = new Map();
    const newIds = [];
    for (const src of this.clipboard.nodes) {
      const copy = JF.clone(src);
      const nid = JF.uid('n');
      idMap.set(src.id, nid);
      copy.id = nid;
      copy.x += offsetX;
      copy.y += offsetY;
      copy.zIndex = this.nextZIndex(JF.getShape(copy.type).isContainer);
      this.currentDiagram.nodes.push(copy);
      newIds.push(nid);
    }
    for (const srcEdge of this.clipboard.edges) {
      const ec = JF.clone(srcEdge);
      ec.id = JF.uid('e');
      ec.from = idMap.get(srcEdge.from);
      ec.to = idMap.get(srcEdge.to);
      if (ec.from && ec.to) this.currentDiagram.edges.push(ec);
    }
    // Shift clipboard slightly so repeated paste cascades nicely
    this.clipboard.nodes.forEach(n => { n.x += 20; n.y += 20; });
    this.selectedEdgeId = null;
    this.selectedNodeIds = new Set(newIds);
    this.scheduleSave();
    this.emit('change');
    return true;
  }

  duplicateSelection() {
    if (!this.copySelection()) return false;
    return this.pasteSelection(30, 30);
  }

  // ---- Alignment & Distribution ----
  alignSelected(mode) {
    const nodes = this.getSelectedNodes();
    if (nodes.length < 2) return false;
    this.pushHistory();
    const minX = Math.min(...nodes.map(n => n.x));
    const maxX = Math.max(...nodes.map(n => n.x + n.w));
    const midX = (minX + maxX) / 2;
    const minY = Math.min(...nodes.map(n => n.y));
    const maxY = Math.max(...nodes.map(n => n.y + n.h));
    const midY = (minY + maxY) / 2;

    for (const n of nodes) {
      if (mode === 'left') n.x = minX;
      else if (mode === 'centerH') n.x = Math.round(midX - n.w / 2);
      else if (mode === 'right') n.x = maxX - n.w;
      else if (mode === 'top') n.y = minY;
      else if (mode === 'centerV') n.y = Math.round(midY - n.h / 2);
      else if (mode === 'bottom') n.y = maxY - n.h;
    }
    this.scheduleSave();
    this.emit('change');
    return true;
  }

  distributeSelected(axis) {
    const nodes = this.getSelectedNodes();
    if (nodes.length < 3) return false;
    this.pushHistory();
    if (axis === 'h') {
      const sorted = [...nodes].sort((a, b) => a.x - b.x);
      const first = sorted[0];
      const last = sorted[sorted.length - 1];
      const totalSpan = (last.x + last.w) - first.x;
      const sumW = sorted.reduce((s, n) => s + n.w, 0);
      const gap = (totalSpan - sumW) / (sorted.length - 1);
      let cursor = first.x;
      for (const n of sorted) {
        n.x = Math.round(cursor);
        cursor += n.w + gap;
      }
    } else {
      const sorted = [...nodes].sort((a, b) => a.y - b.y);
      const first = sorted[0];
      const last = sorted[sorted.length - 1];
      const totalSpan = (last.y + last.h) - first.y;
      const sumH = sorted.reduce((s, n) => s + n.h, 0);
      const gap = (totalSpan - sumH) / (sorted.length - 1);
      let cursor = first.y;
      for (const n of sorted) {
        n.y = Math.round(cursor);
        cursor += n.h + gap;
      }
    }
    this.scheduleSave();
    this.emit('change');
    return true;
  }

  autoLayout(direction = 'TB') {
    if (!this.currentDiagram || !this.currentDiagram.nodes.length) return;
    this.pushHistory();
    JF.Router.autoLayout(this.currentDiagram, direction);
    this.scheduleSave();
    this.emit('change');
  }

  searchNodes(query) {
    const q = (query || '').trim().toLowerCase();
    if (!q || !this.currentDiagram) return [];
    return this.currentDiagram.nodes.filter(n => {
      const hay = ((n.text || '') + ' ' + (n.note || '')).toLowerCase();
      return hay.includes(q);
    });
  }
};
