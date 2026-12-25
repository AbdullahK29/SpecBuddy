(function () {
  "use strict";

  const MAX_LOOK_PX = 3;
  const EYE_TRAVEL_SHARE = 0.13;
  const REPLY_GLANCE_MS = 1600;
  const MOOD_BY_VERDICT = { runs_well: "good", runs_low: "warning", below_min: "bad" };

  const buddy = document.getElementById("buddy");
  if (!buddy) return;
  const screen = buddy.querySelector(".buddy-screen");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const hoverCapable = window.matchMedia("(any-hover: hover)");

  let pointerKind = hoverCapable.matches ? "mouse" : "touch";
  let pointerTarget = null;
  let pointerMovedAt = 0;
  let focusTarget = null;
  let focusActiveAt = 0;
  let glanceTarget = null;
  let glanceTimer = 0;
  let frameRequested = false;

  const canTrack = () => pointerKind !== "touch" && !reducedMotion.matches;

  function applyLayout(layout) {
    const set = (name, value) => buddy.style.setProperty(name, `${value}%`);
    set("--screen-left", layout.screen.left);
    set("--screen-top", layout.screen.top);
    set("--screen-width", layout.screen.width);
    set("--screen-height", layout.screen.height);
    set("--bulb-left", layout.bulb.left);
    set("--bulb-top", layout.bulb.top);
    set("--bulb-size", layout.bulb.width);
  }

  function setLook(x, y) {
    buddy.style.setProperty("--look-x", `${x.toFixed(2)}px`);
    buddy.style.setProperty("--look-y", `${y.toFixed(2)}px`);
  }

  function lookToward(point, strength) {
    const box = screen.getBoundingClientRect();
    const dx = point.x - (box.left + box.width / 2);
    const dy = point.y - (box.top + box.height / 2);
    const distance = Math.hypot(dx, dy);
    if (distance < 1) return setLook(0, 0);
    const limit = Math.min(MAX_LOOK_PX, box.width * EYE_TRAVEL_SHARE) * strength;
    const reach = Math.min(limit, distance / 60);
    setLook((dx / distance) * reach, (dy / distance) * reach);
  }

  function centerOf(element) {
    const box = element.getBoundingClientRect();
    return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
  }

  function updateGaze() {
    frameRequested = false;
    if (!canTrack()) return setLook(0, 0);
    if (glanceTarget && glanceTarget.isConnected) return lookToward(centerOf(glanceTarget), 1);
    const followTextBox = focusTarget && (!pointerTarget || focusActiveAt > pointerMovedAt);
    if (followTextBox) return lookToward(centerOf(focusTarget), 0.7);
    if (pointerTarget) return lookToward(pointerTarget, 1);
    setLook(0, 0);
  }

  function requestGaze() {
    if (frameRequested) return;
    frameRequested = true;
    requestAnimationFrame(updateGaze);
  }

  function setMood(mood) {
    buddy.dataset.mood = mood;
  }

  function showVerdict(verdict) {
    setMood(MOOD_BY_VERDICT[verdict] || "idle");
  }

  function setPower(state) {
    if (state === "busy") setMood("checking");
    if (state === "offline") {
      buddy.dataset.power = "offline";
      setMood("idle");
    } else {
      delete buddy.dataset.power;
    }
  }

  function glanceAt(element) {
    if (!element) return;
    glanceTarget = element;
    clearTimeout(glanceTimer);
    glanceTimer = setTimeout(() => { glanceTarget = null; requestGaze(); }, REPLY_GLANCE_MS);
    requestGaze();
  }

  function trackTextBox(input) {
    const lookAtTextBox = () => { focusTarget = input; focusActiveAt = performance.now(); requestGaze(); };
    input.addEventListener("focus", lookAtTextBox);
    input.addEventListener("input", lookAtTextBox);
    input.addEventListener("blur", () => { focusTarget = null; requestGaze(); });
  }

  function notePointer(event) {
    if (event.pointerType === "touch") {
      pointerKind = "touch";
      pointerTarget = null;
      return requestGaze();
    }
    pointerKind = "mouse";
    pointerTarget = { x: event.clientX, y: event.clientY };
    pointerMovedAt = performance.now();
    requestGaze();
  }

  document.addEventListener("pointermove", notePointer, { passive: true });
  document.addEventListener("pointerdown", notePointer, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { pointerTarget = null; requestGaze(); });
  reducedMotion.addEventListener("change", requestGaze);

  fetch("/static/robot/robot_layout.json")
    .then((response) => (response.ok ? response.json() : null))
    .then((layout) => { if (layout) applyLayout(layout); })
    .catch(() => {});

  window.RigBuddy = { setMood, showVerdict, setPower, glanceAt, trackTextBox };
})();
