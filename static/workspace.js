import {showChat} from "./chat.js?v=6";
import {showIngestion, stopIngestionPreview} from "./upload.js?v=10";

const tabList = document.querySelector(".workspace-tabs");
const tabs = [...tabList.querySelectorAll(".workspace-tab")];
const sessionSidebar = document.querySelector("#session-sidebar");
const compactTabs = window.matchMedia("(max-width: 680px)");

function openTab(tab) {
  const wasHidden = document.getElementById(tab.getAttribute("aria-controls")).hidden;
  for (const candidate of tabs) {
    const selected = candidate === tab;
    candidate.setAttribute("aria-selected", String(selected));
    candidate.tabIndex = selected ? 0 : -1;
    document.getElementById(candidate.getAttribute("aria-controls")).hidden = !selected;
  }

  const isIngestion = tab.dataset.view === "ingestion";
  sessionSidebar.hidden = isIngestion;
  const url = new URL(window.location.href);
  if (isIngestion) url.searchParams.set("view", "ingestion");
  else url.searchParams.delete("view");
  if (url.href !== window.location.href) window.history.replaceState(null, "", url);

  if (isIngestion) {
    if (wasHidden) showIngestion();
  } else {
    stopIngestionPreview();
    showChat();
  }
}

function updateTabOrientation() {
  tabList.setAttribute("aria-orientation", compactTabs.matches ? "horizontal" : "vertical");
}

for (const tab of tabs) tab.addEventListener("click", () => openTab(tab));
compactTabs.addEventListener("change", updateTabOrientation);

tabList.addEventListener("keydown", (event) => {
  const current = tabs.indexOf(event.target);
  if (current < 0) return;
  const previous = compactTabs.matches ? "ArrowLeft" : "ArrowUp";
  const next = compactTabs.matches ? "ArrowRight" : "ArrowDown";
  let index;
  if (event.key === previous) index = (current + tabs.length - 1) % tabs.length;
  else if (event.key === next) index = (current + 1) % tabs.length;
  else if (event.key === "Home") index = 0;
  else if (event.key === "End") index = tabs.length - 1;
  else return;

  event.preventDefault();
  openTab(tabs[index]);
  tabs[index].focus();
});

updateTabOrientation();
const initialView = new URLSearchParams(window.location.search).get("view");
openTab(tabs.find((tab) => tab.dataset.view === initialView) ?? tabs[0]);
