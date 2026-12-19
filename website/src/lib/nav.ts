"use client";
// Cross-component navigation: the 3D panels and the HUD list call goToFeed(i);
// the pinned feeds section registers how to scroll there.
let handler: ((i: number) => void) | null = null;

export function registerFeedNavigator(fn: ((i: number) => void) | null) {
  handler = fn;
}

export function goToFeed(i: number) {
  handler?.(i);
}
