// Tier: immersive. Status results drawn as the enemy's own portrait with the effect happening to it.
import React from "react";
import type { Unit } from "@xalians/rules/dungeon";

export const portraitEffects = ["bind", "stun", "slow", "weaken", "corrosion", "broken", "charged"] as const;
export type PortraitEffect = typeof portraitEffects[number];
export const treatments: Record<PortraitEffect, readonly string[]> = {
  bind: ["Wrapped in chains", "Staked to the ground", "Caged"],
  stun: ["Three circling stars", "Slumped under a swirl", "Double vision"],
  slow: ["Dragging an iron ball", "Lagging behind itself", "Stuck in tar", "Wearing a snail shell"],
  weaken: ["Sagging, power down", "Shrunk inside its outline", "Broken blade"],
  corrosion: ["Melting under acid", "Eaten from one side", "Holed through"],
  broken: ["Snapped bolt", "Snuffed core", "Shattered charge ring", "Snapped battery", "Shattered energy ball", "Energy ball struck out"],
  charged: ["Whole bolt", "Blazing core", "Whole charge ring", "Full battery", "Gathering energy ball"],
};
export const selectedTreatments: Record<PortraitEffect, number> = {
  bind: 0, stun: 0, slow: 0, weaken: 2, corrosion: 1, broken: 5, charged: 4,
};
// An effect keeps a word only when cold readers missed its picture on its own.
export const portraitWords: Record<PortraitEffect, string> = {
  bind: "", stun: "", slow: "Slow", weaken: "", corrosion: "", broken: "Stop", charged: "Stays",
};

const ground = "var(--color-glass)", steel = "var(--color-ink)", steelDim = "var(--color-ink-2)", iron = "var(--color-s3)",
  amber = "var(--color-caution)", spark = "var(--color-el-light)", acid = "color-mix(in srgb, var(--color-el-plant) 50%, var(--color-el-light))", acidDark = "var(--color-el-plant)";
const under = { paintOrder: "stroke" } as const;

// Where each painting carries its body, head, power source and feet, in the art's own 512 units.
type Bite = [x: number, y: number, r: number];
type Anchor = {
  body: [x: number, y: number, rx: number]; tilt: number; head: [number, number];
  core: [x: number, y: number, rx: number, ry: number]; foot: [number, number]; floor: number; bites: Bite[];
};
const anchors: Record<string, Anchor> = {
  crawler: { body: [275, 190, 160], tilt: 4, head: [285, 60], core: [200, 200, 56, 26], foot: [420, 420], floor: 470,
    bites: [[415, 130, 58], [150, 105, 46], [300, 235, 38]] },
  drone: { body: [245, 225, 215], tilt: 12, head: [245, 105], core: [200, 234, 42, 42], foot: [262, 350], floor: 400,
    bites: [[330, 130, 50], [20, 160, 52], [255, 305, 38]] },
  shield: { body: [225, 250, 205], tilt: 0, head: [250, 20], core: [207, 234, 52, 52], foot: [410, 440], floor: 500,
    bites: [[380, 105, 62], [70, 150, 56], [285, 330, 44]] },
  discharge: { body: [256, 215, 165], tilt: 0, head: [250, 10], core: [284, 211, 36, 92], foot: [400, 450], floor: 500,
    bites: [[395, 120, 56], [130, 160, 48], [250, 330, 38]] },
  guardian: { body: [255, 220, 215], tilt: 0, head: [265, 40], core: [314, 186, 82, 82], foot: [380, 440], floor: 495,
    bites: [[430, 110, 62], [80, 130, 54], [250, 290, 42]] },
};
const anchorFor = (species: string) => anchors[species] ?? anchors.guardian;

type Point = [number, number];
/** Alternating face-on and edge-on links along a list of points. */
function Links({ points, dim = false, size = 1 }: { points: Point[]; dim?: boolean; size?: number }) {
  const color = dim ? steelDim : steel;
  const links = points.slice(0, -1).map(([x, y], i) => {
    const [nx, ny] = points[i + 1];
    return { x: (x + nx) / 2, y: (y + ny) / 2, length: Math.hypot(nx - x, ny - y) + 26 * size,
      turn: Math.atan2(ny - y, nx - x) * 180 / Math.PI, flat: i % 2 === 1 };
  });
  return <g opacity={dim ? 0.7 : 1}>
    {[...links.filter(l => !l.flat), ...links.filter(l => l.flat)].map((l, i) => {
      const h = (l.flat ? 18 : 44) * size;
      const box = { x: -l.length / 2, y: -h / 2, width: l.length, height: h, rx: h / 2 };
      return <g key={i} transform={`translate(${l.x} ${l.y}) rotate(${l.turn})`}>
        <rect {...box} fill={l.flat ? color : "none"} stroke={ground} strokeWidth={(l.flat ? 12 : 30) * size} style={under} />
        {!l.flat && <rect {...box} fill="none" stroke={color} strokeWidth={15 * size} />}
      </g>;
    })}
  </g>;
}
/** Evenly spaced points along part of a tilted ellipse. */
function arc(cx: number, cy: number, rx: number, ry: number, tilt: number, from: number, to: number, count: number): Point[] {
  const t = tilt * Math.PI / 180;
  const fine = Array.from({ length: 121 }, (_, i): Point => {
    const a = (from + (to - from) * i / 120) * Math.PI / 180, x = rx * Math.cos(a), y = ry * Math.sin(a);
    return [cx + x * Math.cos(t) - y * Math.sin(t), cy + x * Math.sin(t) + y * Math.cos(t)];
  });
  const lengths = fine.map((p, i) => i ? Math.hypot(p[0] - fine[i - 1][0], p[1] - fine[i - 1][1]) : 0);
  const total = lengths.reduce((a, b) => a + b, 0), out: Point[] = [fine[0]];
  let run = 0;
  for (let i = 1; i < fine.length; i++) {
    run += lengths[i];
    if (run >= total * out.length / count - 0.01 && out.length <= count) out.push(fine[i]);
  }
  return out;
}
const line = (x1: number, y1: number, x2: number, y2: number, count: number): Point[] =>
  Array.from({ length: count + 1 }, (_, i) => [x1 + (x2 - x1) * i / count, y1 + (y2 - y1) * i / count]);

const starPath = (r: number) => Array.from({ length: 10 }, (_, i) => {
  const a = (i * 36 - 90) * Math.PI / 180, q = i % 2 ? r * 0.48 : r;
  return `${i ? "L" : "M"}${(q * Math.cos(a)).toFixed(1)} ${(q * Math.sin(a)).toFixed(1)}`;
}).join("") + "Z";
function Star({ x, y, r, turn = 0 }: { x: number; y: number; r: number; turn?: number }) {
  return <g transform={`translate(${x} ${y}) rotate(${turn})`} strokeLinejoin="round">
    <path d={starPath(r)} fill={spark} stroke={ground} strokeWidth="34" />
    <path d={starPath(r)} fill={spark} stroke={spark} strokeWidth="10" />
    <path d={starPath(r * 0.5)} fill={amber} />
  </g>;
}
const spiral = (r: number, turns: number, squash = 1) => Array.from({ length: 73 }, (_, i) => {
  const q = i / 72, a = q * turns * Math.PI * 2;
  return `${i ? "L" : "M"}${(r * q * Math.cos(a)).toFixed(1)} ${(r * q * squash * Math.sin(a)).toFixed(1)}`;
}).join("");
const boltPath = "M70-190-80 20H0L-60 190 100-40H16Z";
const dropPath = "M0-60C-14-28-34-8-34 18a34 34 0 0 0 68 0C34-8 14-28 0-60Z";
function Drop({ x, y, s = 1 }: { x: number; y: number; s?: number }) {
  return <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d={dropPath} fill={acid} stroke={ground} strokeWidth="22" style={under} />
    <path d="M-16 12a18 18 0 0 0 10 20" fill="none" stroke={steel} strokeWidth="9" strokeLinecap="round" />
  </g>;
}
/** An uneven bite made of overlapping rounds, so a hole looks eaten instead of drilled. */
const bitePath = ([x, y, r]: Bite) => [[20, .7], [112, .58], [205, .72], [292, .6]].map(([deg, k]) => {
  const a = deg * Math.PI / 180, q = r * k;
  return `M${(x + r * .42 * Math.cos(a) - q).toFixed(1)} ${(y + r * .42 * Math.sin(a)).toFixed(1)}a${q} ${q} 0 1 0 ${2 * q} 0a${q} ${q} 0 1 0-${2 * q} 0Z`;
}).join("");

type Scene = {
  pose?: string; look?: string; back?: React.ReactNode; behind?: React.ReactNode; on?: React.ReactNode; front?: React.ReactNode;
  holes?: string; glow?: boolean; core?: "out" | "lit";
};
type SceneIds = { solid: string; edge: string; eaten: string; core: string };

function bindScene(candidate: number, a: Anchor): Scene {
  const [bx, by, rx] = a.body;
  if (candidate === 0) {
    const bands: Point[] = [[by - 30, a.tilt * .6 + 9], [by + 58, a.tilt * .6 - 9]];
    return {
      pose: `translate(16 ${262 - by * .94 - 20}) scale(.94)`,
      behind: bands.map(([y, t]) => <Links key={y} dim points={arc(bx, y, rx, 46, t, 180, 360, Math.round(rx / 26))} />),
      on: <>
        {bands.map(([y, t]) => <Links key={y} points={arc(bx, y, rx, 46, t, 180, 0, Math.round(rx / 24))} />)}
        <g transform={`translate(${bx} ${by + 62})`}>
          <path d="M-26-8v-34a26 26 0 0 1 52 0v34" fill="none" stroke={ground} strokeWidth="36" />
          <path d="M-26-8v-34a26 26 0 0 1 52 0v34" fill="none" stroke={steel} strokeWidth="16" />
          <rect x="-48" y="-14" width="96" height="78" rx="12" fill={amber} stroke={ground} strokeWidth="14" style={under} />
          <path d="M0 14v26" stroke={ground} strokeWidth="18" strokeLinecap="round" />
        </g>
      </>,
    };
  }
  if (candidate === 1) {
    const top = 430 - a.floor * 0.72, waist = top + by * 0.72;
    const stake = (x: number, lean: number) => <g transform={`translate(${x} 446) rotate(${lean})`}>
      <path d="M-24-40h48l-14 96h-20z" fill={steelDim} stroke={ground} strokeWidth="14" style={under} />
      <circle cy="-46" r="26" fill="none" stroke={ground} strokeWidth="34" />
      <circle cy="-46" r="26" fill="none" stroke={steel} strokeWidth="16" />
    </g>;
    return {
      pose: `translate(51 ${top}) scale(.8 .72)`,
      behind: <Links dim points={arc(bx, by, rx, 44, a.tilt, 180, 360, Math.round(rx / 26))} />,
      on: <Links points={arc(bx, by, rx, 44, a.tilt, 180, 0, Math.round(rx / 24))} />,
      front: <>
        <path d="M10 500h492" stroke={steelDim} strokeWidth="14" />
        <Links points={line(51 + (bx - rx) * 0.8, waist, 44, 400, 3)} />
        <Links points={line(51 + (bx + rx) * 0.8, waist, 468, 400, 3)} />
        {stake(44, -10)}{stake(468, 10)}
      </>,
    };
  }
  const bar = (x: number, w: number, color: string) => <g key={x} fill="none">
    <path d={`M${x} ${96 + Math.abs(x - 256) * 0.16}V462`} stroke={ground} strokeWidth={w + 14} />
    <path d={`M${x} ${96 + Math.abs(x - 256) * 0.16}V462`} stroke={color} strokeWidth={w} />
  </g>;
  return {
    pose: "translate(66 78) scale(.74)",
    back: [90, 173, 256, 339, 422].map(x => bar(x, 9, iron)),
    front: <>
      {[36, 146, 366, 476].map(x => bar(x, 18, steel))}
      <path d="M20 150Q60 40 256 40t236 110zM20 442h472v48H20z" fill={steelDim} stroke={ground} strokeWidth="14" style={under} />
      <path d="M20 150h472M20 442h472" stroke={steel} strokeWidth="14" />
      <circle cx="256" cy="30" r="20" fill="none" stroke={steel} strokeWidth="14" />
    </>,
  };
}

function stunScene(candidate: number, a: Anchor, art: string): Scene {
  const [cx, cy, crx] = a.core;
  if (candidate === 0) return {
    pose: "translate(56 112) rotate(-5 256 480) scale(.78)", look: "brightness(1.25)",
    back: <path d="M46 116a210 54 0 0 1 420 0" fill="none" stroke={amber} strokeWidth="13" strokeLinecap="round" />,
    front: <>
      <path d="M46 116a210 54 0 0 0 420 0" fill="none" stroke={ground} strokeWidth="30" />
      <path d="M46 116a210 54 0 0 0 420 0" fill="none" stroke={amber} strokeWidth="13" />
      <Star x={76} y={112} r={62} turn={-12} /><Star x={262} y={150} r={76} turn={8} /><Star x={446} y={98} r={58} turn={16} />
    </>,
  };
  if (candidate === 1) return {
    pose: "translate(28 128) rotate(13 256 470) scale(.76)", look: "brightness(1.1) saturate(.8)",
    front: <g transform="translate(250 108)" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d={spiral(196, 2.6, 0.5)} stroke={ground} strokeWidth="50" />
      <path d={spiral(196, 2.6, 0.5)} stroke={steel} strokeWidth="24" />
    </g>,
  };
  const eye = Math.max(74, crx);
  return {
    pose: "translate(30 38) scale(.88)", look: "brightness(1.2)",
    behind: [-62, 62].map(x => <image key={x} href={art} width="512" height="512" transform={`translate(${x} ${x / 6})`} opacity=".5" />),
    on: <g transform={`translate(${cx} ${cy})`} fill="none" strokeLinecap="round">
      <circle r={eye + 18} fill={ground} stroke={steel} strokeWidth="12" />
      <path d={spiral(eye, 2.6)} stroke={spark} strokeWidth="19" />
    </g>,
  };
}

function slowScene(candidate: number, a: Anchor, art: string): Scene {
  const [bx, by, rx] = a.body;
  if (candidate === 0) {
    const s = 0.76, top = 462 - a.floor * s, x = -4 + (bx - rx * 0.12) * s, y = top + (by + 50) * s;
    return {
      pose: `translate(-4 ${top}) rotate(6 200 ${a.floor}) scale(${s})`,
      front: <>
        <circle cx={x} cy={y} r="24" fill={ground} stroke={ground} strokeWidth="34" />
        <Links size={1.05} points={[[x, y], [x + (352 - x) * .33, y + (344 - y) * .42], [x + (352 - x) * .68, y + (344 - y) * .72], [352, 342]]} />
        <circle cx={x} cy={y} r="20" fill={iron} stroke={steel} strokeWidth="13" />
        <circle cx="348" cy="410" r="76" fill={iron} stroke={ground} strokeWidth="22" style={under} />
        <circle cx="348" cy="410" r="71" fill="none" stroke={steel} strokeWidth="12" />
        <path d="M302 396a48 48 0 0 1 32-32" fill="none" stroke={steel} strokeWidth="18" strokeLinecap="round" />
        <path d="M20 500h482" stroke={steelDim} strokeWidth="9" />
      </>,
    };
  }
  if (candidate === 1) return {
    pose: "translate(-6 62) scale(.76)",
    behind: [[196, .24], [130, .4], [66, .62]].map(([x, o]) => <image key={x} href={art} width="512" height="512" transform={`translate(${x} 0)`} opacity={o} />),
  };
  if (candidate === 2) {
    const rim = "M6 430C40 404 74 410 96 384c10-14 12-52 18-82 8 32 10 66 30 78 34 18 62 14 84-6 14-14 18-58 24-96 8 40 12 84 30 98 26 16 62 14 86-4 16-12 18-46 24-76 8 32 12 66 30 80 26 18 60 26 84 54";
    return {
      pose: `translate(26 ${476 - a.floor * 0.9}) scale(.9)`,
      back: <path d="M6 432q0-62 250-62t250 62-250 60S6 494 6 432Z" fill={iron} stroke={steelDim} strokeWidth="11" />,
      front: <>
        <path d={`${rim}c0 96-500 96-500 0Z`} fill={iron} stroke={ground} strokeWidth="24" style={under} />
        <path d={rim} fill="none" stroke={steelDim} strokeWidth="11" strokeLinecap="round" />
        <path d="M70 446q74 30 156 30" fill="none" stroke={steel} strokeWidth="15" strokeLinecap="round" />
        <path d="M322 432a26 14 0 1 0 52 0 26 14 0 1 0-52 0Z" fill="none" stroke={steelDim} strokeWidth="10" />
      </>,
    };
  }
  const s2 = 0.78, top = 470 - a.floor * s2, hx = a.head[0] - 70, hy = Math.max(a.head[1], 60) + 40;
  return {
    pose: `translate(0 ${top}) scale(${s2})`,
    back: <>
      <path d="M4 486q120-22 250-14t254 2" fill="none" stroke={steelDim} strokeWidth="34" strokeLinecap="round" />
      <g transform={`translate(${Math.min(a.body[0] * s2 + 130, 366)} ${Math.max(top + a.body[1] * s2 - 90, 150)})`} strokeLinejoin="round">
        <path d="M-150 60C-176-60-90-142 10-140 110-134 146-50 132 40 118 118 62 156-20 150q-96-8-130-90Z" fill={amber} stroke={steel} strokeWidth="16" />
        <path d="M-84 60C-104-30-40-86 18-80 78-72 96-14 72 32 46 74-14 66-20 26-22-8 12-20 26 0" fill="none" stroke={ground} strokeWidth="26" strokeLinecap="round" />
      </g>
    </>,
    on: <g strokeLinecap="round" fill="none">
      {[[-52, -96], [34, -104]].map(([x, y]) => <React.Fragment key={x}>
        <path d={`M${hx + x * .3} ${hy}Q${hx + x * .5} ${hy + y * .6} ${hx + x} ${hy + y}`} stroke={ground} strokeWidth="40" />
        <path d={`M${hx + x * .3} ${hy}Q${hx + x * .5} ${hy + y * .6} ${hx + x} ${hy + y}`} stroke={steel} strokeWidth="18" />
        <circle cx={hx + x} cy={hy + y} r="27" fill={steel} stroke={ground} strokeWidth="12" /><circle cx={hx + x - 6} cy={hy + y} r="10" fill={ground} />
      </React.Fragment>)}
    </g>,
  };
}

function weakenScene(candidate: number, a: Anchor, ids: SceneIds, art: string): Scene {
  if (candidate === 0) return {
    pose: `translate(16 ${504 - a.floor * 0.78}) rotate(4 256 ${a.floor}) scale(.94 .78)`, look: "brightness(.95) saturate(.3)", core: "out",
    front: <g fill={amber} stroke={ground} strokeWidth="26">
      <path d="M146 8 256 92 366 8v66L256 160 146 74Z" style={under} />
      <path d="M146 112 256 196 366 112v66L256 264 146 178Z" style={under} />
    </g>,
  };
  if (candidate === 1) return {
    back: <image href={art} width="512" height="512" filter={`url(#${ids.edge})`} />,
    pose: `translate(${256 - a.body[0] * 0.56} ${a.floor - 10 - a.floor * 0.56}) scale(.56)`, look: "brightness(1.3)",
    front: <g fill={amber} stroke={ground} strokeWidth="22">
      <path d="M48 20h46v66h42L71 156 6 86h42Z" style={under} /><path d="M418 20h46v66h42l-65 70-65-70h42Z" style={under} />
    </g>,
  };
  return {
    pose: `translate(36 ${486 - a.floor * 0.82}) rotate(-5 256 ${a.floor}) scale(.82)`, look: "brightness(1.3) saturate(.45)", core: "out",
    front: <g strokeLinejoin="round" stroke={ground} strokeWidth="24">
      <g transform="translate(330 372) rotate(24)">
        <path d="M-34-30V-172l24 24 16-34 28 26v126z" fill={steel} style={under} />
        <path d="M0-34v-100" stroke={steelDim} strokeWidth="9" />
        <path d="M-88-34H88V4H-88z" fill={amber} style={under} />
        <path d="M-18 4h36v80h-36z" fill={steelDim} style={under} /><circle cy="96" r="24" fill={amber} style={under} />
      </g>
      <path transform="translate(428 122) rotate(44)" d="M-34 70V-34L0-96l34 62v78L14 36-8 72z" fill={steel} style={under} />
    </g>,
  };
}

function corrosionScene(candidate: number, a: Anchor, ids: SceneIds): Scene {
  const by = a.body[1], inside = `url(#${ids.solid})`;
  if (candidate === 0) {
    const y = by - 24, holes = [[a.bites[1][0], a.bites[1][1], a.bites[1][2] * .7] as Bite, a.bites[2]].map(bitePath).join("");
    const coat = `M0 0H512V${y - 10}q-30 40-44-10-20-60-46 0v60q-24 46-48 0v-74q-24-36-46 0v20q-24 40-48 0v-20q-24-40-48 0v110q-26 44-52 0v-118q-24-34-46 0v24q-22 34-44 0v-36q-24-34-46 0l-30 30z`;
    return {
      pose: "translate(26 32) scale(.9)", holes,
      on: <>
        <g mask={`url(#${ids.eaten})`}><g mask={inside}>
          <path d={coat} fill={acid} />
          <path d={coat} fill="none" stroke={acidDark} strokeWidth="14" />
          <path d={holes} fill="none" stroke={acidDark} strokeWidth="34" />
          <circle cx={a.body[0] + 30} cy={y - 50} r="15" fill={acidDark} /><circle cx={a.body[0] - 50} cy={y - 30} r="11" fill={acidDark} />
        </g></g>
        <Drop x={a.bites[0][0] - 10} y={by + 170} s={1.1} /><Drop x={a.bites[1][0] + 10} y={by + 200} s={1.3} />
      </>,
    };
  }
  if (candidate === 1) {
    const x = a.body[0] + a.body[2] * 0.42;
    const eaten = `M620-30H${x + 50}${[84, 70, 96, 74, 90, 80, 96].map((h, i) => `a${h * .56} ${h * .56} 0 0 0 ${[-34, 22, -26, 30, -22, 24, 10][i]} ${h}`).join("")}H620Z`;
    return {
      pose: "translate(28 26) scale(.92)", holes: eaten,
      on: <>
        <g mask={`url(#${ids.eaten})`}><g mask={inside}><path d={eaten} fill="none" stroke={acid} strokeWidth="60" strokeLinejoin="round" /></g></g>
        <Drop x={x + 60} y={by + 20} s={1.25} /><Drop x={x + 20} y={by + 150} s={1.6} /><Drop x={x + 104} y={by + 190} s={1.05} />
      </>,
    };
  }
  const bites = a.bites.map(([x, y, r]): Bite => [x, y, r * 1.15]), holes = bites.map(bitePath).join("");
  return {
    pose: "translate(26 6) scale(.9)", holes,
    on: <>
      <g mask={`url(#${ids.eaten})`}><g mask={inside}><path d={holes} fill="none" stroke={acid} strokeWidth="44" /></g></g>
      {bites.map(([x, y, r], i) => <Drop key={x} x={x} y={y + r + 66 + i * 22} s={1.2} />)}
    </>,
    front: <>
      <path d="M60 480q0-32 196-32t196 32-196 26S60 510 60 480Z" fill={acid} stroke={ground} strokeWidth="14" style={under} />
      <path d="M130 474q50-12 110-12" stroke={acidDark} strokeWidth="11" fill="none" strokeLinecap="round" />
    </>,
  };
}

/** Stop and Stays share one drawing: the same charge, broken or whole. */
function chargeScene(candidate: number, a: Anchor, coreId: string, stop: boolean): Scene {
  const [cx, cy, crx, cry] = a.core;
  const base: Scene = stop
    ? { pose: "translate(30 74) rotate(-14 180 480) scale(.78)", look: "brightness(.95) saturate(.3)", core: "out" }
    : { pose: `translate(51 ${496 - a.floor * 0.84}) scale(.8 .84)`, look: "brightness(1.4) saturate(1.2)", core: "lit", glow: true };
  if (candidate === 0) return { ...base, front: stop
    ? <g strokeLinejoin="round" fill={amber} stroke={ground} strokeWidth="40">
        <path d="M70-190-44-30-10-24 6 4 28-12 61 15 100-40H16Z" transform="translate(394 216) rotate(12) scale(1.05)" style={under} />
        <path d="M-44-30-80 20H0L-60 190 61 15 28-12 6 4-10-24Z" transform="translate(392 296) rotate(-12) scale(1.05)" style={under} />
      </g>
    : <g transform="translate(414 262) scale(1.08)" strokeLinejoin="round">
        <path d={boltPath} fill={spark} stroke={ground} strokeWidth="44" />
        <path d={boltPath} fill={spark} stroke={amber} strokeWidth="18" style={under} />
      </g> };
  if (candidate === 1) return stop
    ? { ...base,
        on: <path d={`M${cx - crx} ${cy - cry * .5}l${crx} ${cry * .4}-${crx * .4} ${cry * .3} ${crx * 1.2} ${cry * .5}`} fill="none" stroke={steel} strokeWidth="16" />,
        front: <g fill="none" strokeLinecap="round" transform={`translate(${30 + cx * 0.78 + 30} ${74 + cy * 0.78 - 10}) rotate(18)`}>
          {["M-22 0C30-46-52-84-10-130S-34-200 0-236", "M34 6C84-40 6-78 50-124S26-188 62-222"].map(d => <React.Fragment key={d}>
            <path d={d} stroke={ground} strokeWidth="52" /><path d={d} stroke={steel} strokeWidth="26" /></React.Fragment>)}
        </g> }
    : { ...base,
        on: <ellipse cx={cx} cy={cy} rx={crx * 1.05 + 14} ry={cry * 1.02 + 14} fill={spark} stroke={amber} strokeWidth="16" />,
        back: <g stroke={amber} strokeWidth="26" strokeLinecap="round">{Array.from({ length: 12 }, (_, i) => {
          const t = i * Math.PI / 6, r1 = i % 2 ? 206 : 190, r2 = i % 2 ? 226 : 250;
          return <path key={i} d={`M${256 + r1 * Math.cos(t)} ${250 + r1 * Math.sin(t)}L${256 + r2 * Math.cos(t)} ${250 + r2 * Math.sin(t)}`} />;
        })}</g> };
  if (candidate === 3) {
    const shell = "M-66-128h34v-26h64v26h34V128H-66Z", split = "M-66-14-24 18 6-22 34 14 66-12";
    return { ...base, front: stop
      ? <g strokeLinejoin="round">
          <g transform="translate(424 204) rotate(16) scale(1.02)">
            <path d="M-66-14V-128h34v-26h64v26h34v116L34 14 6-22-24 18Z" fill={iron} stroke={ground} strokeWidth="44" style={under} />
            <path d="M-66-14V-128h34v-26h64v26h34v116L34 14 6-22-24 18Z" fill="none" stroke={steel} strokeWidth="18" />
          </g>
          <g transform="translate(400 318) rotate(-10) scale(1.02)">
            <path d={`${split}V128H-66Z`} fill={iron} stroke={ground} strokeWidth="44" style={under} />
            <path d="M-46 84h92v26h-92z" fill={amber} />
            <path d={`${split}V128H-66Z`} fill="none" stroke={steel} strokeWidth="18" />
          </g>
        </g>
      : <g transform="translate(408 262) scale(1.12)" strokeLinejoin="round">
          <path d={shell} fill={ground} stroke={ground} strokeWidth="44" />
          {[72, 16, -40, -96].map(y => <path key={y} d={`M-46 ${y}h92v38h-92z`} fill={spark} />)}
          <path d={shell} fill="none" stroke={steel} strokeWidth="18" />
          <path d={boltPath} transform="translate(-4 0) scale(.5)" fill={amber} stroke={ground} strokeWidth="44" style={under} />
        </g> };
  }
  if (candidate === 4) {
    const y = stop ? 128 : 112, r = stop ? 92 : 76;
    return stop
      ? { ...base, pose: `translate(70 ${500 - a.floor * 0.62}) rotate(-10 256 ${a.floor}) scale(.66 .62)`,
          front: <g strokeLinejoin="round" fill={amber} stroke={ground} strokeWidth="26">
            {[[-100, 34], [-28, 46], [40, 30], [112, 44], [184, 34]].map(([deg, out], i) => {
              const p = (d: number, q: number) => `${(q * Math.cos(d * Math.PI / 180)).toFixed(1)} ${(q * Math.sin(d * Math.PI / 180)).toFixed(1)}`;
              return <g key={deg} transform={`translate(256 ${y}) translate(${p(deg, out)}) rotate(${i % 2 ? 14 : -12})`}>
                <path d={`M${p(deg, 14)}L${p(deg - 33, r)}A${r} ${r} 0 0 1 ${p(deg + 33, r)}Z`} style={under} /></g>;
            })}
          </g> }
      : { ...base, pose: `translate(71 ${504 - a.floor * 0.7}) scale(.72 .7)`,
          front: <g>
            <circle cx="256" cy={y} r={r + 36} fill={`url(#${coreId})`} />
            <circle cx="256" cy={y} r={r} fill={spark} stroke={ground} strokeWidth="24" style={under} />
            <circle cx="256" cy={y} r={r - 6} fill="none" stroke={amber} strokeWidth="14" />
            <circle cx="232" cy={y - 26} r="17" fill={steel} />
            <g fill={spark} stroke={ground} strokeWidth="14">
              {[[-168, 0], [-12, 0], [-142, -32], [-38, -32], [160, 6], [20, 6]].map(([deg, more]) =>
                <path key={deg} transform={`translate(256 ${y}) rotate(${deg})`} d={`M${r + 30} 0l${70 + more}-17v34z`} style={under} />)}
            </g>
          </g> };
  }
  if (candidate === 5) {
    const y = 116, r = 98, d = r * Math.SQRT1_2;
    const sign = `M${256 - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0-${2 * r} 0M${256 - d} ${y - d}l${2 * d} ${2 * d}`;
    return { ...base, pose: `translate(71 ${504 - a.floor * 0.7}) scale(.72 .7)`, look: "brightness(1.6) saturate(.3)",
      front: <g fill="none" strokeLinejoin="round">
        <circle cx="256" cy={y} r={r} fill={ground} /><circle cx="256" cy={y} r="60" fill={amber} />
        <g fill={amber} stroke={ground} strokeWidth="14">
          {[-168, -12, 160, 20].map(deg => <path key={deg} transform={`translate(256 ${y}) rotate(${deg})`} d={`M${r + 34} 0l62-17v34z`} style={under} />)}
        </g>
        <path d={sign} stroke={ground} strokeWidth="54" /><path d={sign} stroke={steel} strokeWidth="30" />
      </g> };
  }
  const pieces = stop ? [[-160, -112, 10, 14], [-96, -58, 26, -12], [-34, 4, 8, 16], [28, 62, 22, -14], [92, 126, 4, 12], [146, 184, 14, -16]] : [[0, 359.9, 0, 0]];
  const r = stop ? 208 : 226;
  const ring = pieces.map(([from, to, out, turn]) => {
    const t1 = from * Math.PI / 180, t2 = to * Math.PI / 180, m = (t1 + t2) / 2;
    const d = `M${256 + r * Math.cos(t1)} ${256 + r * Math.sin(t1)}A${r} ${r} 0 ${to - from > 180 ? 1 : 0} 1 ${256 + r * Math.cos(t2)} ${256 + r * Math.sin(t2)}`;
    return <g key={from} fill="none" transform={`translate(${out * Math.cos(m)} ${out * Math.sin(m)}) rotate(${turn} ${256 + r * Math.cos(m)} ${256 + r * Math.sin(m)})`}>
      <path d={d} stroke={ground} strokeWidth="48" /><path d={d} stroke={stop ? steelDim : amber} strokeWidth="28" />
      {!stop && <path d={d} stroke={spark} strokeWidth="10" />}
    </g>;
  });
  return stop ? { ...base, front: ring } : { ...base, back: ring };
}

function sceneFor(effect: PortraitEffect, candidate: number, a: Anchor, ids: SceneIds, art: string): Scene {
  switch (effect) {
    case "bind": return bindScene(candidate, a);
    case "stun": return stunScene(candidate, a, art);
    case "slow": return slowScene(candidate, a, art);
    case "weaken": return weakenScene(candidate, a, ids, art);
    case "corrosion": return corrosionScene(candidate, a, ids);
    default: return chargeScene(candidate, a, ids.core, effect === "broken");
  }
}

export function EffectPicture({ species, effect, candidate = selectedTreatments[effect] }: { species: string; effect: PortraitEffect; candidate?: number }) {
  const id = React.useId();
  const ids = { solid: `${id}solid`, edge: `${id}edge`, eaten: `${id}eaten`, core: `${id}core` };
  const art = `/assets/powerworks/${species}.webp`;
  const a = anchorFor(species), s = sceneFor(effect, candidate, a, ids, art);
  const [cx, cy, crx, cry] = a.core;
  return <svg aria-hidden viewBox="0 0 512 512" className="absolute inset-0 size-full overflow-visible">
    <defs>
      <mask id={ids.solid} style={{ maskType: "alpha" }} maskUnits="userSpaceOnUse" x="0" y="0" width="512" height="512"><image href={art} width="512" height="512" /></mask>
      {s.holes && <mask id={ids.eaten} maskUnits="userSpaceOnUse" x="0" y="0" width="512" height="512">
        <path d="M0 0h512v512H0z" fill="var(--color-white)" /><path d={s.holes} fill="var(--color-black)" />
      </mask>}
      <radialGradient id={ids.core}>
        <stop offset="0" stopColor={spark} /><stop offset=".45" stopColor={amber} stopOpacity=".8" /><stop offset="1" stopColor={amber} stopOpacity="0" />
      </radialGradient>
      <filter id={ids.edge} x="-10%" y="-10%" width="120%" height="120%">
        <feMorphology in="SourceAlpha" operator="dilate" radius="24" result="grown" />
        <feGaussianBlur in="grown" stdDeviation="9" /><feComponentTransfer result="closed"><feFuncA type="linear" slope="14" intercept="-6" /></feComponentTransfer>
        <feMorphology in="closed" operator="erode" radius="8" result="wide" />
        <feMorphology in="closed" operator="erode" radius="29" result="thin" />
        <feComposite in="wide" in2="thin" operator="out" result="line" />
        <feFlood style={{ floodColor: steelDim }} /><feComposite in2="line" operator="in" />
      </filter>
    </defs>
    {s.back}
    <g transform={s.pose}>
      {s.behind}
      {s.glow && <circle cx="256" cy="256" r="300" fill={`url(#${ids.core})`} opacity=".45" />}
      <g mask={s.holes ? `url(#${ids.eaten})` : undefined}>
        <image href={art} width="512" height="512" style={{ filter: s.look ?? "brightness(1.15)" }} />
        {s.core === "out" && <ellipse cx={cx} cy={cy} rx={crx} ry={cry} fill={ground} opacity=".78" />}
        {s.core === "lit" && <ellipse cx={cx} cy={cy} rx={crx * 2.4} ry={cry * 1.7} fill={`url(#${ids.core})`} />}
      </g>
      {s.on}
    </g>
    {s.front}
  </svg>;
}

/** The odds as a frame that fills clockwise from the top, drawn over the art so no overlay can hide it. */
function OddsRing({ chance }: { chance: number }) {
  const frame = "M32 3H52a9 9 0 0 1 9 9V52a9 9 0 0 1-9 9H12a9 9 0 0 1-9-9V12a9 9 0 0 1 9-9Z";
  return <svg aria-hidden data-portrait-odds={chance} viewBox="0 0 64 64" className="absolute inset-0 size-full" fill="none">
    <path d={frame} stroke={ground} strokeWidth="6" />
    <path d={frame} stroke={steelDim} strokeWidth="1.5" strokeDasharray="1.5 4" />
    <path d={frame} pathLength="100" stroke={amber} strokeWidth="5" strokeDasharray={`${chance} 100`} />
  </svg>;
}

export function StatusPortrait({ unit, effect, candidate = selectedTreatments[effect], size, chance, word = portraitWords[effect], strength, small = false, children }: {
  unit: Unit; effect: PortraitEffect; candidate?: number; size?: number; chance?: number; word?: string; strength?: number; small?: boolean; children?: React.ReactNode;
}) {
  const ring = chance !== undefined && strength === undefined;
  return <span data-art-effect={effect} data-status-subject={unit.id} className="relative inline-flex shrink-0 items-end justify-center leading-none">
    <span data-status-portrait={effect} className={size ? "relative block shrink-0" : `relative block shrink-0 ${small ? "size-11" : "size-15 [@media(max-height:820px)]:size-11"}`} style={size ? { width: size, height: size } : undefined}>
      <span className={`absolute block overflow-hidden ${ring ? "inset-[8%]" : "inset-0"}`} style={strength === undefined ? undefined : { opacity: strength / 100 }}><EffectPicture species={unit.species} effect={effect} candidate={candidate} /></span>
      {ring && <OddsRing chance={chance} />}
    </span>
    {(chance !== undefined || word || children) && <span className={`relative z-10 ${small ? "-ml-2" : "-ml-2.5 [@media(max-height:820px)]:-ml-2"} flex flex-col items-end gap-0.5 bg-glass pl-0.5 pt-0.5 text-arena`}>
      {children}
      {word && <span data-portrait-word>{word}</span>}
      {chance !== undefined && <span className="font-data">{chance}%</span>}
    </span>}
  </span>;
}
