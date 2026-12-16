// Positionnement réel indépendant : seule la texture de fond peut se déplacer.
const scene = document.querySelector(".scene");
const parts = document.querySelector(".parts");
const note = document.querySelector(".component-note");
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
let pending = 0;
let xy;
scene.addEventListener("pointermove", event => {
  if (reduce.matches || event.pointerType === "touch") return;
  xy = [event.clientX, event.clientY];
  if (pending) return;
  pending = requestAnimationFrame(() => {
    pending = 0;
    const box = scene.getBoundingClientRect();
    scene.style.setProperty("--mx", (12 * (xy[0] - box.left) / box.width - 6) + "px");
    scene.style.setProperty("--my", (12 * (xy[1] - box.top) / box.height - 6) + "px");
  });
}, {passive:true});
scene.addEventListener("pointerleave", () => {
  cancelAnimationFrame(pending);
  pending = 0;
  scene.style.removeProperty("--mx");
  scene.style.removeProperty("--my");
});
parts.addEventListener("click", event => {
  const chosen = event.target.closest(".part");
  if (!chosen) return;
  const select = chosen.getAttribute("aria-pressed") !== "true";
  for (const button of parts.querySelectorAll("[aria-pressed=true]")) button.setAttribute("aria-pressed", "false");
  for (const block of scene.querySelectorAll(".placed")) {
    block.classList.toggle("is-active", select && block.dataset.component === chosen.dataset.component);
  }
  chosen.setAttribute("aria-pressed", String(select));
  note.textContent = select ? chosen.dataset.info : note.dataset.default;
});
