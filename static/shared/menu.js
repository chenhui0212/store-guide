export function bindMenu(trigger, menu, height) {
  trigger.popoverTargetElement = menu;
  menu.addEventListener("beforetoggle", event => {
    if (event.newState !== "open") return;
    const bounds = trigger.getBoundingClientRect();
    const right = Math.max(8, document.documentElement.clientWidth - bounds.right);
    menu.style.inset = window.innerHeight - bounds.bottom >= height
      ? `${bounds.bottom + 5}px ${right}px auto auto`
      : `auto ${right}px ${window.innerHeight - bounds.top + 5}px auto`;
  });
}

export function closeMenu(container = document) {
  container.querySelector(".action-menu:popover-open")?.hidePopover();
}

window.addEventListener("scroll", () => closeMenu());
window.addEventListener("resize", () => closeMenu());
