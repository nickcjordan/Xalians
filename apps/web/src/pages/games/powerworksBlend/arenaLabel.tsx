// Tier: immersive. Variable-length labels attach to fixed creature plates.
import React, { useLayoutEffect, useRef, useState } from "react";

type LabelProps = React.HTMLAttributes<HTMLElement> & {
  ref?: React.Ref<HTMLElement>;
  "data-label-placement"?: string;
};
type Placement = {
  left: number;
  top: number;
  line: { left: number; top: number; width: number; angle: number };
};

/** Place the label, never the creature. Measure after wrapping and before paint. */
export function AttachedLabel({
  children,
  owner,
  fit,
}: {
  children: React.ReactElement<LabelProps>;
  owner: string;
  fit: number;
}) {
  const ref = useRef<HTMLElement>(null);
  const [placement, setPlacement] = useState<Placement | null>(null);
  const [, remeasure] = useState(0);
  useLayoutEffect(() => {
    const label = ref.current;
    const plate = label?.closest("[data-unit]")?.querySelector("[data-plate]");
    if (!label || !plate || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => remeasure((n) => n + 1));
    observer.observe(label);
    observer.observe(plate);
    return () => observer.disconnect();
  }, [owner]);
  useLayoutEffect(() => {
    const label = ref.current;
    const stage = label?.closest<HTMLElement>("[data-stage]");
    const unit = label?.closest<HTMLElement>("[data-unit]");
    const plate = unit?.querySelector<HTMLElement>("[data-plate]");
    const parent = label?.offsetParent as HTMLElement | null;
    if (!label || !stage || !plate || !parent) return;
    const r = label.getBoundingClientRect(),
      own = plate.getBoundingClientRect();
    const scene = stage.getBoundingClientRect();
    const viewport = stage
      .closest('[aria-label="Facility battle"]')!
      .getBoundingClientRect();
    if (!r.width || !r.height || !scene.height) return;
    const others = [
      ...stage.querySelectorAll<HTMLElement>(
        "[data-plate],[data-battle-figure],[data-side-effect-for],[data-friendly-tag]"
      ),
    ]
      .filter(
        (e) => e.closest<HTMLElement>("[data-unit]")?.dataset.unit !== owner
      )
      .map((e) => ({
        plate: e.hasAttribute("data-plate"),
        r: e.getBoundingClientRect(),
      }))
      .filter((e) => e.r.height > 1);
    const distance = (x: number, y: number, b: DOMRect) =>
      Math.hypot(
        x + r.width / 2 - b.x - b.width / 2,
        y + r.height / 2 - b.y - b.height / 2
      );
    const hits = (x: number, y: number, b: DOMRect) =>
      Math.min(x + r.width, b.right) > Math.max(x, b.left) + 0.5 &&
      Math.min(y + r.height, b.bottom) > Math.max(y, b.top) + 0.5;
    const scale = scene.width / 390;
    const minX = scene.x + ((390 - viewport.width / fit) * scale) / 2;
    const maxX = scene.x + ((390 + viewport.width / fit) * scale) / 2;
    const gap = 8 * scale;
    const minY = scene.top + 4 * scale,
      maxY = scene.bottom - r.height - 4 * scale;
    const candidates: {
      x: number;
      y: number;
      score: number;
    }[] = [];
    const ownFigure = unit!
      .querySelector("[data-battle-figure]")!
      .getBoundingClientRect();
    for (const x of [
      own.left - r.width - gap,
      own.right + gap,
      own.x + own.width / 2 - r.width / 2,
    ]) {
      if (x < minX || x + r.width > maxX) continue;
      const ys = [
        Math.max(minY, Math.min(maxY, own.y + own.height / 2 - r.height / 2)),
      ];
      for (let y = minY; y <= maxY; y += 2 * scale) ys.push(y);
      for (const y of ys) {
        const separation = Math.hypot(
          Math.max(own.left - x - r.width, x - own.right, 0),
          Math.max(own.top - y - r.height, y - own.bottom, 0)
        );
        if (separation < gap - 0.1) continue;
        if (
          hits(x, y, own) ||
          hits(x, y, ownFigure) ||
          others.some((b) => hits(x, y, b.r))
        )
          continue;
        const ownDistance = distance(x, y, own);
        if (
          others.some(
            (b) => b.plate && distance(x, y, b.r) <= ownDistance + 0.1
          )
        )
          continue;
        candidates.push({ x, y, score: ownDistance });
      }
    }
    const best = candidates.sort((a, b) => a.score - b.score)[0];
    if (!best) return; // The browser contract rejects an unresolved placement.
    const origin = parent.getBoundingClientRect();
    const dx = own.x + own.width / 2 - best.x - r.width / 2,
      dy = own.y + own.height / 2 - best.y - r.height / 2;
    const start = Math.min(
      r.width / 2 / (Math.abs(dx) || 1e-9),
      r.height / 2 / (Math.abs(dy) || 1e-9)
    );
    const end = Math.min(
      own.width / 2 / (Math.abs(dx) || 1e-9),
      own.height / 2 / (Math.abs(dy) || 1e-9)
    );
    const x1 = r.width / 2 + dx * start,
      y1 = r.height / 2 + dy * start;
    const x2 = own.x + own.width / 2 - best.x - dx * end,
      y2 = own.y + own.height / 2 - best.y - dy * end;
    const next: Placement = {
      left: (best.x - origin.x) / scale,
      top: (best.y - origin.y) / scale,
      line: {
        left: x1 / scale,
        top: y1 / scale,
        width: Math.hypot(x2 - x1, y2 - y1) / scale,
        angle: (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI,
      },
    };
    next.left = Math.round(next.left * 100) / 100;
    next.top = Math.round(next.top * 100) / 100;
    for (const key of ["left", "top", "width", "angle"] as const)
      next.line[key] = Math.round(next.line[key] * 100) / 100;
    setPlacement((old) =>
      JSON.stringify(old) === JSON.stringify(next) ? old : next
    );
  });
  return React.cloneElement(children, {
    ref,
    "data-label-placement": placement ? "placed" : "pending",
    style: {
      ...children.props.style,
      ...(placement
        ? { left: placement.left, top: placement.top, transform: "none" }
        : {}),
    },
    children: (
      <>
        {children.props.children}
        {placement && (
          <span
            aria-hidden="true"
            data-attachment-connector
            className="pointer-events-none absolute block bg-ink ring-1 ring-glass"
            style={{
              left: placement.line.left,
              top: placement.line.top,
              width: placement.line.width,
              height: 3 / fit,
              transformOrigin: "left center",
              transform: `rotate(${placement.line.angle}deg)`,
            }}
          />
        )}
      </>
    ),
  });
}
