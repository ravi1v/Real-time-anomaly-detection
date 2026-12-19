"use client";
import { useEffect, type RefObject } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { setState, type Section } from "./store";

gsap.registerPlugin(ScrollTrigger);

/** marks `name` as the current section while the element crosses the middle of the viewport,
 *  and fades/lifts its [data-reveal] children in */
export function useSection(ref: RefObject<HTMLElement>, name: Section) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const st = ScrollTrigger.create({
      trigger: el,
      start: "top 55%",
      end: "bottom 45%",
      onToggle: (self) => self.isActive && setState({ section: name }),
    });
    const items = el.querySelectorAll("[data-reveal]");
    const tween = items.length
      ? gsap.fromTo(items, { opacity: 0, y: 40, filter: "blur(8px)" }, {
          opacity: 1, y: 0, filter: "blur(0px)", duration: 1, ease: "power3.out", stagger: 0.08,
          scrollTrigger: { trigger: el, start: "top 75%", toggleActions: "play none none reverse" },
        })
      : null;
    return () => { st.kill(); tween?.scrollTrigger?.kill(); tween?.kill(); };
  }, [ref, name]);
}
