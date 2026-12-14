"use client";

import { useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";

const SPACING = 14;
const FRAME = 1000 / 30;
const REVEAL = 2600;
const BLUR = 12;

function draw(canvas: HTMLCanvasElement, time: number) {
  const context = canvas.getContext("2d");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!context || !width || !height) return;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  context.fillStyle = getComputedStyle(canvas).color;
  const spread = 5200 * Math.max(1, width / 300) ** 2;
  const clusters = [
    [0.5 + 0.34 * Math.sin(time * 0.9), 0.45 + 0.32 * Math.cos(time * 0.7)],
    [0.5 + 0.36 * Math.cos(time * 0.6 + 2), 0.55 + 0.34 * Math.sin(time * 1.1 + 1)],
  ];
  for (let x = 9; x < width; x += SPACING) {
    for (let y = 9; y < height; y += SPACING) {
      const level = Math.min(
        clusters.reduce((sum, [cx, cy]) => sum + Math.exp(-((x - cx * width) ** 2 + (y - cy * height) ** 2) / spread), 0),
        1,
      );
      context.globalAlpha = 0.14 + 0.66 * level;
      context.beginPath();
      context.arc(x, y, 0.9 + 2.1 * level, 0, Math.PI * 2);
      context.fill();
    }
  }
}

type Props = { reveal: boolean; onBlur: (pixels: number) => void; onDone: () => void };

export function GenerationVeil({ reveal, onBlur, onDone }: Props) {
  const veil = useRef<HTMLDivElement>(null);
  const ref = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const cover = veil.current;
    const canvas = ref.current;
    if (!cover || !canvas) return;
    const paint = (progress: number) => {
      const edge = progress * 130;
      cover.style.maskImage = progress ? `linear-gradient(to bottom, transparent ${edge - 30}%, #000 ${edge}%)` : "none";
      cover.style.opacity = progress >= 1 ? "0" : "1";
      onBlur(progress >= 1 ? 0 : (1 - progress) * BLUR);
    };
    paint(0);
    let frame = 0;
    let previous = 0;
    let start = 0;
    if (reduced) {
      draw(canvas, 1);
      if (reveal) {
        frame = requestAnimationFrame(() => {
          paint(1);
          onDone();
        });
      }
      const observer = new ResizeObserver(() => draw(canvas, 1));
      observer.observe(canvas);
      return () => {
        observer.disconnect();
        cancelAnimationFrame(frame);
      };
    }
    const tick = (now: number) => {
      if (reveal) {
        start ||= now;
        const progress = Math.min((now - start) / REVEAL, 1);
        paint(progress);
        if (progress >= 1) {
          onDone();
          return;
        }
      }
      frame = requestAnimationFrame(tick);
      if (now - previous < FRAME) return;
      previous = now;
      draw(canvas, now / 1000);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [reveal, reduced, onBlur, onDone]);

  return (
    <div ref={veil} aria-hidden="true" className="absolute inset-0 bg-raised">
      <canvas ref={ref} className="block size-full text-fg" />
    </div>
  );
}
