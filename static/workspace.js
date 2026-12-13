import {showChat} from "./chat/index.js";
import {showIngestion, hideIngestion} from "./ingestion/index.js";
import {closeMenu} from "./shared/menu.js";

const tabList = document.querySelector(".workspace-tabs");
const tabs = [...tabList.querySelectorAll(".workspace-tab")];
const help = document.querySelector("#help-dialog");
document.querySelector("#open-help").addEventListener("click", () => help.showModal());

function openTab(tab) {
  const wasHidden = document.getElementById(tab.getAttribute("aria-controls")).hidden;
  if (wasHidden) closeMenu();
  for (const candidate of tabs) {
    const selected = candidate === tab;
    candidate.setAttribute("aria-selected", String(selected));
    candidate.tabIndex = selected ? 0 : -1;
    document.getElementById(candidate.getAttribute("aria-controls")).hidden = !selected;
  }

  const isIngestion = tab.dataset.view === "ingestion";
  document.title = tab.textContent.trim() + " · 店铺指南";
  const url = new URL(window.location.href);
  if (isIngestion) url.searchParams.set("view", "ingestion");
  else url.searchParams.delete("view");
  if (url.href !== window.location.href) window.history.replaceState(null, "", url);

  if (isIngestion) {
    if (wasHidden) showIngestion();
  } else {
    hideIngestion();
    showChat();
  }
}

for (const tab of tabs) tab.addEventListener("click", () => openTab(tab));

tabList.addEventListener("keydown", (event) => {
  const current = tabs.indexOf(event.target);
  if (current < 0) return;
  let index;
  if (event.key === "ArrowLeft") index = (current + tabs.length - 1) % tabs.length;
  else if (event.key === "ArrowRight") index = (current + 1) % tabs.length;
  else if (event.key === "Home") index = 0;
  else if (event.key === "End") index = tabs.length - 1;
  else return;

  event.preventDefault();
  openTab(tabs[index]);
  tabs[index].focus();
});

const initialView = new URLSearchParams(window.location.search).get("view");
openTab(tabs.find((tab) => tab.dataset.view === initialView) ?? tabs[0]);
