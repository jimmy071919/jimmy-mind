// JimmyFlow Shape Library
// Standard ISO/flowchart shapes with unified SVG rendering for live canvas, palette, and export.

window.JF = window.JF || {};

JF.FONT_FAMILY = '"Noto Sans TC", "PingFang TC", "Microsoft JhengHei", system-ui, -apple-system, sans-serif';

JF.SHAPES = [
  {
    key: 'terminator',
    name: '開始 / 結束',
    category: 'basic',
    defaultW: 160,
    defaultH: 52,
    defaultText: '開始',
    defaultStyle: { fill: '#dbeafe', stroke: '#2563eb', textColor: '#1e3a8a' },
    svgMarkup(w, h, s) {
      const r = Math.min(h / 2, 28);
      return `<rect x="0" y="0" width="${w}" height="${h}" rx="${r}" ry="${r}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    preview: '<rect x="3" y="5" width="30" height="14" rx="7" />'
  },
  {
    key: 'process',
    name: '處理步驟',
    category: 'basic',
    defaultW: 160,
    defaultH: 60,
    defaultText: '處理步驟',
    defaultStyle: {},
    svgMarkup(w, h, s) {
      return `<rect x="0" y="0" width="${w}" height="${h}" rx="4" ry="4" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    preview: '<rect x="3" y="4" width="30" height="16" rx="1.5" />'
  },
  {
    key: 'rounded',
    name: '圓角步驟',
    category: 'basic',
    defaultW: 160,
    defaultH: 60,
    defaultText: '執行動作',
    defaultStyle: {},
    svgMarkup(w, h, s) {
      return `<rect x="0" y="0" width="${w}" height="${h}" rx="14" ry="14" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    preview: '<rect x="3" y="4" width="30" height="16" rx="5" />'
  },
  {
    key: 'decision',
    name: '條件判斷',
    category: 'basic',
    defaultW: 170,
    defaultH: 94,
    defaultText: '條件判斷？',
    defaultStyle: { fill: '#fef3c7', stroke: '#d97706', textColor: '#92400e' },
    svgMarkup(w, h, s) {
      const pts = `${w / 2},0 ${w},${h / 2} ${w / 2},${h} 0,${h / 2}`;
      return `<polygon points="${pts}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"${s.dashAttr}/>`;
    },
    textBounds(w, h) {
      return { x: w * 0.2, y: h * 0.2, w: w * 0.6, h: h * 0.6 };
    },
    preview: '<polygon points="18,2 34,12 18,22 2,12" />'
  },
  {
    key: 'io',
    name: '輸入 / 輸出',
    category: 'data',
    defaultW: 170,
    defaultH: 60,
    defaultText: '資料輸入/輸出',
    defaultStyle: { fill: '#dcfce7', stroke: '#16a34a', textColor: '#166534' },
    slant(w) {
      return Math.min(24, Math.max(12, w * 0.14));
    },
    svgMarkup(w, h, s) {
      const sl = this.slant(w);
      const pts = `${sl},0 ${w},0 ${w - sl},${h} 0,${h}`;
      return `<polygon points="${pts}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"${s.dashAttr}/>`;
    },
    textBounds(w, h) {
      const sl = this.slant(w);
      return { x: sl + 6, y: 6, w: Math.max(20, w - sl * 2 - 12), h: h - 12 };
    },
    portPos(node, port) {
      const sl = this.slant(node.w);
      if (port === 'left') return { x: node.x + sl / 2, y: node.y + node.h / 2, nx: -1, ny: 0 };
      if (port === 'right') return { x: node.x + node.w - sl / 2, y: node.y + node.h / 2, nx: 1, ny: 0 };
      return null;
    },
    preview: '<polygon points="8,4 34,4 28,20 2,20" />'
  },
  {
    key: 'document',
    name: '文件',
    category: 'data',
    defaultW: 160,
    defaultH: 68,
    defaultText: '文件報表',
    defaultStyle: { fill: '#ede9fe', stroke: '#7c3aed', textColor: '#5b21b6' },
    svgMarkup(w, h, s) {
      const wave = Math.min(14, h * 0.22);
      const yBase = h - wave * 0.6;
      const d = `M 0,0 L ${w},0 L ${w},${yBase} Q ${w * 0.75},${h - wave * 1.6} ${w * 0.5},${yBase} T 0,${yBase} Z`;
      return `<path d="${d}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"${s.dashAttr}/>`;
    },
    textBounds(w, h) {
      return { x: 10, y: 6, w: w - 20, h: h - 18 };
    },
    preview: '<path d="M4,4 L32,4 L32,17 Q25,13 18,17 T4,17 Z" />'
  },
  {
    key: 'database',
    name: '資料庫',
    category: 'data',
    defaultW: 150,
    defaultH: 74,
    defaultText: '資料庫',
    defaultStyle: { fill: '#e0f2fe', stroke: '#0284c7', textColor: '#075985' },
    svgMarkup(w, h, s) {
      const ry = Math.min(13, h * 0.2);
      const rx = w / 2;
      const body = `M 0,${ry} L 0,${h - ry} A ${rx},${ry} 0 0,0 ${w},${h - ry} L ${w},${ry} A ${rx},${ry} 0 0,0 0,${ry} Z`;
      const top = `M 0,${ry} A ${rx},${ry} 0 0,0 ${w},${ry}`;
      return (
        `<path d="${body}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>` +
        `<path d="${top}" fill="none" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`
      );
    },
    textBounds(w, h) {
      const ry = Math.min(13, h * 0.2);
      return { x: 10, y: ry * 1.9, w: w - 20, h: h - ry * 2.5 };
    },
    preview: '<ellipse cx="18" cy="6.5" rx="12" ry="3.2" /><path d="M6,6.5 L6,17.5 A12,3.2 0 0,0 30,17.5 L30,6.5" />'
  },
  {
    key: 'subprocess',
    name: '子流程',
    category: 'basic',
    defaultW: 164,
    defaultH: 60,
    defaultText: '子流程模組',
    defaultStyle: {},
    svgMarkup(w, h, s) {
      const inset = 14;
      return (
        `<rect x="0" y="0" width="${w}" height="${h}" rx="3" ry="3" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>` +
        `<line x1="${inset}" y1="0" x2="${inset}" y2="${h}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>` +
        `<line x1="${w - inset}" y1="0" x2="${w - inset}" y2="${h}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`
      );
    },
    textBounds(w, h) {
      return { x: 18, y: 6, w: w - 36, h: h - 12 };
    },
    preview: '<rect x="3" y="4" width="30" height="16" rx="1" /><line x1="8" y1="4" x2="8" y2="20" /><line x1="28" y1="4" x2="28" y2="20" />'
  },
  {
    key: 'preparation',
    name: '準備 / 初始',
    category: 'basic',
    defaultW: 164,
    defaultH: 58,
    defaultText: '前置準備',
    defaultStyle: {},
    svgMarkup(w, h, s) {
      const cut = Math.min(22, w * 0.16);
      const pts = `${cut},0 ${w - cut},0 ${w},${h / 2} ${w - cut},${h} ${cut},${h} 0,${h / 2}`;
      return `<polygon points="${pts}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"${s.dashAttr}/>`;
    },
    textBounds(w, h) {
      const cut = Math.min(22, w * 0.16);
      return { x: cut + 4, y: 6, w: w - cut * 2 - 8, h: h - 12 };
    },
    preview: '<polygon points="9,4 27,4 34,12 27,20 9,20 2,12" />'
  },
  {
    key: 'delay',
    name: '延遲 / 等待',
    category: 'data',
    defaultW: 156,
    defaultH: 58,
    defaultText: '等待回應',
    defaultStyle: {},
    svgMarkup(w, h, s) {
      const r = h / 2;
      const straight = Math.max(10, w - r);
      const d = `M 0,0 L ${straight},0 A ${r},${r} 0 0,1 ${straight},${h} L 0,${h} Z`;
      return `<path d="${d}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    textBounds(w, h) {
      return { x: 10, y: 6, w: w - h * 0.35 - 12, h: h - 12 };
    },
    preview: '<path d="M4,4 L22,4 A8,8 0 0,1 22,20 L4,20 Z" />'
  },
  {
    key: 'connector',
    name: '連接點',
    category: 'basic',
    defaultW: 56,
    defaultH: 56,
    defaultText: 'A',
    defaultStyle: { fill: '#f1f5f9', stroke: '#475569' },
    svgMarkup(w, h, s) {
      return `<ellipse cx="${w / 2}" cy="${h / 2}" rx="${w / 2}" ry="${h / 2}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    preview: '<circle cx="18" cy="12" r="8.5" />'
  },
  {
    key: 'group',
    name: '泳道 / 分組框',
    category: 'structure',
    defaultW: 320,
    defaultH: 240,
    defaultText: '階段 / 部門泳道',
    isContainer: true,
    defaultStyle: { fill: 'rgba(241, 245, 249, 0.55)', stroke: '#94a3b8', strokeDash: 'dashed', textColor: '#334155' },
    svgMarkup(w, h, s) {
      const hdrH = 32;
      return (
        `<rect x="0" y="0" width="${w}" height="${h}" rx="10" ry="10" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>` +
        `<line x1="0" y1="${hdrH}" x2="${w}" y2="${hdrH}" stroke="${s.stroke}" stroke-width="1" stroke-opacity="0.6"/>`
      );
    },
    textBounds(w) {
      return { x: 12, y: 2, w: w - 24, h: 28, alignTop: true };
    },
    preview: '<rect x="3" y="3" width="30" height="18" rx="3" stroke-dasharray="3 2" /><line x1="3" y1="8.5" x2="33" y2="8.5" />'
  },
  {
    key: 'note',
    name: '備註便條',
    category: 'structure',
    defaultW: 164,
    defaultH: 76,
    defaultText: '補充說明...',
    defaultStyle: { fill: '#fef9c3', stroke: '#ca8a04', textColor: '#713f12' },
    svgMarkup(w, h, s) {
      const fold = 16;
      const body = `M 0,0 L ${w - fold},0 L ${w},${fold} L ${w},${h} L 0,${h} Z`;
      const flap = `M ${w - fold},0 L ${w - fold},${fold} L ${w},${fold}`;
      return (
        `<path d="${body}" fill="${s.fill}" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"${s.dashAttr}/>` +
        `<path d="${flap}" fill="rgba(0,0,0,0.06)" stroke="${s.stroke}" stroke-width="${s.strokeWidth}" stroke-linejoin="round"/>`
      );
    },
    textBounds(w, h) {
      return { x: 10, y: 8, w: w - 22, h: h - 16 };
    },
    preview: '<path d="M4,3 L26,3 L32,9 L32,21 L4,21 Z" /><path d="M26,3 L26,9 L32,9" />'
  },
  {
    key: 'text',
    name: '純文字標籤',
    category: 'structure',
    defaultW: 140,
    defaultH: 40,
    defaultText: '說明文字',
    defaultStyle: { fill: 'transparent', stroke: 'transparent', strokeWidth: 0 },
    svgMarkup(w, h, s) {
      const stroke = s.stroke && s.stroke !== 'transparent' ? s.stroke : 'none';
      const fill = s.fill && s.fill !== 'transparent' ? s.fill : 'transparent';
      return `<rect x="0" y="0" width="${w}" height="${h}" rx="4" fill="${fill}" stroke="${stroke}" stroke-width="${s.strokeWidth}"${s.dashAttr}/>`;
    },
    preview: '<text x="18" y="16" text-anchor="middle" font-size="13" font-weight="700" stroke="none" fill="currentColor">T</text>'
  }
];

JF.SHAPE_MAP = {};
JF.SHAPES.forEach(s => { JF.SHAPE_MAP[s.key] = s; });

JF.getShape = function (type) {
  return JF.SHAPE_MAP[type] || JF.SHAPE_MAP.process;
};

JF.resolveNodeStyle = function (node, theme) {
  const shape = JF.getShape(node.type);
  const st = Object.assign({}, shape.defaultStyle || {}, node.style || {});
  let fill = st.fill !== undefined && st.fill !== '' ? st.fill : theme.nodeBg;
  let stroke = st.stroke !== undefined && st.stroke !== '' ? st.stroke : theme.nodeBorder;
  let textColor = st.textColor !== undefined && st.textColor !== '' ? st.textColor : theme.nodeText;

  // In dark/blueprint mode, soften bright pastel defaults unless user explicitly picked a color
  const userStyle = node.style || {};
  if ((theme.isDark) && !userStyle.fill && shape.defaultStyle && shape.defaultStyle.fill && shape.defaultStyle.fill !== 'transparent') {
    if (node.type === 'group') {
      fill = 'rgba(30, 41, 59, 0.48)';
    } else if (node.type === 'terminator') {
      fill = '#1e3a5f';
      stroke = '#60a5fa';
      textColor = '#e0f2fe';
    } else if (node.type === 'decision') {
      fill = '#451a03';
      stroke = '#f59e0b';
      textColor = '#fef3c7';
    } else if (node.type === 'io') {
      fill = '#052e16';
      stroke = '#4ade80';
      textColor = '#dcfce7';
    } else if (node.type === 'document') {
      fill = '#2e1065';
      stroke = '#a78bfa';
      textColor = '#ede9fe';
    } else if (node.type === 'database') {
      fill = '#082f49';
      stroke = '#38bdf8';
      textColor = '#e0f2fe';
    } else if (node.type === 'note') {
      fill = '#422006';
      stroke = '#eab308';
      textColor = '#fef9c3';
    } else if (node.type === 'connector') {
      fill = '#1e293b';
      stroke = '#94a3b8';
      textColor = '#f1f5f9';
    }
  }

  const strokeWidth = st.strokeWidth !== undefined ? Number(st.strokeWidth) : (node.type === 'text' ? 0 : 1.8);
  const strokeDash = st.strokeDash || 'solid';
  let dashAttr = '';
  if (strokeDash === 'dashed') dashAttr = ' stroke-dasharray="6 4"';
  else if (strokeDash === 'dotted') dashAttr = ' stroke-dasharray="2 3"';

  const fontSize = Number(st.fontSize) || (node.type === 'group' ? 13 : 14);
  const fontWeight = st.bold ? '700' : (node.type === 'terminator' || node.type === 'group' ? '600' : '500');
  const fontStyle = st.italic ? 'italic' : 'normal';

  return {
    fill,
    stroke,
    textColor,
    strokeWidth,
    strokeDash,
    dashAttr,
    fontSize,
    fontWeight,
    fontStyle
  };
};

JF.getPortPosition = function (node, port) {
  const shape = JF.getShape(node.type);
  if (shape.portPos) {
    const custom = shape.portPos(node, port);
    if (custom) return custom;
  }
  switch (port) {
    case 'top':
      return { x: node.x + node.w / 2, y: node.y, nx: 0, ny: -1 };
    case 'right':
      return { x: node.x + node.w, y: node.y + node.h / 2, nx: 1, ny: 0 };
    case 'bottom':
      return { x: node.x + node.w / 2, y: node.y + node.h, nx: 0, ny: 1 };
    case 'left':
      return { x: node.x, y: node.y + node.h / 2, nx: -1, ny: 0 };
    default:
      return { x: node.x + node.w / 2, y: node.y + node.h / 2, nx: 0, ny: 1 };
  }
};

// Word / CJK-aware text wrapping for SVG rendering and export
JF._measureCanvas = null;
JF.measureTextWidth = function (text, fontSize, fontWeight = '500', fontStyle = 'normal') {
  if (!JF._measureCanvas) {
    JF._measureCanvas = document.createElement('canvas').getContext('2d');
  }
  const ctx = JF._measureCanvas;
  ctx.font = `${fontStyle} ${fontWeight} ${fontSize}px ${JF.FONT_FAMILY}`;
  return ctx.measureText(text).width;
};

JF.wrapText = function (text, maxWidth, fontSize, fontWeight = '500', fontStyle = 'normal') {
  const paragraphs = String(text || '').split('\n');
  const lines = [];
  const limit = Math.max(24, maxWidth);

  for (const para of paragraphs) {
    if (para === '') {
      lines.push('');
      continue;
    }
    let current = '';
    for (const ch of para) {
      const test = current + ch;
      if (current && JF.measureTextWidth(test, fontSize, fontWeight, fontStyle) > limit) {
        lines.push(current);
        current = ch;
      } else {
        current = test;
      }
    }
    if (current) lines.push(current);
  }
  return lines.length ? lines : [''];
};
