"use client";

import { MotionConfig, motion, useMotionValue, useScroll, useSpring, useTransform } from "motion/react";
import { useRef, type ReactNode } from "react";

import { useReducedMotionSafe } from "./use-reduced-motion";
import { cn } from "@/lib/utils";

/**
 * Motion primitives for the marketing site (see docs/design/MARKETING_SITE.md, "Motion thesis").
 * Motion only answers the visitor: scrolling or moving the pointer. Nothing animates on load,
 * content is visible by default, and `reducedMotion="user"` turns transforms off for people who
 * ask for less motion.
 */

/** The confident deceleration used across the site. */
export const EASE_OUT = [0.16, 1, 0.3, 1] as const;

export function MotionRoot({ children }: { children: ReactNode }) {
  return (
    <MotionConfig reducedMotion="user" transition={{ duration: 0.3, ease: EASE_OUT }}>
      {children}
    </MotionConfig>
  );
}

/**
 * A product shot that starts tilted back in 3D and settles flat as it scrolls up the screen,
 * handing over from the hero to the content.
 */
export function TiltOnScroll({
  children,
  className,
  from = 14,
}: {
  children: ReactNode;
  className?: string;
  /** Starting rotateX in degrees. */
  from?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotionSafe();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "start 25%"] });
  const rotateX = useTransform(scrollYProgress, [0, 1], [from, 0]);
  const scale = useTransform(scrollYProgress, [0, 1], [0.94, 1]);
  return (
    <div ref={ref} className={cn("[perspective:1600px]", className)}>
      <motion.div
        style={reduce ? undefined : { rotateX, scale, transformOrigin: "50% 100%" }}
        className="will-change-transform"
      >
        {children}
      </motion.div>
    </div>
  );
}

/** A card that leans a few degrees towards the pointer (fine pointers only); flat otherwise. */
export function PointerTilt({
  children,
  className,
  max = 6,
}: {
  children: ReactNode;
  className?: string;
  max?: number;
}) {
  const reduce = useReducedMotionSafe();
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const rotateY = useSpring(useTransform(x, [-0.5, 0.5], [-max, max]), { stiffness: 220, damping: 24 });
  const rotateX = useSpring(useTransform(y, [-0.5, 0.5], [max, -max]), { stiffness: 220, damping: 24 });
  return (
    <div className={cn("[perspective:1200px]", className)}>
      <motion.div
        className="h-full"
        style={reduce ? undefined : { rotateX, rotateY }}
        onPointerMove={(e) => {
          if (e.pointerType !== "mouse") return;
          const r = e.currentTarget.getBoundingClientRect();
          x.set((e.clientX - r.left) / r.width - 0.5);
          y.set((e.clientY - r.top) / r.height - 0.5);
        }}
        onPointerLeave={() => {
          x.set(0);
          y.set(0);
        }}
      >
        {children}
      </motion.div>
    </div>
  );
}

/**
 * A gentle one-time reveal for a single important block as it scrolls into view. Use at most
 * once or twice per page; never wrap every section (that is the generic default we avoid).
 * Content starts visible enough to read (opacity 0.4) so a failed script never hides it.
 */
export function Reveal({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0.4, y: 16, filter: "blur(4px)" }}
      whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      viewport={{ once: true, margin: "0px 0px -15% 0px" }}
      transition={{ duration: 0.6, ease: EASE_OUT }}
    >
      {children}
    </motion.div>
  );
}
