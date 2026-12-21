import { Maximize2, Minus, Plus, Scan } from "lucide-react";
import { motion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import { useT } from "../i18n";
import { pct } from "../lib/format";
import type { TreeNode } from "../types";
import { toggleFullscreen } from "./ui";

const NODE_W = 132, NODE_H = 66, GAP_X = 20, LEVEL = 128;

export interface Placed { node: TreeNode; x: number; y: number; parent?: Placed; }

/** Placement : les feuilles affichées sont espacées, chaque parent est centré sur ses enfants. */
export function layout(root: TreeNode) {
  const placed: Placed[] = [];
  let leaves = 0;
  function place(node: TreeNode): Placed {
    const item: Placed = { node, x: 0, y: node.depth * LEVEL + NODE_H / 2 };
    if (node.children.length) {
      const children = node.children.map(place);
      children.forEach((c) => { c.parent = item; });
      item.x = (children[0].x + children[1].x) / 2;
    } else {
      item.x = leaves++ * (NODE_W + GAP_X) + NODE_W / 2;
    }
    placed.push(item);
    return item;
  }
  place(root);
  const depth = Math.max(...placed.map((p) => p.node.depth));
  return { placed, width: leaves * (NODE_W + GAP_X) - GAP_X, height: depth * LEVEL + NODE_H };
}

interface View { x: number; y: number; k: number; } // x, y = point du dessin au centre ; k = zoom

const edgePath = (p: Placed) => {
  const a = p.parent!;
  return `M${a.x},${a.y + NODE_H / 2} C${a.x},${a.y + LEVEL / 2} ${p.x},${p.y - LEVEL / 2} ${p.x},${p.y - NODE_H / 2}`;
};

/** Arbre navigable : zoom, déplacement, ajustement, mini-carte, plein écran. */
export function TreeCanvas({ root, selected, onSelect, revealed, focus, bare = false }: {
  root: TreeNode; selected: number | null; onSelect: (n: TreeNode) => void;
  revealed: number | null; focus: number | null;
  /** Sans boutons ni mini-carte (mode démo). */
  bare?: boolean;
}) {
  const t = useT();
  const { placed, width, height } = useMemo(() => layout(root), [root]);
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 900, h: 520 });
  const [view, setView] = useState<View>({ x: width / 2, y: height / 2, k: 1 });
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const zoom = (factor: number) => setView((v) => ({ ...v, k: Math.min(2.5, Math.max(0.12, v.k * factor)) }));

  const fit = useCallback(() => {
    setView({ x: width / 2, y: height / 2, k: Math.min(1.3, (size.w - 40) / width, (size.h - 40) / height) });
  }, [width, height, size.w, size.h]);

  /** Vue de départ : lisible, centrée sur la racine (« Ajuster » montre tout). */
  const home = useCallback(() => {
    const top = placed.filter((p) => p.node.on_path && p.node.depth <= 3);
    const left = Math.min(...top.map((p) => p.x)) - NODE_W, right = Math.max(...top.map((p) => p.x)) + NODE_W;
    const k = Math.min(1.15, Math.max(0.55, (size.w - 40) / (right - left)));
    const rootX = placed[placed.length - 1].x;            // la racine reste toujours visible
    const half = Math.max(0, (size.w / 2 - 90) / k);
    const x = Math.min(rootX + half, Math.max(rootX - half, (left + right) / 2));
    setView({ x, y: Math.min(height / 2, (size.h / 2 - 56) / k), k });
  }, [placed, height, size.w, size.h]);

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setSize({ w: element.clientWidth, h: element.clientHeight }));
    observer.observe(element);
    const wheel = (e: WheelEvent) => { e.preventDefault(); zoom(e.deltaY < 0 ? 1.12 : 0.89); };
    element.addEventListener("wheel", wheel, { passive: false });
    return () => { observer.disconnect(); element.removeEventListener("wheel", wheel); };
  }, []);
  useEffect(() => { home(); }, [home]);
  useEffect(() => {
    const target = placed.find((p) => p.node.id === focus);
    if (target) setView((v) => ({ x: target.x, y: target.y, k: Math.max(v.k, 0.9) }));
  }, [focus, placed]);

  const down = (e: PointerEvent) => { drag.current = { x: e.clientX, y: e.clientY, moved: false }; };
  const move = (e: PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const dx = e.clientX - d.x, dy = e.clientY - d.y;
    if (!d.moved && Math.hypot(dx, dy) < 4) return;
    if (!d.moved) e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { x: e.clientX, y: e.clientY, moved: true };
    setView((v) => ({ ...v, x: v.x - dx / v.k, y: v.y - dy / v.k }));
  };
  const up = () => { drag.current = null; };

  const tx = size.w / 2 - view.x * view.k, ty = size.h / 2 - view.y * view.k;
  const visible = (p: Placed) => revealed === null || !p.node.on_path || p.node.depth <= revealed;

  return (
    <div ref={box} className="stage-surface relative h-[560px] overflow-hidden [&:fullscreen]:h-screen [&:fullscreen]:rounded-none">
      <svg width="100%" height="100%" className="cursor-grab touch-none select-none font-mono active:cursor-grabbing"
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up} role="group" aria-label={t("forest.canvas.structure")}>
        <g transform={`translate(${tx},${ty}) scale(${view.k})`}>
          {placed.filter((p) => p.parent).map((p) => {
            const active = p.node.on_path && visible(p);
            return (
              <g key={`e${p.node.id}`}>
                <path d={edgePath(p)} fill="none" stroke="var(--line)" strokeWidth="1.5" />
                {active && <motion.path d={edgePath(p)} fill="none" stroke="var(--cyan)" strokeWidth="4" strokeLinecap="round"
                  initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.45 }} />}
                <text x={(p.x + p.parent!.x) / 2} y={p.y - NODE_H / 2 - 20} fontSize="11" textAnchor="middle" fill={active ? "var(--cyan)" : "var(--muted)"}>
                  {p.parent!.node.children[0].id === p.node.id ? t("forest.yes") : t("forest.no")}
                </text>
              </g>
            );
          })}
          {placed.map(({ node, x, y }) => {
            const active = node.on_path && (revealed === null || node.depth <= revealed);
            const chosen = node.id === selected;
            return (
              <g key={node.id} transform={`translate(${x - NODE_W / 2},${y - NODE_H / 2})`} role="button" tabIndex={0} className="cursor-pointer"
                aria-label={node.leaf ? t("forest.canvas.leafAria", { id: node.id }) : t("forest.canvas.nodeAria", { feature: node.feature! })} opacity={active || chosen ? 1 : 0.55}
                onClick={() => onSelect(node)} onKeyDown={(e) => e.key === "Enter" && onSelect(node)}>
                <rect width={NODE_W} height={NODE_H} rx={node.leaf ? 33 : 12} fill="var(--bg)"
                  stroke={chosen ? "var(--text)" : active ? "var(--cyan)" : "var(--line)"} strokeWidth={chosen ? 2.5 : 1.5} />
                <text x={NODE_W / 2} y="23" textAnchor="middle" fontSize="13" fill="var(--text)">
                  {node.leaf ? t("forest.leaf") : `${node.feature} ≤ ${node.threshold!.toFixed(2)}`}
                </text>
                <rect x="18" y="33" width={NODE_W - 36} height="5" rx="2.5" fill="var(--line)" />
                <rect x="18" y="33" width={(NODE_W - 36) * node.fraud_ratio} height="5" rx="2.5" fill="var(--red)" />
                <text x={NODE_W / 2} y="53" textAnchor="middle" fontSize="10" fill="var(--muted)">
                  {node.truncated ? t("forest.hidden") : t("forest.canvas.fraud", { value: pct(node.fraud_ratio) })}
                </text>
              </g>
            );
          })}
        </g>
      </svg>

      {!bare && (<>
      <div className="absolute right-3 top-3 flex gap-1">
        <button className="btn btn-icon bg-bg" aria-label={t("forest.canvas.zoomIn")} onClick={() => zoom(1.25)}><Plus size={14} /></button>
        <button className="btn btn-icon bg-bg" aria-label={t("forest.canvas.zoomOut")} onClick={() => zoom(0.8)}><Minus size={14} /></button>
        <button className="btn bg-bg" onClick={fit}><Scan size={14} /> {t("forest.canvas.fit")}</button>
        <button className="btn btn-icon bg-bg" aria-label={t("forest.canvas.fullscreen")} onClick={() => toggleFullscreen(box.current)}><Maximize2 size={14} /></button>
      </div>
      <p className="muted pointer-events-none absolute bottom-3 left-4 hidden text-xs sm:block">{t("forest.canvas.help")}</p>
      <svg viewBox={`-20 -20 ${width + 40} ${height + 40}`} className="absolute bottom-3 right-3 h-24 w-44 cursor-pointer rounded-xl border border-line bg-bg/90"
        aria-label={t("forest.canvas.minimap")} role="img"
        onClick={(e) => {
          const point = e.currentTarget.createSVGPoint();
          point.x = e.clientX; point.y = e.clientY;
          const at = point.matrixTransform(e.currentTarget.getScreenCTM()!.inverse());
          setView((v) => ({ ...v, x: at.x, y: at.y }));
        }}>
        {placed.map((p) => <rect key={p.node.id} x={p.x - NODE_W / 2} y={p.y - NODE_H / 2} width={NODE_W} height={NODE_H} rx="14" fill={p.node.on_path ? "var(--cyan)" : "var(--muted)"} opacity={p.node.on_path ? 1 : 0.45} />)}
        <rect x={view.x - size.w / view.k / 2} y={view.y - size.h / view.k / 2} width={size.w / view.k} height={size.h / view.k}
          fill="none" stroke="var(--text)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      </>)}
    </div>
  );
}
