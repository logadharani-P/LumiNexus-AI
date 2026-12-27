import { motion, useReducedMotion } from "framer-motion";
import { AlertTriangle } from "lucide-react";

export type OrbState = "idle" | "listening" | "processing" | "speaking" | "error";

const stateCopy: Record<OrbState, string> = {
  idle: "Idle",
  listening: "Listening",
  processing: "Processing",
  speaking: "Speaking",
  error: "Needs attention",
};

export function AiOrb({
  state = "idle",
  size = 64,
  label,
  className = "",
}: {
  state?: OrbState;
  size?: number;
  label?: string;
  className?: string;
}) {
  const reduced = useReducedMotion();
  const active = state !== "idle";
  const copies = label ?? stateCopy[state];

  return (
    <div
      className={`relative inline-flex items-center justify-center ${className}`}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`AI assistant orb: ${copies}`}
    >
      <motion.div
        animate={reduced ? undefined : { scale: state === "idle" ? [1, 1.045, 1] : [1, 1.1, 1] }}
        transition={{ duration: state === "idle" ? 5 : 1.6, repeat: Infinity, ease: "ease-in-out" }}
        className="absolute rounded-full bg-gradient-to-br from-gold-300/70 via-coffee-500/50 to-espresso/70"
        style={{ inset: "12%" }}
      />
      <motion.div
        animate={reduced ? undefined : { rotate: 360 }}
        transition={{ duration: 22, repeat: Infinity, ease: "linear" }}
        className="absolute rounded-full border border-gold-300/35"
        style={{ inset: "-18%" }}
      >
        <span className="absolute left-1/2 top-0 h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-gold-300" />
      </motion.div>
      <motion.div
        animate={reduced ? undefined : { rotate: -360 }}
        transition={{ duration: 16, repeat: Infinity, ease: "linear" }}
        className="absolute rounded-full border border-coffee-200/25"
        style={{ inset: "-34%" }}
      >
        <span className="absolute bottom-1/4 left-0 h-1 w-1 -translate-x-1/2 rounded-full bg-amber-300/80" />
      </motion.div>

      {state === "listening" || state === "speaking" ? (
        <div className="absolute inset-[-28%] flex items-center justify-center gap-[3px]" aria-hidden="true">
          {[0, 1, 2, 3, 4].map((bar) => (
            <motion.span
              key={bar}
              className="w-1 rounded-full bg-gold-300/90"
              style={{ height: "100%" }}
              animate={reduced ? undefined : { scaleY: [0.45, 1, 0.45] }}
              transition={{ duration: 0.9, repeat: Infinity, ease: "ease-in-out", delay: bar * 0.08 }}
            />
          ))}
        </div>
      ) : null}

      {state === "processing" ? (
        <div className="absolute inset-0 flex items-center justify-center" aria-hidden="true">
          <motion.div
            animate={reduced ? undefined : { rotate: 360 }}
            transition={{ duration: 1.1, repeat: Infinity, ease: "linear" }}
            className="h-16 w-16 rounded-full border-2 border-gold-300/25 border-t-gold-300"
          />
        </div>
      ) : null}

      {state === "error" ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          className="absolute inset-0 flex items-center justify-center rounded-full bg-espresso/85 text-rose-200"
        >
          <AlertTriangle className="h-6 w-6" />
        </motion.div>
      ) : null}

      <div className="relative flex h-2/5 w-2/5 items-center justify-center rounded-full bg-gradient-to-br from-gold-200 via-gold-400 to-coffee-600 shadow-gold">
        <div className="h-3/5 w-3/5 rounded-full bg-ivory/90 blur-[1px]" />
      </div>
    </div>
  );
}
