import { animate, motion, useInView, useMotionValue, useTransform } from "motion/react";
import { useEffect, useRef, type ReactNode } from "react";
import type { Certitude, TypeConstat } from "../lib/types";
import { CERT_META, TYPE_META, cx, noteColor, scoreColor } from "../lib/ui";

/** Rend le texte en transformant les segments `code` en éléments <code>. */
export function Rich({ text, className }: { text: string; className?: string }) {
  const parts = text.split(/(`[^`]+`)/g);
  return (
    <span className={className}>
      {parts.map((p, i) =>
        p.startsWith("`") && p.endsWith("`") && p.length > 2 ? (
          <code key={i} className="rounded-md border border-white/10 bg-white/[0.06] px-1.5 py-px font-mono text-[0.86em] text-cyan-200">
            {p.slice(1, -1)}
          </code>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </span>
  );
}

export function TypeBadge({ type, compact }: { type: TypeConstat; compact?: boolean }) {
  const m = TYPE_META[type];
  return (
    <span className={cx("inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium", m.color)}>
      <span className={cx("size-1.5 rounded-full", m.dot)} />
      {compact ? m.short : m.label}
    </span>
  );
}

export function CertitudeMeter({ value, withLabel = true }: { value: Certitude; withLabel?: boolean }) {
  const m = CERT_META[value];
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-400" title={m.label}>
      <span className="flex items-end gap-[2px]">
        {[1, 2, 3].map((b) => (
          <span key={b} className={cx("w-[3px] rounded-full", b <= m.bars ? m.color : "bg-white/10")} style={{ height: 4 + b * 3 }} />
        ))}
      </span>
      {withLabel && m.label}
    </span>
  );
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[11px] text-slate-300", className)}>
      {children}
    </span>
  );
}

export function CountUp({ value, duration = 1.2, className }: { value: number; duration?: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const mv = useMotionValue(0);
  const rounded = useTransform(mv, (v) => Math.round(v).toString());
  useEffect(() => {
    const controls = animate(mv, value, { duration, ease: [0.16, 1, 0.3, 1] });
    return controls.stop;
  }, [value, duration, mv]);
  useEffect(() => rounded.on("change", (v) => { if (ref.current) ref.current.textContent = v; }), [rounded]);
  return <span ref={ref} className={className}>0</span>;
}

export function ScoreGauge({ score, grade, size = 176, label = "Score qualité" }: { score: number; grade: string; size?: number; label?: string }) {
  const r = size / 2 - 14;
  const circ = 2 * Math.PI * r;
  const color = scoreColor(score);
  const ref = useRef<SVGSVGElement>(null);
  const inView = useInView(ref, { once: true });
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg ref={ref} width={size} height={size} className="-rotate-90">
        <defs>
          <linearGradient id={`g-${grade}-${score}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#8b5cf6" />
            <stop offset="100%" stopColor={color} />
          </linearGradient>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="5" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} stroke="rgb(255 255 255 / 0.06)" strokeWidth={11} fill="none" />
        {Array.from({ length: 40 }).map((_, i) => {
          const a = (i / 40) * Math.PI * 2;
          return (
            <line key={i} x1={size / 2 + Math.cos(a) * (r + 9)} y1={size / 2 + Math.sin(a) * (r + 9)}
              x2={size / 2 + Math.cos(a) * (r + 12)} y2={size / 2 + Math.sin(a) * (r + 12)}
              stroke="rgb(255 255 255 / 0.12)" strokeWidth={1} />
          );
        })}
        <motion.circle
          cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={11} strokeLinecap="round"
          stroke={`url(#g-${grade}-${score})`} filter="url(#glow)"
          strokeDasharray={circ}
          initial={{ strokeDashoffset: circ }}
          animate={{ strokeDashoffset: inView ? circ * (1 - score / 100) : circ }}
          transition={{ duration: 1.4, ease: [0.16, 1, 0.3, 1] }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="flex items-baseline gap-0.5">
          <CountUp value={score} className="text-5xl font-semibold tracking-tight text-white tabular-nums" />
          <span className="text-sm text-slate-500">/100</span>
        </div>
        <span className="mt-1 rounded-md px-2 py-px text-xs font-bold text-ink-900" style={{ background: color }}>{grade}</span>
        <span className="mt-1 text-[10px] uppercase tracking-[0.14em] text-slate-500">{label}</span>
      </div>
    </div>
  );
}

export function Radar({ data, after, size = 260 }: { data: { label: string; value: number }[]; after?: number[] | null; size?: number }) {
  const cxp = size / 2;
  const cyp = size / 2;
  const R = size / 2 - 42;
  const n = data.length;
  const pt = (i: number, v: number) => {
    const a = (Math.PI * 2 * i) / n - Math.PI / 2;
    return [cxp + Math.cos(a) * R * (v / 10), cyp + Math.sin(a) * R * (v / 10)] as const;
  };
  const poly = (vals: number[]) => vals.map((v, i) => pt(i, v).join(",")).join(" ");
  return (
    <svg width={size} height={size} className="overflow-visible">
      <defs>
        <radialGradient id="radarFill" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
          <stop offset="100%" stopColor="#8b5cf6" stopOpacity={0.25} />
        </radialGradient>
      </defs>
      {[2, 4, 6, 8, 10].map((lv) => (
        <polygon key={lv} points={poly(Array(n).fill(lv))} fill="none" stroke="rgb(255 255 255 / 0.07)" />
      ))}
      {data.map((_, i) => {
        const [x, y] = pt(i, 10);
        return <line key={i} x1={cxp} y1={cyp} x2={x} y2={y} stroke="rgb(255 255 255 / 0.07)" />;
      })}
      {after && (
        <motion.polygon
          points={poly(after)} fill="rgb(52 211 153 / 0.07)" stroke="#34d399" strokeWidth={1.2} strokeDasharray="4 4"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.1 }}
        />
      )}
      <motion.polygon
        points={poly(data.map((d) => d.value))} fill="url(#radarFill)" stroke="#a78bfa" strokeWidth={1.8}
        initial={{ opacity: 0, scale: 0.3 }} animate={{ opacity: 1, scale: 1 }}
        style={{ transformOrigin: `${cxp}px ${cyp}px` }}
        transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
      />
      {data.map((d, i) => {
        const [x, y] = pt(i, d.value);
        const [lx, ly] = pt(i, 13.2);
        return (
          <g key={d.label}>
            <motion.circle cx={x} cy={y} r={3.5} fill={noteColor(d.value)} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 + i * 0.05 }} />
            <text x={lx} y={ly - 5} textAnchor="middle" className="fill-slate-400 text-[10.5px]">{d.label}</text>
            <text x={lx} y={ly + 9} textAnchor="middle" className="fill-white text-[11px] font-semibold tabular-nums">{d.value.toFixed(1).replace(".0", "")}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function SectionTitle({ icon, children, aside }: { icon?: ReactNode; children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-3">
      <h3 className="flex items-center gap-2 text-[13px] font-semibold uppercase tracking-[0.12em] text-slate-400">
        {icon}
        {children}
      </h3>
      {aside}
    </div>
  );
}

export function Card({ children, className, glow }: { children: ReactNode; className?: string; glow?: boolean }) {
  return (
    <div className={cx("relative rounded-2xl glass p-5", glow && "before:pointer-events-none before:absolute before:inset-0 before:-z-10 before:rounded-2xl before:bg-gradient-to-br before:from-violet-500/20 before:to-cyan-400/10 before:blur-2xl", className)}>
      {children}
    </div>
  );
}
