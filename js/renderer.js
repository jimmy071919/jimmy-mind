// JimmyFlow Interactive SVG Canvas Renderer
// Supports pan/zoom, marquee multi-select, drag with smart alignment guides, 8-handle resize,
// 4-port drag-to-connect & quick-node creation, inline node/edge text editing, minimap, and palette DnD.

window.JF = window.JF || {};

JF.SVG_NS = 'http://www.w3.org/2000/svg';

JF.Renderer = class Renderer {
  constructor(containerEl, store, callbacks = {}) {
    this.container = containerEl;
    this.store = store;
    this.callbacks = callbacks;

    this.tx = 80;
    this.ty = 40;
    this.scale = 1;
    this.toolMode = 'select'; // 'select' | 'pan'
    this.spacePressed = false;
    this.searchHighlightIds = new Set();
    this.searchActiveId = null;

    this.dragState = null;
    this.guides = []; // { type: 'v'|'h', pos: number }
    this.hoveredNodeId = null;
    this.connectPreview = null; // { fromId, fromPort, x1, y1, x2, y2, snapNodeId, snapPort }
    this.marquee = null; // { x1, y1, x2, y2 }
    this.editingState = null;

    this.buildDOM();
    this.bindEvents();
  }

  el(tag, attrs = {}) {
    const node = document.createElementNS(JF.SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== undefined && v !== null) node.setAttribute(k, String(v));
    }
    return node;
  }

  buildDOM() {
    this.container.innerHTML = '';

    this.svg = this.el('svg', { class: 'jf-svg', width: '100%', height: '100%' });
    this.defs = this.el('defs');
    this.svg.appendChild(this.defs);

    this.bgRect = this.el('rect', { class: 'jf-bg-rect', x: 0, y: 0, width: '100%', height: '100%' });
    this.svg.appendChild(this.bgRect);

    this.viewport = this.el('g', { class: 'jf-viewport' });
    this.containersLayer = this.el('g', { class: 'jf-containers-layer' });
    this.edgesLayer = this.el('g', { class: 'jf-edges-layer' });
    this.nodesLayer = this.el('g', { class: 'jf-nodes-layer' });
    this.overlayLayer = this.el('g', { class: 'jf-overlay-layer' });

    this.viewport.appendChild(this.containersLayer);
    this.viewport.appendChild(this.edgesLayer);
    this.viewport.appendChild(this.nodesLayer);
    this.viewport.appendChild(this.overlayLayer);
    this.svg.appendChild(this.viewport);
    this.container.appendChild(this.svg);

    // Inline editor overlay
    this.editorWrap = document.createElement('div');
    this.editorWrap.className = 'jf-inline-editor hidden';
    this.editorInput = document.createElement('textarea');
    this.editorInput.rows = 1;
    this.editorWrap.appendChild(this.editorInput);
    this.container.appendChild(this.editorWrap);

    // Note tooltip
    this.tooltip = document.createElement('div');
    this.tooltip.className = 'jf-note-tooltip hidden';
    this.container.appendChild(this.tooltip);

    // Minimap
    this.minimapWrap = document.createElement('div');
    this.minimapWrap.className = 'jf-minimap';
    this.minimapSvg = this.el('svg', { width: 168, height: 112 });
    this.minimapWrap.appendChild(this.minimapSvg);
    this.container.appendChild(this.minimapWrap);
  }

  setToolMode(mode) {
    this.toolMode = mode === 'pan' ? 'pan' : 'select';
    this.updateCursor();
  }

  updateCursor() {
    const isPan = this.toolMode === 'pan' || this.spacePressed;
    this.container.classList.toggle('pan-mode', isPan);
  }

  clientToWorld(clientX, clientY) {
    const rect = this.svg.getBoundingClientRect();
    return {
      x: (clientX - rect.left - this.tx) / this.scale,
      y: (clientY - rect.top - this.ty) / this.scale
    };
  }

  worldToScreen(wx, wy) {
    return {
      x: wx * this.scale + this.tx,
      y: wy * this.scale + this.ty
    };
  }

  getViewportCenterWorld() {
    const rect = this.svg.getBoundingClientRect();
    return {
      x: (rect.width / 2 - this.tx) / this.scale,
      y: (rect.height / 2 - this.ty) / this.scale
    };
  }

  updateTransform() {
    this.viewport.setAttribute('transform', `translate(${this.tx}, ${this.ty}) scale(${this.scale})`);
    this.updateBackgroundPattern();
    this.renderMinimap();
    if (this.callbacks.onZoomChange) this.callbacks.onZoomChange(this.scale);
  }

  setZoom(newScale, pivotClientX = null, pivotClientY = null) {
    const clamped = Math.max(0.2, Math.min(3.0, newScale));
    const rect = this.svg.getBoundingClientRect();
    const px = pivotClientX !== null ? pivotClientX - rect.left : rect.width / 2;
    const py = pivotClientY !== null ? pivotClientY - rect.top : rect.height / 2;
    const wx = (px - this.tx) / this.scale;
    const wy = (py - this.ty) / this.scale;
    this.scale = clamped;
    this.tx = px - wx * this.scale;
    this.ty = py - wy * this.scale;
    this.updateTransform();
  }

  fitToScreen(padding = 64) {
    const d = this.store.currentDiagram;
    if (!d) return;
    const rect = this.svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const b = JF.Router.computeBounds(d);
    const sx = (rect.width - padding * 2) / Math.max(120, b.width);
    const sy = (rect.height - padding * 2) / Math.max(120, b.height);
    this.scale = Math.max(0.25, Math.min(1.15, Math.min(sx, sy)));
    const cx = b.minX + b.width / 2;
    const cy = b.minY + b.height / 2;
    this.tx = rect.width / 2 - cx * this.scale;
    this.ty = rect.height / 2 - cy * this.scale;
    this.updateTransform();
  }

  centerOnNode(nodeId) {
    const n = this.store.getNode(nodeId);
    if (!n) return;
    const rect = this.svg.getBoundingClientRect();
    this.tx = rect.width / 2 - (n.x + n.w / 2) * this.scale;
    this.ty = rect.height / 2 - (n.y + n.h / 2) * this.scale;
    this.updateTransform();
  }

  // ---- Defs (Patterns, Shadows, Colored Arrow Markers) ----
  rebuildDefs(diagram, theme) {
    this.defs.innerHTML = '';

    // Subtle node shadow
    const filter = this.el('filter', { id: 'jf-shadow', x: '-15%', y: '-15%', width: '130%', height: '140%' });
    filter.appendChild(this.el('feDropShadow', {
      dx: 0, dy: 2, stdDeviation: 3, 'flood-color': theme.shadow, 'flood-opacity': 1
    }));
    this.defs.appendChild(filter);

    // Collect unique edge colors for crisp colored arrow markers
    const colors = new Set([theme.edgeStroke, '#2563eb']);
    for (const e of diagram.edges) {
      if (e.style && e.style.stroke) colors.add(e.style.stroke);
    }
    this.markerMap = new Map();
    let idx = 0;
    for (const color of colors) {
      const endId = `jf-arrow-end-${idx}`;
      const startId = `jf-arrow-start-${idx}`;
      this.markerMap.set(color, { endId, startId });
      idx++;

      const mEnd = this.el('marker', {
        id: endId, viewBox: '0 0 10 10', refX: 8.8, refY: 5,
        markerWidth: 7, markerHeight: 7, orient: 'auto-start-reverse', markerUnits: 'strokeWidth'
      });
      mEnd.appendChild(this.el('path', { d: 'M 0 1.2 L 9.5 5 L 0 8.8 z', fill: color }));
      this.defs.appendChild(mEnd);

      const mStart = this.el('marker', {
        id: startId, viewBox: '0 0 10 10', refX: 1.2, refY: 5,
        markerWidth: 7, markerHeight: 7, orient: 'auto', markerUnits: 'strokeWidth'
      });
      mStart.appendChild(this.el('path', { d: 'M 10 1.2 L 0.5 5 L 10 8.8 z', fill: color }));
      this.defs.appendChild(mStart);
    }

    this.updateBackgroundPattern();
  }

  updateBackgroundPattern() {
    const d = this.store.currentDiagram;
    if (!d) return;
    const theme = JF.THEMES[d.theme] || JF.THEMES.light;
    const bgPattern = d.bgPattern || 'grid';

    // Remove existing bg pattern defs
    const oldPat = this.defs.querySelector('#jf-bg-pattern');
    if (oldPat) oldPat.remove();

    this.svg.style.background = theme.bg;
    if (bgPattern === 'plain') {
      this.bgRect.setAttribute('fill', theme.bg);
      return;
    }

    const minor = 20 * this.scale;
    const major = 100 * this.scale;
    const ox = ((this.tx % major) + major) % major;
    const oy = ((this.ty % major) + major) % major;

    if (bgPattern === 'dots') {
      const step = Math.max(8, minor);
      const dox = ((this.tx % step) + step) % step;
      const doy = ((this.ty % step) + step) % step;
      const pat = this.el('pattern', {
        id: 'jf-bg-pattern', width: step, height: step,
        patternUnits: 'userSpaceOnUse', x: dox, y: doy
      });
      pat.appendChild(this.el('circle', {
        cx: 1.5, cy: 1.5, r: Math.max(0.8, Math.min(1.6, 1.1 * this.scale)),
        fill: theme.gridMajorColor, opacity: 0.7
      }));
      this.defs.appendChild(pat);
      this.bgRect.setAttribute('fill', 'url(#jf-bg-pattern)');
    } else {
      // Crisp engineering grid (minor + major)
      const pat = this.el('pattern', {
        id: 'jf-bg-pattern', width: major, height: major,
        patternUnits: 'userSpaceOnUse', x: ox, y: oy
      });
      if (minor >= 7) {
        let minorPath = '';
        for (let i = 1; i < 5; i++) {
          const p = (i * minor).toFixed(2);
          minorPath += `M ${p} 0 L ${p} ${major} M 0 ${p} L ${major} ${p} `;
        }
        pat.appendChild(this.el('path', {
          d: minorPath, fill: 'none', stroke: theme.gridColor, 'stroke-width': 0.8
        }));
      }
      pat.appendChild(this.el('path', {
        d: `M ${major} 0 L 0 0 0 ${major}`, fill: 'none',
        stroke: theme.gridMajorColor, 'stroke-width': 1
      }));
      this.defs.appendChild(pat);
      this.bgRect.setAttribute('fill', 'url(#jf-bg-pattern)');
    }
  }

  // ---- Main Render ----
  render() {
    const diagram = this.store.currentDiagram;
    if (!diagram) return;
    this.container.classList.toggle('readonly', this.store.isReadOnly());
    const theme = JF.THEMES[diagram.theme] || JF.THEMES.light;

    this.rebuildDefs(diagram, theme);
    this.containersLayer.innerHTML = '';
    this.edgesLayer.innerHTML = '';
    this.nodesLayer.innerHTML = '';

    const nodeMap = new Map(diagram.nodes.map(n => [n.id, n]));

    // Sort nodes by zIndex
    const sortedNodes = [...diagram.nodes].sort((a, b) => (a.zIndex || 0) - (b.zIndex || 0));
    for (const node of sortedNodes) {
      const shape = JF.getShape(node.type);
      const targetLayer = shape.isContainer ? this.containersLayer : this.nodesLayer;
      targetLayer.appendChild(this.renderNodeGroup(node, theme));
    }

    // Render edges
    for (const edge of diagram.edges) {
      const fn = nodeMap.get(edge.from);
      const tn = nodeMap.get(edge.to);
      if (!fn || !tn) continue;
      this.edgesLayer.appendChild(this.renderEdgeGroup(edge, fn, tn, theme));
    }

    this.renderOverlay(diagram, theme);
    this.updateTransform();
  }

  renderNodeGroup(node, theme) {
    const shape = JF.getShape(node.type);
    const st = JF.resolveNodeStyle(node, theme);
    const isSelected = this.store.selectedNodeIds.has(node.id);
    const isSearchHit = this.searchHighlightIds.has(node.id);
    const isSearchActive = this.searchActiveId === node.id;

    const g = this.el('g', {
      class: 'jf-node' + (isSelected ? ' selected' : '') + (shape.isContainer ? ' is-container' : ''),
      'data-node-id': node.id,
      transform: `translate(${node.x}, ${node.y})`
    });

    // Shape body
    const shapeWrap = this.el('g', {
      class: 'jf-shape-body',
      filter: (!shape.isContainer && node.type !== 'text') ? 'url(#jf-shadow)' : null
    });
    shapeWrap.innerHTML = shape.svgMarkup(node.w, node.h, st);
    g.appendChild(shapeWrap);

    // Search highlight halo
    if (isSearchHit) {
      g.appendChild(this.el('rect', {
        x: -5, y: -5, width: node.w + 10, height: node.h + 10, rx: 8,
        fill: 'none',
        stroke: isSearchActive ? '#f59e0b' : '#fbbf24',
        'stroke-width': isSearchActive ? 3 : 2,
        'stroke-dasharray': isSearchActive ? null : '5 3',
        'pointer-events': 'none'
      }));
    }

    // Wrapped text
    const bounds = shape.textBounds ? shape.textBounds(node.w, node.h) : { x: 10, y: 6, w: node.w - 20, h: node.h - 12 };
    const lines = JF.wrapText(node.text, bounds.w, st.fontSize, st.fontWeight, st.fontStyle);
    const lineH = Math.round(st.fontSize * 1.38);
    const totalH = lines.length * lineH;

    let textX = bounds.x + bounds.w / 2;
    let anchor = 'middle';
    let startY = bounds.y + (bounds.h - totalH) / 2 + st.fontSize * 0.85;
    if (bounds.alignTop) {
      textX = bounds.x;
      anchor = 'start';
      startY = bounds.y + st.fontSize * 1.05;
    }

    const textEl = this.el('text', {
      class: 'jf-node-text',
      x: textX,
      y: startY,
      'text-anchor': anchor,
      fill: st.textColor,
      'font-family': JF.FONT_FAMILY,
      'font-size': st.fontSize,
      'font-weight': st.fontWeight,
      'font-style': st.fontStyle
    });
    lines.forEach((line, i) => {
      const tspan = this.el('tspan', { x: textX, dy: i === 0 ? 0 : lineH });
      tspan.textContent = line || ' ';
      textEl.appendChild(tspan);
    });
    g.appendChild(textEl);

    // Note indicator badge
    if (node.note && node.note.trim()) {
      const badge = this.el('g', {
        class: 'jf-note-badge',
        'data-node-id': node.id,
        transform: `translate(${node.w - 16}, 4)`
      });
      badge.appendChild(this.el('circle', { cx: 6, cy: 6, r: 7, fill: '#fef3c7', stroke: '#d97706', 'stroke-width': 1 }));
      const icon = this.el('text', { x: 6, y: 9.5, 'text-anchor': 'middle', 'font-size': 9, fill: '#92400e', 'font-weight': 700 });
      icon.textContent = 'i';
      badge.appendChild(icon);
      g.appendChild(badge);
    }

    // 4-direction connection ports (not shown on pure group containers? Actually useful on all except maybe text!)
    if (!shape.isContainer) {
      const ports = ['top', 'right', 'bottom', 'left'];
      const portGroup = this.el('g', { class: 'jf-ports-group' });
      for (const p of ports) {
        const pos = JF.getPortPosition(node, p);
        const lx = pos.x - node.x;
        const ly = pos.y - node.y;
        // Larger invisible hit circle for effortless grabbing
        portGroup.appendChild(this.el('circle', {
          class: 'jf-port-hit',
          'data-node-id': node.id,
          'data-port': p,
          cx: lx, cy: ly, r: 10, fill: 'transparent'
        }));
        portGroup.appendChild(this.el('circle', {
          class: 'jf-port-dot',
          'data-node-id': node.id,
          'data-port': p,
          cx: lx, cy: ly, r: 4.5,
          fill: '#ffffff', stroke: '#2563eb', 'stroke-width': 1.8
        }));
      }
      g.appendChild(portGroup);
    }

    return g;
  }

  renderEdgeGroup(edge, fromNode, toNode, theme) {
    const geom = JF.Router.routeEdge(edge, fromNode, toNode);
    const isSelected = this.store.selectedEdgeId === edge.id;
    const strokeColor = isSelected ? '#2563eb' : ((edge.style && edge.style.stroke) || theme.edgeStroke);
    const strokeW = Number((edge.style && edge.style.strokeWidth) || 2) + (isSelected ? 0.6 : 0);
    const dashed = edge.style && edge.style.dashed;
    const markers = this.markerMap.get(strokeColor) || this.markerMap.get(theme.edgeStroke);

    const g = this.el('g', {
      class: 'jf-edge' + (isSelected ? ' selected' : ''),
      'data-edge-id': edge.id
    });

    // Wide invisible hit path for easy clicking
    g.appendChild(this.el('path', {
      class: 'jf-edge-hit',
      'data-edge-id': edge.id,
      d: geom.d,
      fill: 'none',
      stroke: 'transparent',
      'stroke-width': 14
    }));

    // Visible connector path
    const pathAttrs = {
      class: 'jf-edge-path',
      d: geom.d,
      fill: 'none',
      stroke: strokeColor,
      'stroke-width': strokeW,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round'
    };
    if (dashed) pathAttrs['stroke-dasharray'] = '6 4';
    if (edge.arrowEnd !== 'none' && markers) pathAttrs['marker-end'] = `url(#${markers.endId})`;
    if (edge.arrowStart === 'arrow' && markers) pathAttrs['marker-start'] = `url(#${markers.startId})`;
    g.appendChild(this.el('path', pathAttrs));

    // Edge label badge
    if (edge.label && edge.label.trim()) {
      const fontSize = 12;
      const textW = JF.measureTextWidth(edge.label, fontSize, '600', 'normal');
      const padX = 8;
      const boxW = Math.max(24, textW + padX * 2);
      const boxH = 22;
      const lg = this.el('g', {
        class: 'jf-edge-label',
        'data-edge-id': edge.id,
        transform: `translate(${geom.labelPos.x}, ${geom.labelPos.y})`
      });
      lg.appendChild(this.el('rect', {
        x: -boxW / 2, y: -boxH / 2, width: boxW, height: boxH, rx: 10,
        fill: theme.edgeLabelBg,
        stroke: isSelected ? '#2563eb' : strokeColor,
        'stroke-width': isSelected ? 1.5 : 1,
        'stroke-opacity': 0.55
      }));
      const txt = this.el('text', {
        x: 0, y: 4, 'text-anchor': 'middle',
        fill: (edge.style && edge.style.textColor) || theme.edgeLabelText,
        'font-family': JF.FONT_FAMILY, 'font-size': fontSize, 'font-weight': 600
      });
      txt.textContent = edge.label;
      lg.appendChild(txt);
      g.appendChild(lg);
    }

    return g;
  }

  renderOverlay(diagram, theme) {
    this.overlayLayer.innerHTML = '';

    // Selection frames & 8 resize handles
    const selectedNodes = this.store.getSelectedNodes();
    for (const n of selectedNodes) {
      this.overlayLayer.appendChild(this.el('rect', {
        class: 'jf-select-box',
        x: n.x - 3, y: n.y - 3, width: n.w + 6, height: n.h + 6, rx: 5,
        fill: 'none', stroke: '#2563eb', 'stroke-width': 1.6,
        'stroke-dasharray': selectedNodes.length > 1 ? '4 3' : null,
        'pointer-events': 'none'
      }));
    }

    // Show 8 resize handles when exactly 1 node is selected
    if (selectedNodes.length === 1) {
      const n = selectedNodes[0];
      const handles = [
        { k: 'nw', x: n.x, y: n.y, cur: 'nwse-resize' },
        { k: 'n', x: n.x + n.w / 2, y: n.y, cur: 'ns-resize' },
        { k: 'ne', x: n.x + n.w, y: n.y, cur: 'nesw-resize' },
        { k: 'e', x: n.x + n.w, y: n.y + n.h / 2, cur: 'ew-resize' },
        { k: 'se', x: n.x + n.w, y: n.y + n.h, cur: 'nwse-resize' },
        { k: 's', x: n.x + n.w / 2, y: n.y + n.h, cur: 'ns-resize' },
        { k: 'sw', x: n.x, y: n.y + n.h, cur: 'nesw-resize' },
        { k: 'w', x: n.x, y: n.y + n.h / 2, cur: 'ew-resize' }
      ];
      for (const h of handles) {
        const rect = this.el('rect', {
          class: 'jf-resize-handle',
          'data-handle': h.k,
          'data-node-id': n.id,
          x: h.x - 4.5, y: h.y - 4.5, width: 9, height: 9, rx: 2,
          fill: '#ffffff', stroke: '#2563eb', 'stroke-width': 1.6
        });
        rect.style.cursor = h.cur;
        this.overlayLayer.appendChild(rect);
      }
    }

    // Smart alignment guides during drag
    if (this.guides.length) {
      for (const g of this.guides) {
        if (g.type === 'v') {
          this.overlayLayer.appendChild(this.el('line', {
            x1: g.pos, y1: g.min - 30, x2: g.pos, y2: g.max + 30,
            stroke: '#ec4899', 'stroke-width': 1.2, 'stroke-dasharray': '4 3', 'pointer-events': 'none'
          }));
        } else {
          this.overlayLayer.appendChild(this.el('line', {
            x1: g.min - 30, y1: g.pos, x2: g.max + 30, y2: g.pos,
            stroke: '#ec4899', 'stroke-width': 1.2, 'stroke-dasharray': '4 3', 'pointer-events': 'none'
          }));
        }
      }
    }

    // Live drag-to-connect preview line
    if (this.connectPreview) {
      const cp = this.connectPreview;
      const markers = this.markerMap.get('#2563eb');
      this.overlayLayer.appendChild(this.el('path', {
        d: `M ${cp.x1} ${cp.y1} L ${cp.x2} ${cp.y2}`,
        fill: 'none', stroke: '#2563eb', 'stroke-width': 2.2, 'stroke-dasharray': '6 4',
        'marker-end': markers ? `url(#${markers.endId})` : null,
        'pointer-events': 'none'
      }));
      if (cp.snapNodeId && cp.snapPort) {
        const target = this.store.getNode(cp.snapNodeId);
        if (target) {
          const sp = JF.getPortPosition(target, cp.snapPort);
          this.overlayLayer.appendChild(this.el('circle', {
            cx: sp.x, cy: sp.y, r: 8, fill: 'rgba(37, 99, 235, 0.2)',
            stroke: '#2563eb', 'stroke-width': 2, 'pointer-events': 'none'
          }));
        }
      }
    }

    // Marquee selection box
    if (this.marquee) {
      const mx = Math.min(this.marquee.x1, this.marquee.x2);
      const my = Math.min(this.marquee.y1, this.marquee.y2);
      const mw = Math.abs(this.marquee.x2 - this.marquee.x1);
      const mh = Math.abs(this.marquee.y2 - this.marquee.y1);
      this.overlayLayer.appendChild(this.el('rect', {
        x: mx, y: my, width: mw, height: mh,
        fill: 'rgba(37, 99, 235, 0.1)', stroke: '#2563eb', 'stroke-width': 1.2,
        'stroke-dasharray': '4 3', 'pointer-events': 'none'
      }));
    }
  }

  // ---- Minimap ----
  renderMinimap() {
    const diagram = this.store.currentDiagram;
    if (!diagram) return;
    const theme = JF.THEMES[diagram.theme] || JF.THEMES.light;
    const W = 168, H = 112;
    this.minimapSvg.innerHTML = '';

    const b = JF.Router.computeBounds(diagram);
    const pad = 60;
    const minX = b.minX - pad;
    const minY = b.minY - pad;
    const bw = b.width + pad * 2;
    const bh = b.height + pad * 2;
    const s = Math.min(W / bw, H / bh);
    const ox = (W - bw * s) / 2 - minX * s;
    const oy = (H - bh * s) / 2 - minY * s;
    this._minimapTransform = { s, ox, oy };

    this.minimapSvg.appendChild(this.el('rect', { x: 0, y: 0, width: W, height: H, rx: 6, fill: theme.bg }));

    const nodeMap = new Map(diagram.nodes.map(n => [n.id, n]));
    for (const e of diagram.edges) {
      const fn = nodeMap.get(e.from);
      const tn = nodeMap.get(e.to);
      if (!fn || !tn) continue;
      this.minimapSvg.appendChild(this.el('line', {
        x1: (fn.x + fn.w / 2) * s + ox,
        y1: (fn.y + fn.h / 2) * s + oy,
        x2: (tn.x + tn.w / 2) * s + ox,
        y2: (tn.y + tn.h / 2) * s + oy,
        stroke: theme.edgeStroke, 'stroke-width': 1, opacity: 0.55
      }));
    }

    for (const n of diagram.nodes) {
      const st = JF.resolveNodeStyle(n, theme);
      const sel = this.store.selectedNodeIds.has(n.id);
      this.minimapSvg.appendChild(this.el('rect', {
        x: n.x * s + ox, y: n.y * s + oy,
        width: Math.max(4, n.w * s), height: Math.max(3, n.h * s), rx: 1.5,
        fill: st.fill === 'transparent' ? 'none' : st.fill,
        stroke: sel ? '#2563eb' : st.stroke,
        'stroke-width': sel ? 1.5 : 0.8
      }));
    }

    // Current viewport box
    const rect = this.svg.getBoundingClientRect();
    if (rect.width && rect.height) {
      const vx = (-this.tx / this.scale) * s + ox;
      const vy = (-this.ty / this.scale) * s + oy;
      const vw = (rect.width / this.scale) * s;
      const vh = (rect.height / this.scale) * s;
      this.minimapSvg.appendChild(this.el('rect', {
        x: vx, y: vy, width: vw, height: vh, rx: 2,
        fill: 'rgba(37, 99, 235, 0.12)', stroke: '#2563eb', 'stroke-width': 1.2
      }));
    }
  }

  // ---- Inline Editing ----
  startInlineEditNode(nodeId) {
    if (this.store.isReadOnly()) return;
    const node = this.store.getNode(nodeId);
    if (!node) return;
    this.commitInlineEdit();

    const pos = this.worldToScreen(node.x, node.y);
    const w = Math.max(110, node.w * this.scale);
    const h = Math.max(36, node.h * this.scale);

    this.editingState = { kind: 'node', id: nodeId, original: node.text };
    this.editorWrap.style.left = `${pos.x}px`;
    this.editorWrap.style.top = `${pos.y}px`;
    this.editorWrap.style.width = `${w}px`;
    this.editorInput.style.width = `${w}px`;
    this.editorInput.style.minHeight = `${Math.min(h, 90)}px`;
    this.editorInput.style.textAlign = node.type === 'group' ? 'left' : 'center';
    this.editorInput.value = node.text || '';
    this.editorWrap.classList.remove('hidden');
    this.editorInput.focus();
    this.editorInput.select();
  }

  startInlineEditEdge(edgeId) {
    if (this.store.isReadOnly()) return;
    const edge = this.store.getEdge(edgeId);
    if (!edge) return;
    const fn = this.store.getNode(edge.from);
    const tn = this.store.getNode(edge.to);
    if (!fn || !tn) return;
    this.commitInlineEdit();

    const geom = JF.Router.routeEdge(edge, fn, tn);
    const pos = this.worldToScreen(geom.labelPos.x, geom.labelPos.y);
    const w = 136;

    this.editingState = { kind: 'edge', id: edgeId, original: edge.label || '' };
    this.editorWrap.style.left = `${pos.x - w / 2}px`;
    this.editorWrap.style.top = `${pos.y - 18}px`;
    this.editorWrap.style.width = `${w}px`;
    this.editorInput.style.width = `${w}px`;
    this.editorInput.style.minHeight = '34px';
    this.editorInput.style.textAlign = 'center';
    this.editorInput.value = edge.label || '';
    this.editorWrap.classList.remove('hidden');
    this.editorInput.focus();
    this.editorInput.select();
  }

  commitInlineEdit() {
    if (!this.editingState) return;
    const st = this.editingState;
    const val = this.editorInput.value.trim();
    this.editingState = null;
    this.editorWrap.classList.add('hidden');

    if (st.kind === 'node') {
      if (val !== st.original) {
        this.store.updateNodes([st.id], { text: val });
      }
    } else if (st.kind === 'edge') {
      if (val !== st.original) {
        this.store.updateEdge(st.id, { label: val });
      }
    }
  }

  cancelInlineEdit() {
    this.editingState = null;
    this.editorWrap.classList.add('hidden');
  }

  // ---- Smart Alignment Snapping ----
  computeSnapAndGuides(draggedIds, rawDx, rawDy, origPositions) {
    const diagram = this.store.currentDiagram;
    const draggedSet = new Set(draggedIds);
    const others = diagram.nodes.filter(n => !draggedSet.has(n.id));
    const snapOn = diagram.snapToGrid;

    // Bounding box of dragged selection at proposed position
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const id of draggedIds) {
      const o = origPositions.get(id);
      minX = Math.min(minX, o.x + rawDx);
      minY = Math.min(minY, o.y + rawDy);
      maxX = Math.max(maxX, o.x + o.w + rawDx);
      maxY = Math.max(maxY, o.y + o.h + rawDy);
    }
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;

    const threshold = 6 / this.scale;
    let bestDx = rawDx;
    let bestDy = rawDy;
    let bestErrX = threshold;
    let bestErrY = threshold;
    let guideX = null;
    let guideY = null;

    for (const other of others) {
      const oXs = [other.x, other.x + other.w / 2, other.x + other.w];
      const dXs = [minX, cx, maxX];
      for (const ox of oXs) {
        for (const dxVal of dXs) {
          const diff = ox - dxVal;
          if (Math.abs(diff) < bestErrX) {
            bestErrX = Math.abs(diff);
            bestDx = rawDx + diff;
            guideX = { type: 'v', pos: ox, min: Math.min(minY, other.y), max: Math.max(maxY, other.y + other.h) };
          }
        }
      }

      const oYs = [other.y, other.y + other.h / 2, other.y + other.h];
      const dYs = [minY, cy, maxY];
      for (const oy of oYs) {
        for (const dyVal of dYs) {
          const diff = oy - dyVal;
          if (Math.abs(diff) < bestErrY) {
            bestErrY = Math.abs(diff);
            bestDy = rawDy + diff;
            guideY = { type: 'h', pos: oy, min: Math.min(minX, other.x), max: Math.max(maxX, other.x + other.w) };
          }
        }
      }
    }

    const guides = [];
    if (guideX) guides.push(guideX);
    else if (snapOn) {
      const first = origPositions.get(draggedIds[0]);
      bestDx = JF.snap(first.x + rawDx, 10) - first.x;
    }

    if (guideY) guides.push(guideY);
    else if (snapOn) {
      const first = origPositions.get(draggedIds[0]);
      bestDy = JF.snap(first.y + rawDy, 10) - first.y;
    }

    return { dx: bestDx, dy: bestDy, guides };
  }

  // ---- Find Target Port while Dragging Connector ----
  findSnapTargetPort(worldPt, excludeNodeId) {
    const nodes = this.store.currentDiagram?.nodes || [];
    const ports = ['top', 'right', 'bottom', 'left'];
    let best = null;
    let bestDist = 26 / this.scale;

    for (const n of nodes) {
      if (n.id === excludeNodeId || JF.getShape(n.type).isContainer) continue;
      for (const p of ports) {
        const pos = JF.getPortPosition(n, p);
        const d = Math.hypot(worldPt.x - pos.x, worldPt.y - pos.y);
        if (d < bestDist) {
          bestDist = d;
          best = { nodeId: n.id, port: p, x: pos.x, y: pos.y };
        }
      }
      // Also allow dropping anywhere inside the target node body
      if (!best && worldPt.x >= n.x && worldPt.x <= n.x + n.w && worldPt.y >= n.y && worldPt.y <= n.y + n.h) {
        // Pick nearest port on this node
        let nearPort = 'top';
        let nd = Infinity;
        for (const p of ports) {
          const pos = JF.getPortPosition(n, p);
          const dist = Math.hypot(worldPt.x - pos.x, worldPt.y - pos.y);
          if (dist < nd) { nd = dist; nearPort = p; }
        }
        const sp = JF.getPortPosition(n, nearPort);
        best = { nodeId: n.id, port: nearPort, x: sp.x, y: sp.y };
      }
    }
    return best;
  }

  // ---- Event Binding ----
  bindEvents() {
    // Inline editor keyboard
    this.editorInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        this.commitInlineEdit();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        this.cancelInlineEdit();
      }
      e.stopPropagation();
    });
    this.editorInput.addEventListener('blur', () => {
      this.commitInlineEdit();
    });

    // Wheel zoom
    this.svg.addEventListener('wheel', (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.1 : 1 / 1.1;
      this.setZoom(this.scale * factor, e.clientX, e.clientY);
    }, { passive: false });

    // Pointer down on canvas
    this.svg.addEventListener('mousedown', (e) => {
      if (this.editingState) this.commitInlineEdit();
      if (this.callbacks.onCanvasPointerDown) this.callbacks.onCanvasPointerDown();

      // Middle mouse or Space/Pan mode => pan canvas
      if (e.button === 1 || (e.button === 0 && (this.toolMode === 'pan' || this.spacePressed))) {
        e.preventDefault();
        this.dragState = {
          kind: 'pan',
          startClientX: e.clientX,
          startClientY: e.clientY,
          origTx: this.tx,
          origTy: this.ty
        };
        this.container.classList.add('panning');
        return;
      }

      if (e.button !== 0) return;

      const target = e.target;
      const worldPt = this.clientToWorld(e.clientX, e.clientY);
      const readOnly = this.store.isReadOnly();

      // 1. Resize handle?
      const handleEl = !readOnly && target.closest('.jf-resize-handle');
      if (handleEl) {
        e.stopPropagation();
        const nodeId = handleEl.getAttribute('data-node-id');
        const handle = handleEl.getAttribute('data-handle');
        const node = this.store.getNode(nodeId);
        if (!node) return;
        this.dragState = {
          kind: 'resize',
          nodeId, handle,
          startWorld: worldPt,
          orig: { x: node.x, y: node.y, w: node.w, h: node.h },
          pushed: false
        };
        return;
      }

      // 2. Port connector handle?
      const portEl = !readOnly && target.closest('.jf-port-hit, .jf-port-dot');
      if (portEl) {
        e.stopPropagation();
        const nodeId = portEl.getAttribute('data-node-id');
        const port = portEl.getAttribute('data-port');
        const node = this.store.getNode(nodeId);
        if (!node) return;
        const pos = JF.getPortPosition(node, port);
        this.dragState = {
          kind: 'connect',
          fromId: nodeId,
          fromPort: port,
          x1: pos.x,
          y1: pos.y
        };
        this.connectPreview = { fromId: nodeId, fromPort: port, x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y };
        this.renderOverlay(this.store.currentDiagram, JF.THEMES[this.store.currentDiagram.theme] || JF.THEMES.light);
        return;
      }

      // 3. Node click / drag?
      const nodeEl = target.closest('.jf-node');
      if (nodeEl) {
        e.stopPropagation();
        const nodeId = nodeEl.getAttribute('data-node-id');
        if (e.shiftKey) {
          this.store.selectNode(nodeId, true);
        } else if (!this.store.selectedNodeIds.has(nodeId)) {
          this.store.selectNode(nodeId, false);
        }

        if (readOnly) return;

        const selected = this.store.getSelectedNodes();
        const origPositions = new Map();
        selected.forEach(n => origPositions.set(n.id, { x: n.x, y: n.y, w: n.w, h: n.h }));

        this.dragState = {
          kind: 'move',
          ids: selected.map(n => n.id),
          startWorld: worldPt,
          origPositions,
          pushed: false
        };
        return;
      }

      // 4. Edge click?
      const edgeEl = target.closest('.jf-edge-hit, .jf-edge-label');
      if (edgeEl) {
        e.stopPropagation();
        const edgeId = edgeEl.getAttribute('data-edge-id');
        this.store.selectEdge(edgeId);
        return;
      }

      // 5. Empty canvas => Pan in read-only mode, or Marquee multi-select in edit mode
      this.store.clearSelection();
      if (readOnly) {
        this.dragState = {
          kind: 'pan',
          startClientX: e.clientX,
          startClientY: e.clientY,
          origTx: this.tx,
          origTy: this.ty
        };
        this.container.classList.add('panning');
        return;
      }
      this.dragState = { kind: 'marquee', startWorld: worldPt };
      this.marquee = { x1: worldPt.x, y1: worldPt.y, x2: worldPt.x, y2: worldPt.y };
    });

    // Global mousemove
    window.addEventListener('mousemove', (e) => {
      if (!this.dragState) return;
      const ds = this.dragState;

      if (ds.kind === 'pan') {
        this.tx = ds.origTx + (e.clientX - ds.startClientX);
        this.ty = ds.origTy + (e.clientY - ds.startClientY);
        this.updateTransform();
        return;
      }

      const worldPt = this.clientToWorld(e.clientX, e.clientY);

      if (ds.kind === 'move') {
        const rawDx = worldPt.x - ds.startWorld.x;
        const rawDy = worldPt.y - ds.startWorld.y;
        if (!ds.pushed && Math.hypot(rawDx, rawDy) > 2) {
          this.store.pushHistory();
          ds.pushed = true;
        }
        if (!ds.pushed) return;

        const { dx, dy, guides } = this.computeSnapAndGuides(ds.ids, rawDx, rawDy, ds.origPositions);
        this.guides = guides;
        for (const id of ds.ids) {
          const n = this.store.getNode(id);
          const o = ds.origPositions.get(id);
          if (n && o) {
            n.x = Math.round(o.x + dx);
            n.y = Math.round(o.y + dy);
          }
        }
        this.render();
        return;
      }

      if (ds.kind === 'resize') {
        const dx = worldPt.x - ds.startWorld.x;
        const dy = worldPt.y - ds.startWorld.y;
        if (!ds.pushed && Math.hypot(dx, dy) > 2) {
          this.store.pushHistory();
          ds.pushed = true;
        }
        if (!ds.pushed) return;

        const n = this.store.getNode(ds.nodeId);
        if (!n) return;
        const o = ds.orig;
        const snapOn = this.store.currentDiagram.snapToGrid;
        const snapV = v => snapOn ? JF.snap(v, 10) : Math.round(v);
        const minW = 48, minH = 34;

        let x = o.x, y = o.y, w = o.w, h = o.h;
        if (ds.handle.includes('e')) w = Math.max(minW, snapV(o.w + dx));
        if (ds.handle.includes('s')) h = Math.max(minH, snapV(o.h + dy));
        if (ds.handle.includes('w')) {
          const newX = Math.min(o.x + o.w - minW, snapV(o.x + dx));
          w = o.x + o.w - newX;
          x = newX;
        }
        if (ds.handle.includes('n')) {
          const newY = Math.min(o.y + o.h - minH, snapV(o.y + dy));
          h = o.y + o.h - newY;
          y = newY;
        }
        n.x = x; n.y = y; n.w = w; n.h = h;
        this.render();
        return;
      }

      if (ds.kind === 'connect') {
        const snap = this.findSnapTargetPort(worldPt, ds.fromId);
        this.connectPreview = {
          fromId: ds.fromId,
          fromPort: ds.fromPort,
          x1: ds.x1,
          y1: ds.y1,
          x2: snap ? snap.x : worldPt.x,
          y2: snap ? snap.y : worldPt.y,
          snapNodeId: snap ? snap.nodeId : null,
          snapPort: snap ? snap.port : null
        };
        const theme = JF.THEMES[this.store.currentDiagram.theme] || JF.THEMES.light;
        this.renderOverlay(this.store.currentDiagram, theme);
        return;
      }

      if (ds.kind === 'marquee') {
        this.marquee = { x1: ds.startWorld.x, y1: ds.startWorld.y, x2: worldPt.x, y2: worldPt.y };
        const theme = JF.THEMES[this.store.currentDiagram.theme] || JF.THEMES.light;
        this.renderOverlay(this.store.currentDiagram, theme);
      }
    });

    // Global mouseup
    window.addEventListener('mouseup', (e) => {
      if (!this.dragState) return;
      const ds = this.dragState;
      this.dragState = null;
      this.container.classList.remove('panning');

      if (ds.kind === 'move' || ds.kind === 'resize') {
        this.guides = [];
        if (ds.pushed) {
          this.store.scheduleSave();
          this.store.emit('change');
        } else {
          this.render();
        }
        return;
      }

      if (ds.kind === 'connect') {
        const cp = this.connectPreview;
        this.connectPreview = null;
        if (cp && cp.snapNodeId) {
          this.store.addEdge(cp.fromId, cp.fromPort, cp.snapNodeId, cp.snapPort);
        } else if (cp && Math.hypot(cp.x2 - cp.x1, cp.y2 - cp.y1) > 48) {
          // Quick-create a connected process node right where the user dropped the connector!
          const res = this.store.addConnectedNode(cp.fromId, cp.fromPort, 'process', cp.x2, cp.y2);
          if (res && res.node) {
            setTimeout(() => this.startInlineEditNode(res.node.id), 30);
          }
        } else {
          this.render();
        }
        return;
      }

      if (ds.kind === 'marquee') {
        const m = this.marquee;
        this.marquee = null;
        if (m && (Math.abs(m.x2 - m.x1) > 6 || Math.abs(m.y2 - m.y1) > 6)) {
          const minX = Math.min(m.x1, m.x2), maxX = Math.max(m.x1, m.x2);
          const minY = Math.min(m.y1, m.y2), maxY = Math.max(m.y1, m.y2);
          const hits = this.store.currentDiagram.nodes
            .filter(n => n.x + n.w >= minX && n.x <= maxX && n.y + n.h >= minY && n.y <= maxY)
            .map(n => n.id);
          this.store.selectNodes(hits);
        } else {
          this.render();
        }
      }
    });

    // Double-click to inline edit node text or edge label
    this.svg.addEventListener('dblclick', (e) => {
      if (this.store.isReadOnly()) return;
      const nodeEl = e.target.closest('.jf-node');
      if (nodeEl) {
        e.stopPropagation();
        this.startInlineEditNode(nodeEl.getAttribute('data-node-id'));
        return;
      }
      const edgeEl = e.target.closest('.jf-edge-hit, .jf-edge-label');
      if (edgeEl) {
        e.stopPropagation();
        this.startInlineEditEdge(edgeEl.getAttribute('data-edge-id'));
        return;
      }
      // Double-click empty canvas => quickly add a process step there!
      const worldPt = this.clientToWorld(e.clientX, e.clientY);
      const node = this.store.addNode('process', worldPt.x, worldPt.y);
      if (node) setTimeout(() => this.startInlineEditNode(node.id), 30);
    });

    // Context menu
    this.svg.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      if (!this.callbacks.onContextMenu) return;
      const nodeEl = e.target.closest('.jf-node');
      if (nodeEl) {
        const id = nodeEl.getAttribute('data-node-id');
        if (!this.store.selectedNodeIds.has(id)) this.store.selectNode(id, false);
        this.callbacks.onContextMenu({ kind: 'node', id, clientX: e.clientX, clientY: e.clientY });
        return;
      }
      const edgeEl = e.target.closest('.jf-edge-hit, .jf-edge-label');
      if (edgeEl) {
        const id = edgeEl.getAttribute('data-edge-id');
        this.store.selectEdge(id);
        this.callbacks.onContextMenu({ kind: 'edge', id, clientX: e.clientX, clientY: e.clientY });
        return;
      }
      const worldPt = this.clientToWorld(e.clientX, e.clientY);
      this.callbacks.onContextMenu({ kind: 'canvas', worldPt, clientX: e.clientX, clientY: e.clientY });
    });

    // Note tooltip hover
    this.svg.addEventListener('mouseover', (e) => {
      const badge = e.target.closest('.jf-note-badge');
      if (!badge) return;
      const node = this.store.getNode(badge.getAttribute('data-node-id'));
      if (!node || !node.note) return;
      this.tooltip.textContent = node.note;
      const rect = this.container.getBoundingClientRect();
      this.tooltip.style.left = `${Math.min(rect.width - 270, e.clientX - rect.left + 14)}px`;
      this.tooltip.style.top = `${Math.max(10, e.clientY - rect.top - 10)}px`;
      this.tooltip.classList.remove('hidden');
    });
    this.svg.addEventListener('mouseout', (e) => {
      if (e.target.closest('.jf-note-badge')) {
        this.tooltip.classList.add('hidden');
      }
    });

    // Drag & Drop shapes from left palette
    this.container.addEventListener('dragover', (e) => {
      if (this.store.isReadOnly()) return;
      if (e.dataTransfer.types.includes('application/x-jimmyflow-shape')) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
      }
    });
    this.container.addEventListener('drop', (e) => {
      if (this.store.isReadOnly()) return;
      const shapeType = e.dataTransfer.getData('application/x-jimmyflow-shape');
      if (!shapeType) return;
      e.preventDefault();
      const pt = this.clientToWorld(e.clientX, e.clientY);
      const node = this.store.addNode(shapeType, pt.x, pt.y);
      if (node) setTimeout(() => this.startInlineEditNode(node.id), 30);
    });

    // Minimap click/drag to pan
    let miniDragging = false;
    const panToMinimap = (e) => {
      if (!this._minimapTransform) return;
      const mRect = this.minimapSvg.getBoundingClientRect();
      const mx = e.clientX - mRect.left;
      const my = e.clientY - mRect.top;
      const { s, ox, oy } = this._minimapTransform;
      const wx = (mx - ox) / s;
      const wy = (my - oy) / s;
      const cRect = this.svg.getBoundingClientRect();
      this.tx = cRect.width / 2 - wx * this.scale;
      this.ty = cRect.height / 2 - wy * this.scale;
      this.updateTransform();
    };
    this.minimapSvg.addEventListener('mousedown', (e) => {
      e.stopPropagation();
      miniDragging = true;
      panToMinimap(e);
    });
    window.addEventListener('mousemove', (e) => { if (miniDragging) panToMinimap(e); });
    window.addEventListener('mouseup', () => { miniDragging = false; });
  }
};
