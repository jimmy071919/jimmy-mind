// JimmyFlow Exporter & Importer
// Zero-dependency WYSIWYG SVG, 2x Retina PNG, Mermaid flowchart (.mmd), and JSON import/export.
// Exports directly via browser file download.

window.JF = window.JF || {};

JF.Exporter = {
  escapeXml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  },

  buildStandaloneSVG(diagram) {
    const theme = JF.THEMES[diagram.theme] || JF.THEMES.light;
    const b = JF.Router.computeBounds(diagram);
    const pad = 48;
    const width = Math.ceil(b.width + pad * 2);
    const height = Math.ceil(b.height + pad * 2);
    const ox = -b.minX + pad;
    const oy = -b.minY + pad;

    const parts = [];
    parts.push('<?xml version="1.0" encoding="UTF-8"?>');
    parts.push(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">`);

    // Defs: arrow markers for every unique edge color
    const colors = new Set([theme.edgeStroke]);
    for (const e of diagram.edges) {
      if (e.style && e.style.stroke) colors.add(e.style.stroke);
    }
    const markerMap = new Map();
    let idx = 0;
    parts.push('<defs>');
    for (const color of colors) {
      const endId = `arr-end-${idx}`;
      const startId = `arr-start-${idx}`;
      markerMap.set(color, { endId, startId });
      idx++;
      parts.push(`<marker id="${endId}" viewBox="0 0 10 10" refX="8.8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse" markerUnits="strokeWidth"><path d="M 0 1.2 L 9.5 5 L 0 8.8 z" fill="${color}"/></marker>`);
      parts.push(`<marker id="${startId}" viewBox="0 0 10 10" refX="1.2" refY="5" markerWidth="7" markerHeight="7" orient="auto" markerUnits="strokeWidth"><path d="M 10 1.2 L 0.5 5 L 10 8.8 z" fill="${color}"/></marker>`);
    }
    parts.push('</defs>');

    // Background
    parts.push(`<rect x="0" y="0" width="${width}" height="${height}" fill="${theme.bg}"/>`);
    parts.push(`<g transform="translate(${ox}, ${oy})">`);

    const nodeMap = new Map(diagram.nodes.map(n => [n.id, n]));
    const sorted = [...diagram.nodes].sort((a, bNode) => (a.zIndex || 0) - (bNode.zIndex || 0));

    // 1. Containers (swimlanes/groups) first
    for (const n of sorted) {
      if (JF.getShape(n.type).isContainer) {
        parts.push(this._nodeToSvg(n, theme));
      }
    }

    // 2. Edges
    for (const edge of diagram.edges) {
      const fn = nodeMap.get(edge.from);
      const tn = nodeMap.get(edge.to);
      if (!fn || !tn) continue;
      const geom = JF.Router.routeEdge(edge, fn, tn);
      const stroke = (edge.style && edge.style.stroke) || theme.edgeStroke;
      const sw = Number((edge.style && edge.style.strokeWidth) || 2);
      const dash = edge.style && edge.style.dashed ? ' stroke-dasharray="6 4"' : '';
      const markers = markerMap.get(stroke) || markerMap.get(theme.edgeStroke);
      const mEnd = edge.arrowEnd !== 'none' && markers ? ` marker-end="url(#${markers.endId})"` : '';
      const mStart = edge.arrowStart === 'arrow' && markers ? ` marker-start="url(#${markers.startId})"` : '';

      parts.push(`<path d="${geom.d}" fill="none" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"${dash}${mStart}${mEnd}/>`);

      if (edge.label && edge.label.trim()) {
        const fontSize = 12;
        const textW = JF.measureTextWidth(edge.label, fontSize, '600', 'normal');
        const boxW = Math.max(24, textW + 16);
        const boxH = 22;
        const labelColor = (edge.style && edge.style.textColor) || theme.edgeLabelText;
        parts.push(`<g transform="translate(${geom.labelPos.x.toFixed(1)}, ${geom.labelPos.y.toFixed(1)})">`);
        parts.push(`<rect x="${(-boxW / 2).toFixed(1)}" y="${(-boxH / 2).toFixed(1)}" width="${boxW.toFixed(1)}" height="${boxH}" rx="10" fill="${theme.edgeLabelBg}" stroke="${stroke}" stroke-width="1" stroke-opacity="0.55"/>`);
        parts.push(`<text x="0" y="4" text-anchor="middle" fill="${labelColor}" font-family='${this.escapeXml(JF.FONT_FAMILY)}' font-size="${fontSize}" font-weight="600">${this.escapeXml(edge.label)}</text>`);
        parts.push('</g>');
      }
    }

    // 3. Regular nodes
    for (const n of sorted) {
      if (!JF.getShape(n.type).isContainer) {
        parts.push(this._nodeToSvg(n, theme));
      }
    }

    parts.push('</g></svg>');
    return { svg: parts.join('\n'), width, height };
  },

  _nodeToSvg(node, theme) {
    const shape = JF.getShape(node.type);
    const st = JF.resolveNodeStyle(node, theme);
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

    const out = [`<g transform="translate(${node.x}, ${node.y})">`];
    out.push(shape.svgMarkup(node.w, node.h, st));
    out.push(`<text x="${textX}" y="${startY.toFixed(1)}" text-anchor="${anchor}" fill="${st.textColor}" font-family='${this.escapeXml(JF.FONT_FAMILY)}' font-size="${st.fontSize}" font-weight="${st.fontWeight}" font-style="${st.fontStyle}">`);
    lines.forEach((line, i) => {
      out.push(`<tspan x="${textX}" dy="${i === 0 ? 0 : lineH}">${this.escapeXml(line || ' ')}</tspan>`);
    });
    out.push('</text></g>');
    return out.join('\n');
  },

  async svgToPngBlob(svgString, width, height, scale = 2) {
    const blob = new Blob([svgString], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    try {
      const img = await new Promise((resolve, reject) => {
        const i = new Image();
        i.onload = () => resolve(i);
        i.onerror = reject;
        i.src = url;
      });
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      const ctx = canvas.getContext('2d');
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, width, height);
      const pngBlob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
      if (pngBlob) return pngBlob;
      const dataUrl = canvas.toDataURL('image/png');
      const res = await fetch(dataUrl);
      return await res.blob();
    } finally {
      URL.revokeObjectURL(url);
    }
  },

  async svgToPngDataUrl(svgString, width, height, scale = 2) {
    const pngBlob = await this.svgToPngBlob(svgString, width, height, scale);
    return await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(pngBlob);
    });
  },

  // ---- Mermaid Flowchart Export ----
  toMermaid(diagram) {
    const lines = ['flowchart TD'];
    const idMap = new Map();
    diagram.nodes.forEach((n, idx) => {
      const safe = 'N' + (idx + 1);
      idMap.set(n.id, safe);
    });

    const escLabel = (t) => String(t || '').replace(/"/g, "'").replace(/\n/g, '<br/>');

    for (const n of diagram.nodes) {
      if (JF.getShape(n.type).isContainer) continue;
      const mid = idMap.get(n.id);
      const txt = escLabel(n.text || n.type);
      let decl = `${mid}["${txt}"]`;
      if (n.type === 'terminator') decl = `${mid}(["${txt}"])`;
      else if (n.type === 'rounded') decl = `${mid}("${txt}")`;
      else if (n.type === 'decision') decl = `${mid}{"${txt}"}`;
      else if (n.type === 'io') decl = `${mid}[/"${txt}"/]`;
      else if (n.type === 'database') decl = `${mid}[("${txt}")]`;
      else if (n.type === 'subprocess') decl = `${mid}[["${txt}"]]`;
      else if (n.type === 'preparation') decl = `${mid}{{"${txt}"}}`;
      else if (n.type === 'connector') decl = `${mid}(("${txt}"))`;
      lines.push('  ' + decl);
    }

    for (const e of diagram.edges) {
      const a = idMap.get(e.from);
      const b = idMap.get(e.to);
      if (!a || !b) continue;
      const isDash = e.style && e.style.dashed;
      const noArrow = e.arrowEnd === 'none';
      const arrow = isDash ? (noArrow ? '-.-' : '-.->') : (noArrow ? '---' : '-->');
      if (e.label && e.label.trim()) {
        const lbl = e.label.trim().replace(/\|/g, '/');
        lines.push(`  ${a} ${arrow}|${lbl}| ${b}`);
      } else {
        lines.push(`  ${a} ${arrow} ${b}`);
      }
    }
    return lines.join('\n') + '\n';
  },

  // ---- Mermaid Flowchart Import ----
  fromMermaid(rawText, fallbackTitle = '匯入的 Mermaid 流程圖') {
    const cleaned = String(rawText || '')
      .replace(/^```(?:mermaid)?\s*/i, '')
      .replace(/```\s*$/, '');
    const lines = cleaned.split(/\r?\n/);

    let direction = 'TB';
    const nodeMap = new Map();
    const nodes = [];
    const edges = [];

    const parseNodeToken = (token) => {
      const s = token.trim();
      if (!s) return null;
      const patterns = [
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\(\[(.*?)\]\)$/, type: 'terminator' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[\((.*?)\)\]$/, type: 'database' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[\[(.*?)\]\]$/, type: 'subprocess' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\{\{(.*?)\}\}$/, type: 'preparation' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\(\((.*?)\)\)$/, type: 'connector' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[\/(.*?)\/\]$/, type: 'io' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\{(.*?)\}$/, type: 'decision' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\((.*?)\)$/, type: 'rounded' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)\[(.*?)\]$/, type: 'process' },
        { re: /^([A-Za-z0-9_\-\u4e00-\u9fff]+)$/, type: null }
      ];

      for (const p of patterns) {
        const m = s.match(p.re);
        if (m) {
          const rawId = m[1];
          const rawText = m[2] !== undefined ? m[2].replace(/^["']|["']$/g, '').replace(/<br\s*\/?>/gi, '\n') : null;
          let existing = nodeMap.get(rawId);
          if (!existing) {
            const shape = JF.getShape(p.type || 'process');
            existing = {
              id: JF.uid('n'),
              type: p.type || 'process',
              x: 0, y: 0,
              w: shape.defaultW, h: shape.defaultH,
              text: rawText !== null ? rawText : rawId,
              note: '',
              style: {},
              zIndex: nodes.length + 1
            };
            nodeMap.set(rawId, existing);
            nodes.push(existing);
          } else if (p.type) {
            const shape = JF.getShape(p.type);
            existing.type = p.type;
            existing.w = shape.defaultW;
            existing.h = shape.defaultH;
            if (rawText !== null) existing.text = rawText;
          }
          return existing;
        }
      }
      return null;
    };

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line || line.startsWith('%%') || line.startsWith('style ') || line.startsWith('classDef ')) continue;

      const dirMatch = line.match(/^(?:flowchart|graph)\s+(TD|TB|LR|RL|BT)/i);
      if (dirMatch) {
        const d = dirMatch[1].toUpperCase();
        direction = (d === 'LR' || d === 'RL') ? 'LR' : 'TB';
        continue;
      }

      // Edge patterns: A -->|label| B, A -- label --> B, A -.->|label| B, A --- B
      const edgeRe = /^(.+?)\s*(-->|-.->|---|-\.-|==>|--\s+([^->]+?)\s+-->)\s*(?:\|([^|]*)\|)?\s*(.+)$/;
      const em = line.match(edgeRe);
      if (em) {
        const leftTok = em[1].trim();
        const op = em[2].trim();
        const inlineLbl = (em[3] || em[4] || '').trim();
        const rightTok = em[5].trim();
        const fromNode = parseNodeToken(leftTok);
        const toNode = parseNodeToken(rightTok);
        if (fromNode && toNode) {
          const dashed = op.includes('-.');
          const noArrow = op === '---' || op === '-.-';
          edges.push({
            id: JF.uid('e'),
            from: fromNode.id,
            fromPort: direction === 'LR' ? 'right' : 'bottom',
            to: toNode.id,
            toPort: direction === 'LR' ? 'left' : 'top',
            label: inlineLbl,
            type: 'orthogonal',
            arrowStart: 'none',
            arrowEnd: noArrow ? 'none' : 'arrow',
            style: dashed ? { dashed: true } : {}
          });
        }
        continue;
      }

      // Standalone node declaration
      parseNodeToken(line);
    }

    const now = new Date().toISOString().slice(0, 19);
    const diagram = {
      id: 'flow_' + Date.now().toString(36),
      title: fallbackTitle,
      createdAt: now,
      updatedAt: now,
      theme: 'light',
      bgPattern: 'grid',
      snapToGrid: true,
      defaultEdgeType: 'orthogonal',
      nodes,
      edges
    };

    if (diagram.nodes.length > 0) {
      JF.Router.autoLayout(diagram, direction);
    }
    return diagram;
  },

  sanitizeFilename(raw) {
    const cleaned = String(raw || '')
      .replace(/[<>:"/\\|?*\x00-\x1f]+/g, '_')
      .replace(/^[ ._]+|[ ._]+$/g, '');
    return cleaned.slice(0, 100) || 'flowchart';
  },

  _mimeForExt(ext) {
    const map = {
      png: 'image/png',
      svg: 'image/svg+xml;charset=utf-8',
      json: 'application/json;charset=utf-8',
      mmd: 'text/plain;charset=utf-8',
      md: 'text/markdown;charset=utf-8'
    };
    return map[ext] || 'application/octet-stream';
  },

  async saveExport(store, filename, ext, content, encoding = 'utf-8') {
    const cleanExt = String(ext || '').replace(/[^a-zA-Z0-9]/g, '').toLowerCase() || 'txt';
    const safeBase = this.sanitizeFilename(filename);
    const downloadName = `${safeBase}.${cleanExt}`;

    let blob;
    if (content instanceof Blob) {
      blob = content;
    } else if (encoding === 'base64') {
      const b64 = String(content).includes(',') ? String(content).split(',', 2)[1] : String(content);
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      blob = new Blob([bytes], { type: this._mimeForExt(cleanExt) });
    } else {
      blob = new Blob([content], { type: this._mimeForExt(cleanExt) });
    }

    const href = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = href;
    a.download = downloadName;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1500);
    return { ok: true, filename: downloadName, path: downloadName };
  },

  async exportDiagram(store, format) {
    const diagram = store.currentDiagram;
    if (!diagram) return;
    const baseName = (diagram.title || 'flowchart').trim();

    if (format === 'json') {
      const content = JSON.stringify(diagram, null, 2);
      return await this.saveExport(store, baseName, 'json', content, 'utf-8');
    }
    if (format === 'mmd') {
      const content = this.toMermaid(diagram);
      return await this.saveExport(store, baseName, 'mmd', content, 'utf-8');
    }
    if (format === 'svg') {
      const { svg } = this.buildStandaloneSVG(diagram);
      return await this.saveExport(store, baseName, 'svg', svg, 'utf-8');
    }
    if (format === 'png') {
      const { svg, width, height } = this.buildStandaloneSVG(diagram);
      const pngBlob = await this.svgToPngBlob(svg, width, height, 2);
      return await this.saveExport(store, baseName, 'png', pngBlob, 'blob');
    }
  }
};
