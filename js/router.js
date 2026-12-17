// JimmyFlow Edge Router & Hierarchical Auto-Layout
// Computes crisp orthogonal (with rounded corners), bezier, and straight connector paths,
// exact label anchors, diagram bounds, and clean TB/LR flowchart auto-layout.

window.JF = window.JF || {};

JF.Router = {
  // Choose best ports automatically when edge uses 'auto'
  resolvePorts(fromNode, fromPort, toNode, toPort) {
    const fcx = fromNode.x + fromNode.w / 2;
    const fcy = fromNode.y + fromNode.h / 2;
    const tcx = toNode.x + toNode.w / 2;
    const tcy = toNode.y + toNode.h / 2;
    const dx = tcx - fcx;
    const dy = tcy - fcy;

    let fp = fromPort;
    let tp = toPort;

    if (!fp || fp === 'auto') {
      if (Math.abs(dy) >= Math.abs(dx)) {
        fp = dy >= 0 ? 'bottom' : 'top';
      } else {
        fp = dx >= 0 ? 'right' : 'left';
      }
    }
    if (!tp || tp === 'auto') {
      if (Math.abs(dy) >= Math.abs(dx)) {
        tp = dy >= 0 ? 'top' : 'bottom';
      } else {
        tp = dx >= 0 ? 'left' : 'right';
      }
    }
    return { fromPort: fp, toPort: tp };
  },

  // Compute polyline points for orthogonal routing between two ports
  computeOrthogonalPoints(p1, p2, fromNode, toNode) {
    const M = 24;
    const s = { x: p1.x + p1.nx * M, y: p1.y + p1.ny * M };
    const e = { x: p2.x + p2.nx * M, y: p2.y + p2.ny * M };

    const pts = [{ x: p1.x, y: p1.y }, s];
    const fHoriz = p1.nx !== 0;
    const tHoriz = p2.nx !== 0;

    // Check if direct alignment (almost straight)
    const eps = 4;

    if (fHoriz && tHoriz) {
      // Both horizontal ports (left/right)
      if (p1.nx === -p2.nx) {
        // Facing each other (right -> left or left -> right)
        const forward = (p1.nx > 0 && e.x >= s.x) || (p1.nx < 0 && e.x <= s.x);
        if (forward) {
          if (Math.abs(p1.y - p2.y) <= eps) {
            return [{ x: p1.x, y: p1.y }, { x: p2.x, y: p2.y }];
          }
          const midX = (s.x + e.x) / 2;
          pts.push({ x: midX, y: s.y }, { x: midX, y: e.y });
        } else {
          // Detour vertically around nodes
          const midY = this._detourY(fromNode, toNode, s.y, e.y, M);
          pts.push({ x: s.x, y: midY }, { x: e.x, y: midY });
        }
      } else {
        // Same side (right -> right or left -> left)
        const outerX = p1.nx > 0 ? Math.max(s.x, e.x) : Math.min(s.x, e.x);
        pts.push({ x: outerX, y: s.y }, { x: outerX, y: e.y });
      }
    } else if (!fHoriz && !tHoriz) {
      // Both vertical ports (top/bottom)
      if (p1.ny === -p2.ny) {
        const forward = (p1.ny > 0 && e.y >= s.y) || (p1.ny < 0 && e.y <= s.y);
        if (forward) {
          if (Math.abs(p1.x - p2.x) <= eps) {
            return [{ x: p1.x, y: p1.y }, { x: p2.x, y: p2.y }];
          }
          const midY = (s.y + e.y) / 2;
          pts.push({ x: s.x, y: midY }, { x: e.x, y: midY });
        } else {
          // Detour horizontally around nodes
          const midX = this._detourX(fromNode, toNode, s.x, e.x, M);
          pts.push({ x: midX, y: s.y }, { x: midX, y: e.y });
        }
      } else {
        // Same side (top -> top or bottom -> bottom)
        const outerY = p1.ny > 0 ? Math.max(s.y, e.y) : Math.min(s.y, e.y);
        pts.push({ x: s.x, y: outerY }, { x: e.x, y: outerY });
      }
    } else if (fHoriz && !tHoriz) {
      // Source horizontal, target vertical
      const sTowardE = (p1.nx > 0 && e.x >= s.x) || (p1.nx < 0 && e.x <= s.x);
      const eTowardS = (p2.ny > 0 && s.y >= e.y) || (p2.ny < 0 && s.y <= e.y);
      if (sTowardE && eTowardS) {
        // Single clean L-bend at (e.x, s.y)
        pts.push({ x: e.x, y: s.y });
      } else {
        // Need an intermediate jog
        const midY = eTowardS ? s.y : (p2.ny > 0 ? Math.max(e.y, fromNode.y + fromNode.h + M) : Math.min(e.y, fromNode.y - M));
        if (sTowardE) {
          const midX = (s.x + e.x) / 2;
          pts.push({ x: midX, y: s.y }, { x: midX, y: e.y });
        } else {
          pts.push({ x: s.x, y: midY }, { x: e.x, y: midY });
        }
      }
    } else {
      // Source vertical, target horizontal
      const sTowardE = (p1.ny > 0 && e.y >= s.y) || (p1.ny < 0 && e.y <= s.y);
      const eTowardS = (p2.nx > 0 && s.x >= e.x) || (p2.nx < 0 && s.x <= e.x);
      if (sTowardE && eTowardS) {
        // Single clean L-bend at (s.x, e.y)
        pts.push({ x: s.x, y: e.y });
      } else {
        if (sTowardE) {
          const midY = (s.y + e.y) / 2;
          pts.push({ x: s.x, y: midY }, { x: e.x, y: midY });
        } else {
          const midX = eTowardS ? s.x : (p2.nx > 0 ? Math.max(e.x, fromNode.x + fromNode.w + M) : Math.min(e.x, fromNode.x - M));
          pts.push({ x: midX, y: s.y }, { x: midX, y: e.y });
        }
      }
    }

    pts.push(e, { x: p2.x, y: p2.y });
    return this.simplifyOrthogonal(pts);
  },

  _detourY(fromNode, toNode, sy, ey, M) {
    const gapTop = Math.max(fromNode.y, toNode.y);
    const gapBot = Math.min(fromNode.y + fromNode.h, toNode.y + toNode.h);
    if (gapTop - gapBot >= M * 1.4) {
      return (gapTop + gapBot) / 2;
    }
    const above = Math.min(fromNode.y, toNode.y) - M;
    const below = Math.max(fromNode.y + fromNode.h, toNode.y + toNode.h) + M;
    const mid = (sy + ey) / 2;
    return Math.abs(mid - above) < Math.abs(mid - below) ? above : below;
  },

  _detourX(fromNode, toNode, sx, ex, M) {
    const gapLeft = Math.max(fromNode.x, toNode.x);
    const gapRight = Math.min(fromNode.x + fromNode.w, toNode.x + toNode.w);
    if (gapLeft - gapRight >= M * 1.4) {
      return (gapLeft + gapRight) / 2;
    }
    const leftSide = Math.min(fromNode.x, toNode.x) - M;
    const rightSide = Math.max(fromNode.x + fromNode.w, toNode.x + toNode.w) + M;
    const mid = (sx + ex) / 2;
    return Math.abs(mid - leftSide) < Math.abs(mid - rightSide) ? leftSide : rightSide;
  },

  simplifyOrthogonal(pts) {
    // Remove duplicate points and collinear intermediate points
    const dedup = [];
    for (const p of pts) {
      const prev = dedup[dedup.length - 1];
      if (!prev || Math.hypot(p.x - prev.x, p.y - prev.y) > 0.5) {
        dedup.push({ x: Math.round(p.x * 10) / 10, y: Math.round(p.y * 10) / 10 });
      }
    }
    if (dedup.length <= 2) return dedup;

    const clean = [dedup[0]];
    for (let i = 1; i < dedup.length - 1; i++) {
      const a = clean[clean.length - 1];
      const b = dedup[i];
      const c = dedup[i + 1];
      const sameX = Math.abs(a.x - b.x) < 0.8 && Math.abs(b.x - c.x) < 0.8;
      const sameY = Math.abs(a.y - b.y) < 0.8 && Math.abs(b.y - c.y) < 0.8;
      if (!sameX && !sameY) {
        clean.push(b);
      }
    }
    clean.push(dedup[dedup.length - 1]);
    return clean;
  },

  buildRoundedPolylinePath(pts, radius = 8) {
    if (!pts.length) return '';
    if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
    if (pts.length === 2) return `M ${pts[0].x} ${pts[0].y} L ${pts[1].x} ${pts[1].y}`;

    let d = `M ${pts[0].x} ${pts[0].y}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const prev = pts[i - 1];
      const curr = pts[i];
      const next = pts[i + 1];
      const v1x = prev.x - curr.x;
      const v1y = prev.y - curr.y;
      const v2x = next.x - curr.x;
      const v2y = next.y - curr.y;
      const len1 = Math.hypot(v1x, v1y);
      const len2 = Math.hypot(v2x, v2y);
      const r = Math.min(radius, len1 / 2, len2 / 2);
      if (r < 1) {
        d += ` L ${curr.x} ${curr.y}`;
      } else {
        const pAx = curr.x + (v1x / len1) * r;
        const pAy = curr.y + (v1y / len1) * r;
        const pBx = curr.x + (v2x / len2) * r;
        const pBy = curr.y + (v2y / len2) * r;
        d += ` L ${pAx.toFixed(1)} ${pAy.toFixed(1)} Q ${curr.x} ${curr.y} ${pBx.toFixed(1)} ${pBy.toFixed(1)}`;
      }
    }
    const last = pts[pts.length - 1];
    d += ` L ${last.x} ${last.y}`;
    return d;
  },

  polylineMidpoint(pts) {
    if (pts.length < 2) return pts[0] || { x: 0, y: 0 };
    let total = 0;
    const segs = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const len = Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y);
      segs.push(len);
      total += len;
    }
    const half = total / 2;
    let acc = 0;
    for (let i = 0; i < segs.length; i++) {
      if (acc + segs[i] >= half && segs[i] > 0) {
        const t = (half - acc) / segs[i];
        return {
          x: pts[i].x + (pts[i + 1].x - pts[i].x) * t,
          y: pts[i].y + (pts[i + 1].y - pts[i].y) * t
        };
      }
      acc += segs[i];
    }
    return pts[Math.floor(pts.length / 2)];
  },

  // Compute full edge geometry: { d, labelPos, p1, p2, fromPort, toPort }
  routeEdge(edge, fromNode, toNode) {
    const resolved = this.resolvePorts(fromNode, edge.fromPort, toNode, edge.toPort);
    const p1 = JF.getPortPosition(fromNode, resolved.fromPort);
    const p2 = JF.getPortPosition(toNode, resolved.toPort);
    const type = edge.type || 'orthogonal';

    if (type === 'straight') {
      return {
        d: `M ${p1.x} ${p1.y} L ${p2.x} ${p2.y}`,
        labelPos: { x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2 },
        p1, p2,
        fromPort: resolved.fromPort,
        toPort: resolved.toPort
      };
    }

    if (type === 'bezier') {
      const dist = Math.hypot(p2.x - p1.x, p2.y - p1.y);
      const ctrl = Math.max(44, Math.min(180, dist * 0.42));
      const c1x = p1.x + p1.nx * ctrl;
      const c1y = p1.y + p1.ny * ctrl;
      const c2x = p2.x + p2.nx * ctrl;
      const c2y = p2.y + p2.ny * ctrl;
      // Cubic bezier midpoint at t=0.5
      const lx = 0.125 * p1.x + 0.375 * c1x + 0.375 * c2x + 0.125 * p2.x;
      const ly = 0.125 * p1.y + 0.375 * c1y + 0.375 * c2y + 0.125 * p2.y;
      return {
        d: `M ${p1.x} ${p1.y} C ${c1x.toFixed(1)} ${c1y.toFixed(1)}, ${c2x.toFixed(1)} ${c2y.toFixed(1)}, ${p2.x} ${p2.y}`,
        labelPos: { x: lx, y: ly },
        p1, p2,
        fromPort: resolved.fromPort,
        toPort: resolved.toPort
      };
    }

    // Default: orthogonal with rounded corners
    const pts = this.computeOrthogonalPoints(p1, p2, fromNode, toNode);
    return {
      d: this.buildRoundedPolylinePath(pts, 8),
      labelPos: this.polylineMidpoint(pts),
      points: pts,
      p1, p2,
      fromPort: resolved.fromPort,
      toPort: resolved.toPort
    };
  },

  // Compute bounding box of all nodes (with optional margin)
  computeBounds(diagram) {
    const nodes = diagram?.nodes || [];
    if (!nodes.length) {
      return { minX: 0, minY: 0, maxX: 600, maxY: 400, width: 600, height: 400 };
    }
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const n of nodes) {
      minX = Math.min(minX, n.x);
      minY = Math.min(minY, n.y);
      maxX = Math.max(maxX, n.x + n.w);
      maxY = Math.max(maxY, n.y + n.h);
    }
    return {
      minX, minY, maxX, maxY,
      width: Math.max(100, maxX - minX),
      height: Math.max(100, maxY - minY)
    };
  },

  // Hierarchical BFS Layered Auto-Layout (TB = top-to-bottom, LR = left-to-right)
  autoLayout(diagram, direction = 'TB') {
    const flowNodes = diagram.nodes.filter(n => !JF.getShape(n.type).isContainer);
    if (!flowNodes.length) return;

    const nodeMap = new Map(flowNodes.map(n => [n.id, n]));
    const outAdj = new Map();
    const inDeg = new Map();
    flowNodes.forEach(n => {
      outAdj.set(n.id, []);
      inDeg.set(n.id, 0);
    });

    for (const e of diagram.edges) {
      if (nodeMap.has(e.from) && nodeMap.has(e.to) && e.from !== e.to) {
        outAdj.get(e.from).push(e.to);
        inDeg.set(e.to, (inDeg.get(e.to) || 0) + 1);
      }
    }

    // Pick roots: nodes with in-degree 0 (or terminator nodes first), fallback to first node
    const roots = flowNodes
      .filter(n => (inDeg.get(n.id) || 0) === 0)
      .sort((a, b) => (a.type === 'terminator' ? -1 : 0) - (b.type === 'terminator' ? -1 : 0));
    if (!roots.length) roots.push(flowNodes[0]);

    // Assign layers via BFS with cycle protection
    const layer = new Map();
    const queue = [];
    roots.forEach(r => {
      layer.set(r.id, 0);
      queue.push(r.id);
    });

    const visitedEdges = new Set();
    while (queue.length) {
      const u = queue.shift();
      const lu = layer.get(u);
      for (const v of outAdj.get(u) || []) {
        const key = `${u}->${v}`;
        if (visitedEdges.has(key)) continue;
        visitedEdges.add(key);
        if (!layer.has(v)) {
          layer.set(v, lu + 1);
          queue.push(v);
        }
      }
    }

    // Any disconnected nodes get placed into subsequent layers
    let maxL = Math.max(0, ...Array.from(layer.values()));
    for (const n of flowNodes) {
      if (!layer.has(n.id)) {
        layer.set(n.id, ++maxL);
      }
    }

    // Group by layer
    const layers = [];
    for (const n of flowNodes) {
      const l = layer.get(n.id);
      if (!layers[l]) layers[l] = [];
      layers[l].push(n);
    }

    const gapMain = direction === 'TB' ? 66 : 80;
    const gapCross = direction === 'TB' ? 56 : 48;

    // Order nodes in each layer by average parent position to minimize crossings
    const parentPos = new Map();
    let mainCursor = 60;

    if (direction === 'TB') {
      const layerSizes = layers.map(row => {
        const totalW = row.reduce((s, n) => s + n.w, 0) + Math.max(0, row.length - 1) * gapCross;
        const maxH = Math.max(...row.map(n => n.h));
        return { totalW, maxH };
      });
      const widest = Math.max(...layerSizes.map(s => s.totalW), 400);
      const centerAxis = 60 + widest / 2;

      layers.forEach((row, idx) => {
        if (idx > 0) {
          row.sort((a, b) => {
            const pa = this._avgParentOrder(a.id, diagram.edges, parentPos);
            const pb = this._avgParentOrder(b.id, diagram.edges, parentPos);
            return pa - pb;
          });
        }
        const { totalW, maxH } = layerSizes[idx];
        let xCursor = centerAxis - totalW / 2;
        row.forEach(n => {
          n.x = JF.snap(xCursor, 10);
          n.y = JF.snap(mainCursor + (maxH - n.h) / 2, 10);
          parentPos.set(n.id, n.x + n.w / 2);
          xCursor += n.w + gapCross;
        });
        mainCursor += maxH + gapMain;
      });

      // Re-assign clean TB ports
      for (const e of diagram.edges) {
        const fn = nodeMap.get(e.from);
        const tn = nodeMap.get(e.to);
        if (!fn || !tn) continue;
        const lf = layer.get(fn.id);
        const lt = layer.get(tn.id);
        if (lt > lf) {
          e.fromPort = 'bottom';
          e.toPort = 'top';
        } else if (lt === lf) {
          e.fromPort = tn.x >= fn.x ? 'right' : 'left';
          e.toPort = tn.x >= fn.x ? 'left' : 'right';
        } else {
          // Back edge (loop)
          e.fromPort = fn.x <= tn.x ? 'left' : 'right';
          e.toPort = fn.x <= tn.x ? 'left' : 'right';
        }
      }
    } else {
      // Left-to-Right (LR)
      const layerSizes = layers.map(col => {
        const totalH = col.reduce((s, n) => s + n.h, 0) + Math.max(0, col.length - 1) * gapCross;
        const maxW = Math.max(...col.map(n => n.w));
        return { totalH, maxW };
      });
      const tallest = Math.max(...layerSizes.map(s => s.totalH), 320);
      const centerAxis = 60 + tallest / 2;

      layers.forEach((col, idx) => {
        if (idx > 0) {
          col.sort((a, b) => {
            const pa = this._avgParentOrder(a.id, diagram.edges, parentPos);
            const pb = this._avgParentOrder(b.id, diagram.edges, parentPos);
            return pa - pb;
          });
        }
        const { totalH, maxW } = layerSizes[idx];
        let yCursor = centerAxis - totalH / 2;
        col.forEach(n => {
          n.x = JF.snap(mainCursor + (maxW - n.w) / 2, 10);
          n.y = JF.snap(yCursor, 10);
          parentPos.set(n.id, n.y + n.h / 2);
          yCursor += n.h + gapCross;
        });
        mainCursor += maxW + gapMain;
      });

      for (const e of diagram.edges) {
        const fn = nodeMap.get(e.from);
        const tn = nodeMap.get(e.to);
        if (!fn || !tn) continue;
        const lf = layer.get(fn.id);
        const lt = layer.get(tn.id);
        if (lt > lf) {
          e.fromPort = 'right';
          e.toPort = 'left';
        } else if (lt === lf) {
          e.fromPort = tn.y >= fn.y ? 'bottom' : 'top';
          e.toPort = tn.y >= fn.y ? 'top' : 'bottom';
        } else {
          // Back edge (loop)
          e.fromPort = 'bottom';
          e.toPort = 'bottom';
        }
      }
    }
  },

  _avgParentOrder(nodeId, edges, parentPos) {
    const vals = [];
    for (const e of edges) {
      if (e.to === nodeId && parentPos.has(e.from)) {
        vals.push(parentPos.get(e.from));
      }
    }
    if (!vals.length) return 0;
    return vals.reduce((a, b) => a + b, 0) / vals.length;
  }
};
