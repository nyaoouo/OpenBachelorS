"use strict";

const el = (id) => document.getElementById(id);
const gifts = [];
const kinds = {
  item: "道具",
  operator: "干员",
  skin: "皮肤",
  avatar: "头像",
  background: "首页场景",
  theme: "首页主题",
  namecard: "名片主题",
};
const mailForm = el("mail-form");
const player = el("player");
const identityPlayer = el("identity-player");
const identityName = el("identity-name");
const identityNumber = el("identity-number");
const rosterSearch = el("roster-search");
const bundlePlayer = el("bundle-player");
const bundleProduct = el("bundle-product");
const poolSelect = el("pool");
const gachaHistoryPlayer = el("gacha-history-player");
const stageDropForm = el("stage-drop-form");
const stageDropMultiplier = el("stage-drop-multiplier");
const stageDropCacheRefresh = el("refresh-stage-drop-cache");
const trustForm = el("trust-form");
const trustMultiplier = el("trust-multiplier");
const exploreRulesForm = el("explore-rules-form");
const baseEfficiencyForm = el("base-efficiency-form");
const baseEfficiencyMultiplier = el("base-efficiency-multiplier");
const recruitSwitch = el("recruit-settings-enabled");
const weeklySupplySwitch = el("weekly-supply-enabled");
const sideStoryReopenForm = el("side-story-reopen-form");
const sideStoryActivity = el("side-story-activity");
const sideStoryBattleEnd = el("side-story-battle-end");
const sideStoryReopenReset = el("side-story-reopen-reset");
let sending = false;
let historyRequest = 0;
let deletingMail = false;
let identityRequest = 0;
let rosterRequest = 0;
let rosterRows = [];
let removingOperator = false;
let bundleRequest = 0;
let gachaHistoryRequest = 0;
let bundleRows = [];
let resettingBundle = false;
let poolReady = false;
let chosenPool = null;
let poolRows = [];
let savingPool = false;
let poolSelection = 0;
let schedulePools = [];
let savingSchedule = false;
let scheduleRequest = 0;
let stageDropsReady = false;
let stageDropsBusy = false;
let stageDropCalibration = null;
let stageDropCacheBusy = false;
let stageDropCacheRequest = 0;
let trustReady = false;
let trustBusy = false;
let exploreRulesReady = false;
let exploreRulesBusy = false;
let exploreRulesDefault = null;
let baseEfficiencyReady = false;
let baseEfficiencyBusy = false;
let recruitSettingsBusy = false;
let recruitEnabled = null;
let weeklySupplyRequest;
let weeklySupplySettings = null;
let sideStoryReopenSettings = null;
let sideStoryReopenRequest;
let assistView = null;
let assistRequest = 0;
let assistRevealTimer;
const assistPending = new Set();
const assistTab = document.querySelector('nav button[data-panel="assist"]');
const assistDelay = el("assist-win-delay");
const assistFeatures = [
  ["auto_win", "自动胜利（三星）", 0],
  ["eat_enemy", "不损失生命", 1],
  ["speed_3x", "三倍速", 2],
  ["zero_cost", "部署零费用", 1],
  ["zero_deploy_cnt", "不占部署人数", 1],
  ["deploy_everywhere", "任意地块部署", 1],
  ["zero_cooldown", "无再部署冷却", 1],
  ["unlimited_token", "召唤物无限", 1],
  ["no_sp", "技力无限", 1],
  ["withdraw_everything", "可撤退一切单位", 1],
  ["heal_everyone", "所有单位可被治疗", 1],
  ["unlimited_ammo", "弹药无限", 1],
  ["global_range", "全图攻击范围", 3],
  ["anti_air", "全员可攻击空中", 3],
  ["true_aoe", "攻击目标数无上限", 3],
  ["no_ban_card", "解除干员禁用", 1],
  ["cloner_assist", "助战可选编队内干员", 4],
  ["allow_dup_char", "允许重复干员", 4],
  ["auto_skill", "自动释放技能", 3],
];
const assistGroups = [
  null,
  ["立即生效", "战斗中随时切换，立即生效。"],
  ["三倍速", "下次点击战斗速度按钮时生效。关闭后，已处于三倍速的战斗保持三倍速，直到再点一次速度按钮。"],
  ["对之后部署的单位生效",
    "全图攻击范围、自动释放技能：修改后新部署的干员（和新创建的投射物）生效。"
    + "全员可攻击空中、攻击目标数无上限：目标选择立即生效，后者的另一部分效果仅对修改后部署的干员生效。"],
  ["编队与开战时生效", "下次编辑编队或开始战斗时生效。"],
];

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function note(id, message = "", error = false) {
  el(id).textContent = message;
  el(id).dataset.error = String(error);
}

async function api(path, method = "GET", data) {
  const options = { method, cache: "no-store" };
  if (data !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(data);
  }
  const response = await fetch("/admin/api/" + path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload.detail;
    const message = Array.isArray(detail) ? detail[0]?.msg : detail;
    throw Object.assign(new Error(message || ("请求失败，HTTP " + response.status)), { status: response.status });
  }
  return payload;
}

const resourceRebuildButton = el("open-resource-rebuild");
const resourceRebuildDialog = el("resource-rebuild-dialog");
const rebuildNow = el("start-resource-rebuild");
const resourceScopeLabels = {
  "pool-schedules": "卡池档期",
  "weekly-supply": "资源关日程",
  "side-story-reopen": "当前活动",
};
const scheduleModeLabels = { default: "跟随原档期", open: "手动开启", closed: "手动关闭" };
const rebuildRequestKey = "obs-resource-request-rebuild";
let resourceDraft;
let readingResourceDraft;
let savingResourceDrafts = 0;
let restoringRebuild = true;
let postingRebuild = false;
let rebuildJob;

const resourceDelay = () => new Promise((resolve) => setTimeout(resolve, 800));
const resourceJobActive = (job) => job?.status === "queued" || job?.status === "running";
const resourceRebuilding = () => postingRebuild || resourceJobActive(rebuildJob);
const pendingResourceScope = (scope) => resourceDraft?.pending.includes(scope);
const resourceEndpointMissing = (error) => error.status === 404 || error.status === 405;

function drawResourceDraftNotes() {
  note("schedule-draft", pendingResourceScope("pool-schedules") ? "所选档期已保存，待重建。" : "");
  const weeklyCurrent = weeklySupplySettings ? "当前生效：" + (weeklySupplySettings.active ? "全周开放" : "原日程") + " · " : "";
  const weeklyLabel = pendingResourceScope("weekly-supply")
    ? weeklyCurrent + "待生效：" + (resourceDraft.weeklySupply ? "全周开放" : "原日程") : "";
  note("weekly-supply-draft", weeklyLabel);
  const activity = resourceDraft?.sideStoryReopen;
  const activityName = sideStoryActivityInfo(activity?.activityId)?.name ?? activity?.activityId ?? "默认当前官方活动";
  const end = chinaTimeInput(activity?.battleEndTime).replace("T", " ");
  note("side-story-reopen-draft", pendingResourceScope("side-story-reopen")
    ? "待生效：" + activityName + (end ? " · " + end + "（UTC+8）" : "") : "");
}

function renderResourceRebuild() {
  const pending = resourceDraft?.pending ?? [];
  const rebuilding = resourceRebuilding();
  resourceRebuildButton.hidden = !pending.length && !rebuilding;
  resourceRebuildButton.textContent = rebuilding ? "资源重建中" : "重建资源包";
  el("resource-rebuild-description").hidden = !pending.length || rebuilding;
  el("resource-rebuild-scopes").replaceChildren(
    ...pending.map((scope) => node("li", resourceScopeLabels[scope])),
  );
  el("defer-resource-rebuild").textContent = pending.length && !rebuilding ? "留到下次启动" : "关闭";
  rebuildNow.disabled = !pending.length || rebuilding || savingResourceDrafts > 0 || restoringRebuild;
  drawResourceDraftNotes();
}

function acceptResourceDraft(draft) {
  if (draft && resourceDraft
      && (draft.draftRevision < resourceDraft.draftRevision || draft.revision < resourceDraft.revision)) return;
  resourceDraft = draft;
  renderResourceRebuild();
}

function readResourceDraft(refresh = false) {
  if (readingResourceDraft && !refresh) return readingResourceDraft;
  const before = resourceDraft;
  const request = api("resource-settings").then((draft) => {
    if (readingResourceDraft === request) acceptResourceDraft(draft);
  }).catch((error) => {
    if (!resourceEndpointMissing(error)) throw error;
    if (readingResourceDraft === request && resourceDraft === before) acceptResourceDraft(null);
  }).then(() => resourceDraft).finally(() => {
    if (readingResourceDraft === request) readingResourceDraft = null;
  });
  readingResourceDraft = request;
  return request;
}

async function saveResourceDraft(scope, input) {
  savingResourceDrafts++;
  renderResourceRebuild();
  try {
    if (!resourceDraft && !await readResourceDraft()) return false;
    acceptResourceDraft(await api("resource-settings", "PUT", { scope, input }));
    return true;
  } finally {
    savingResourceDrafts--;
    renderResourceRebuild();
  }
}

function refreshResourceFormControls() {
  updateScheduleControls();
  updateWeeklySupplyControls();
  renderSideStoryReopenControls();
}

function reloadResourceForms() {
  const draft = readResourceDraft(true).catch(() => {});
  return Promise.all([draft, loadSchedule(), updateWeeklySupply(undefined, true), updateSideStoryReopen(undefined, true)]);
}

function resourceSize(bytes) {
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}

function drawRebuildJob(job) {
  const { phase, status, resources, download, compile, result, error } = job;
  const active = resourceJobActive(job);
  const bar = el("resource-rebuild-progress");
  bar.hidden = !active;
  let message = {
    queued: "等待处理", checking: "正在检查本机资源", downloading: "正在下载资源", compiling: "正在编译资源",
    verifying: "正在验证资源", applying: "正在应用设置",
  }[phase];
  if (status === "done") message = job.current ? "已重建，请完全退出并重新启动游戏。" : "重建结果已由后续设置更新。";
  if (status === "failed" || status === "interrupted") message = "重建未完成，已保存的设定可以重试。";
  note("resource-rebuild-status", message || "正在处理资源。", status === "failed" || status === "interrupted");

  const details = [];
  if (resources.required) {
    details.push("命中缓存 " + resources.cached + "/" + resources.required + " · 已下载 " + resources.downloaded
      + " 项 · 待处理 " + resources.pending + " 项");
  }
  const downloading = active && download && (phase === "downloading" || phase === "verifying");
  if (downloading) {
    const transfer = download.total == null
      ? "已接收 " + resourceSize(download.received) : resourceSize(download.received) + " / " + resourceSize(download.total);
    details.push([download.filename, download.source, transfer].filter(Boolean).join(" · "));
  }
  if (active && phase === "compiling" && compile) {
    details.push([compile.name, compile.total == null ? null : compile.finished + "/" + compile.total].filter(Boolean).join(" · "));
  }
  if (active && job.issue) details.push([job.issue.filename, job.issue.source, job.issue.reason].filter(Boolean).join(" · "));
  if (error) details.push(error.message);
  if (result?.resVersion) details.push("资源版本 " + result.resVersion);
  note("resource-rebuild-details", details.join(" · "));

  const total = downloading ? download.total : phase === "compiling" ? compile?.total : null;
  if (active && total > 0) {
    bar.max = total;
    bar.value = downloading ? download.received : compile.finished;
  } else bar.removeAttribute("value");
  renderResourceRebuild();
  refreshResourceFormControls();
}

function pendingRebuildRequest(request) {
  try {
    if (request === null) sessionStorage.removeItem(rebuildRequestKey);
    else if (request !== undefined) sessionStorage.setItem(rebuildRequestKey, JSON.stringify(request));
    else return JSON.parse(sessionStorage.getItem(rebuildRequestKey) || "null");
  } catch (error) {
    console.warn("无法恢复本页的资源重建请求。", error);
  }
  return null;
}

async function watchRebuild(initial) {
  rebuildJob = initial;
  drawRebuildJob(initial);
  while (rebuildJob.jobId === initial.jobId && resourceJobActive(rebuildJob)) {
    await resourceDelay();
    try {
      const job = await api("resource-jobs/" + encodeURIComponent(initial.jobId));
      if (job.sequence >= rebuildJob.sequence) {
        rebuildJob = job;
        drawRebuildJob(job);
      }
    } catch (error) {
      if (resourceEndpointMissing(error)) {
        rebuildJob = null;
        el("resource-rebuild-progress").hidden = true;
        renderResourceRebuild();
        refreshResourceFormControls();
        throw error;
      }
      note("resource-rebuild-status", "连接中断，正在重新查询资源任务。");
    }
  }
  if (rebuildJob.status === "done" || rebuildJob.error?.statusCode === 409) await reloadResourceForms();
  else await readResourceDraft();
}

async function postRebuild(request) {
  postingRebuild = true;
  pendingRebuildRequest(request);
  renderResourceRebuild();
  refreshResourceFormControls();
  note("resource-rebuild-status", "正在提交重建…");
  note("resource-rebuild-details");
  try {
    for (;;) {
      let job;
      try {
        job = await api("resource-jobs", "POST", request);
      } catch (error) {
        if (error.status && error.status < 500) {
          pendingRebuildRequest(null);
          throw error;
        }
        note("resource-rebuild-status", "连接中断，正在重新确认重建请求。");
        await resourceDelay();
        continue;
      }
      pendingRebuildRequest(null);
      await watchRebuild(job);
      return;
    }
  } catch (error) {
    note("resource-rebuild-status", error.message, true);
    if (error.status === 409) await reloadResourceForms();
    else await readResourceDraft().catch(() => {});
  } finally {
    postingRebuild = false;
    renderResourceRebuild();
    refreshResourceFormControls();
  }
}

async function restoreResourceRebuild() {
  try {
    let view;
    while (!view) {
      try {
        if (!await readResourceDraft()) return;
        view = await api("resource-jobs");
      } catch (error) {
        if (resourceEndpointMissing(error)) return;
        note("resource-rebuild-status", "连接中断，正在重新查询资源任务。");
        await resourceDelay();
      }
    }
    const submitted = pendingRebuildRequest();
    const rebuilds = view.jobs.filter((job) => job.scope === "rebuild");
    const saved = rebuilds.find((job) => job.requestId === submitted?.requestId);
    const active = rebuilds.find(resourceJobActive);
    if (saved || active) {
      pendingRebuildRequest(null);
      await watchRebuild(active || saved);
    } else if (submitted?.input?.draftRevision === resourceDraft.draftRevision
               && submitted.baseRevision === resourceDraft.revision && resourceDraft.pending.length) {
      await postRebuild(submitted);
    } else {
      pendingRebuildRequest(null);
      const failed = rebuilds.find((job) => (job.status === "failed" || job.status === "interrupted")
        && job.input.draftRevision === resourceDraft.draftRevision);
      if (failed) {
        rebuildJob = failed;
        drawRebuildJob(failed);
      }
    }
  } catch (error) {
    note("resource-rebuild-status", error.message, true);
  } finally {
    restoringRebuild = false;
    renderResourceRebuild();
  }
}

resourceRebuildButton.addEventListener("click", () => {
  if (rebuildJob && !resourceRebuilding() && rebuildJob.input.draftRevision !== resourceDraft?.draftRevision) {
    rebuildJob = null;
    note("resource-rebuild-status");
    note("resource-rebuild-details");
  }
  resourceRebuildDialog.showModal();
});
rebuildNow.addEventListener("click", () => {
  if (rebuildNow.disabled) return;
  const requestId = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
  postRebuild({
    scope: "rebuild",
    input: { draftRevision: resourceDraft.draftRevision },
    baseRevision: resourceDraft.revision,
    requestId,
  });
});

function itemLabel(entry) {
  return entry.name ? entry.name + " · " + entry.id : entry.id;
}

function playerLabel(entry) {
  const display = entry.name + (entry.number ? "#" + entry.number : "");
  return itemLabel({ ...entry, name: display });
}

function makeCatalog(inputId, resultId, noteId, kind, minRarity = 0, extra = {}) {
  const input = el(inputId);
  const result = el(resultId);
  let items = [];
  let timer;
  let request = 0;

  async function search() {
    const attempt = ++request;
    items = [];
    result.replaceChildren(new Option("正在搜索…", ""));
    try {
      const query = new URLSearchParams({ kind: kind(), q: input.value.trim(), min_rarity: minRarity, ...extra });
      const data = await api("catalog?" + query);
      if (attempt !== request) return;
      items = data.items;
      result.replaceChildren(new Option(items.length ? "请选择" : "没有匹配项", ""));
      for (const entry of items) result.append(new Option(itemLabel(entry), entry.id));
      note(noteId, items.length === 30 ? "显示前 30 项，可继续输入缩小范围。" : "");
    } catch (error) {
      if (attempt !== request) return;
      result.replaceChildren(new Option("搜索失败", ""));
      note(noteId, error.message, true);
    }
  }

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(search, 170);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      clearTimeout(timer);
      search();
    }
  });
  return { search, chosen: () => items.find((item) => item.id === result.value) };
}

function rowTitle(title, secondary = "") {
  const label = node("div", title, "row-label");
  if (secondary) label.append(node("small", secondary));
  return label;
}

function removeButton(name, remove) {
  const button = node("button", "移除");
  button.type = "button";
  button.setAttribute("aria-label", "移除 " + name);
  button.addEventListener("click", remove);
  return button;
}

function updateSend() {
  el("send-mail").disabled = sending || !player.value || gifts.length === 0;
}

const giftKind = el("gift-kind");
const giftCount = el("gift-count");
const clearMail = el("clear-mail");
const mailHistory = el("mail-history");
const giftSearch = makeCatalog("gift-search", "gift-result", "gift-search-note", () => giftKind.value);
giftCount.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    el("add-gift").click();
  }
});
giftKind.addEventListener("change", () => {
  giftCount.disabled = giftKind.value !== "item";
  giftCount.value = 1;
  giftSearch.search();
});

function drawGifts() {
  const list = el("gift-list");
  list.replaceChildren();
  for (const [index, gift] of gifts.entries()) {
    const row = node("li");
    row.append(rowTitle(itemLabel(gift), kinds[gift.kind] + " × " + gift.count),
      removeButton(gift.name || gift.id, () => {
        gifts.splice(index, 1);
        drawGifts();
      }));
    list.append(row);
  }
  updateSend();
}

el("add-gift").addEventListener("click", () => {
  const chosen = giftSearch.chosen();
  if (!chosen) {
    note("mail-status", "请先选择附件。", true);
    return;
  }
  const kind = giftKind.value;
  const count = kind === "item" ? giftCount.valueAsNumber : 1;
  if (!Number.isInteger(count) || count < 1 || count > Number(giftCount.max)) {
    note("mail-status", "单项附件数量必须为 1 至 " + giftCount.max + " 的整数。", true);
    return;
  }
  if (gifts.some((entry) => entry.kind === kind && entry.id === chosen.id)) {
    note("mail-status", "该附件已添加。", true);
    return;
  }
  gifts.push({ id: chosen.id, name: chosen.name, kind, count });
  note("mail-status");
  drawGifts();
});

async function loadHistory(message = "") {
  const attempt = ++historyRequest;
  const target = player.value;
  mailHistory.replaceChildren();
  clearMail.disabled = true;
  note("history-note", target ? "正在读取…" : "选择收件玩家后查看。");
  if (!target) return;
  try {
    const data = await api("players/" + encodeURIComponent(target) + "/mail");
    if (attempt !== historyRequest) return;
    note("history-note", message || (data.mail.length ? "" : "暂无发送记录。"));
    for (const mail of data.mail) {
      const row = node("li");
      const time = new Date(mail.createdAt * 1000).toLocaleString("zh-CN");
      const attachments = mail.attachments.map((gift) => gift.id + " × " + gift.count);
      const state = mail.invalidCount ? "附件数量异常，游戏内已隐藏" : (mail.claimed ? "已领取" : "待领取");
      const button = node("button", "删除", "danger");
      button.type = "button";
      button.setAttribute("aria-label", "删除邮件 " + mail.subject);
      button.addEventListener("click", () => deleteMail(mail));
      row.append(rowTitle(mail.subject, [time, state, ...attachments].join(" · ")), button);
      mailHistory.append(row);
    }
    clearMail.disabled = deletingMail || !data.mail.length;
  } catch (error) {
    if (attempt === historyRequest) note("history-note", error.message, true);
  }
}

async function deleteMail(mail) {
  const target = player.value;
  if (!target || deletingMail) return;
  const recipient = player.selectedOptions[0].textContent;
  const selection = mail ? "邮件「" + mail.subject + "」" : "全部后台邮件";
  if (!window.confirm("删除「" + recipient + "」的" + selection + "？未领取的附件会一并删除。")) return;

  deletingMail = true;
  clearMail.disabled = true;
  try {
    const query = mail ? "?mail_id=" + encodeURIComponent(mail.id) : "";
    const { removed } = await api("players/" + encodeURIComponent(target) + "/mail" + query, "DELETE");
    if (target === player.value) {
      await loadHistory(removed ? "已删除 " + removed + " 封邮件。" : "没有可删除的邮件。");
    }
  } catch (error) {
    if (target === player.value) note("history-note", error.message, true);
  } finally {
    deletingMail = false;
    clearMail.disabled = mailHistory.childElementCount === 0;
  }
}

player.addEventListener("change", () => {
  updateSend();
  loadHistory();
});
el("refresh-mail").addEventListener("click", () => loadHistory());
clearMail.addEventListener("click", () => deleteMail());
mailForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const target = player.value;
  if (sending || !target || !gifts.length) return;
  sending = true;
  updateSend();
  note("mail-status", "正在发送…");
  try {
    await api("players/" + encodeURIComponent(target) + "/mail", "POST", {
      subject: el("subject").value.trim(),
      content: el("content").value,
      attachments: gifts.map(({ id, kind, count }) => ({ id, kind, count })),
    });
    if (target === player.value) {
      el("subject").value = "";
      el("content").value = "";
      gifts.length = 0;
      drawGifts();
      loadHistory();
    }
    note("mail-status", "邮件已发送。");
  } catch (error) {
    note("mail-status", error.message, true);
  } finally {
    sending = false;
    updateSend();
  }
});

async function loadPlayers() {
  try {
    const { players } = await api("players");
    for (const select of [player, identityPlayer, bundlePlayer, gachaHistoryPlayer]) {
      select.replaceChildren(new Option(players.length ? "请选择玩家" : "暂无开荒存档", ""));
      for (const entry of players) select.append(new Option(playerLabel(entry), entry.id));
    }
  } catch (error) {
    player.replaceChildren(new Option("读取玩家失败", ""));
    identityPlayer.replaceChildren(new Option("读取玩家失败", ""));
    bundlePlayer.replaceChildren(new Option("读取玩家失败", ""));
    gachaHistoryPlayer.replaceChildren(new Option("读取玩家失败", ""));
    note("mail-status", error.message, true);
    note("identity-status", error.message, true);
    note("bundle-status", error.message, true);
    note("gacha-history-status", error.message, true);
  }
}

function enableIdentity(enabled) {
  identityName.disabled = !enabled;
  identityNumber.disabled = !enabled;
  el("save-identity").disabled = !enabled;
  el("skip-tutorial").disabled = !enabled;
  el("graduate-player").disabled = !enabled;
}

function identityPath(target) {
  return "players/" + encodeURIComponent(target) + "/identity";
}

function drawRoster() {
  const query = rosterSearch.value.trim().toLowerCase();
  const operators = rosterRows.filter((entry) =>
    [entry.name, entry.id, entry.profession].some((value) => value.toLowerCase().includes(query)));
  el("roster-rows").replaceChildren(...operators.map((entry) => {
    const row = node("tr");
    const name = node("th", entry.name);
    name.scope = "row";
    if (entry.profession) name.append(node("small", entry.profession));
    const remove = node("button", "移除", "danger");
    remove.type = "button";
    remove.disabled = removingOperator;
    remove.setAttribute("aria-label", "移除" + entry.name);
    remove.addEventListener("click", () => removeOperator(entry));
    const action = node("td");
    action.append(remove);
    row.append(name, node("td", entry.rarity === null ? "—" : entry.rarity + "★"),
      node("td", String(entry.phase)), node("td", String(entry.level)), node("td", String(entry.potential)), action);
    return row;
  }));
  el("roster-table").hidden = !operators.length;
  const total = "已拥有 " + rosterRows.length + " 名";
  note("roster-status", query ? "找到 " + operators.length + " 名 · " + total : total);
}

async function removeOperator(entry) {
  const target = identityPlayer.value;
  if (!target || removingOperator) return;
  const label = identityPlayer.selectedOptions[0].text;
  if (!window.confirm("从「" + label + "」的存档中移除干员「" + entry.name + "」？"
    + "操作前会备份存档，并清理编队、基建、助战位和首页干员中的该干员。")) return;
  removingOperator = true;
  drawRoster();
  note("identity-status", "正在备份并移除干员…");
  try {
    const { backup } = await api(
      "players/" + encodeURIComponent(target) + "/operators/" + encodeURIComponent(entry.instId), "DELETE");
    note("identity-status", "已移除「" + entry.name + "」。请重新登录游戏。原存档备份 " + backup);
  } catch (error) {
    note("identity-status", error.message, true);
  } finally {
    removingOperator = false;
    loadRoster();
  }
}

async function loadRoster() {
  const request = ++rosterRequest;
  const target = identityPlayer.value;
  rosterRows = [];
  rosterSearch.disabled = true;
  el("refresh-roster").disabled = true;
  el("roster-table").hidden = true;
  el("roster-rows").replaceChildren();
  note("roster-status", target ? "正在读取干员…" : "请先选择玩家。");
  if (!target) return;
  try {
    const { operators } = await api("players/" + encodeURIComponent(target) + "/operators");
    if (request !== rosterRequest) return;
    rosterRows = operators;
    rosterSearch.disabled = !operators.length;
    drawRoster();
  } catch (error) {
    if (request === rosterRequest) note("roster-status", error.message, true);
  } finally {
    if (request === rosterRequest) el("refresh-roster").disabled = false;
  }
}

rosterSearch.addEventListener("input", drawRoster);
el("refresh-roster").addEventListener("click", loadRoster);

identityPlayer.addEventListener("change", async () => {
  const request = ++identityRequest;
  const target = identityPlayer.value;
  const exportPlayer = el("export-player");
  exportPlayer.hidden = !target;
  if (target) exportPlayer.href = "/admin/api/players/" + encodeURIComponent(target) + "/export";
  else exportPlayer.removeAttribute("href");
  rosterSearch.value = "";
  loadRoster();
  identityName.value = identityNumber.value = "";
  enableIdentity(false);
  note("identity-status", target ? "正在读取…" : "");
  if (!target) return;
  try {
    const { player: entry } = await api(identityPath(target));
    if (request !== identityRequest) return;
    identityName.value = entry.name;
    identityNumber.value = entry.number;
    enableIdentity(true);
    note("identity-status");
  } catch (error) {
    if (request === identityRequest) note("identity-status", error.message, true);
  }
});

el("identity-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const target = identityPlayer.value;
  if (!target || identityPlayer.disabled || identityName.disabled) return;
  const fields = { name: identityName.value.trim(), number: identityNumber.value };
  identityPlayer.disabled = true;
  enableIdentity(false);
  note("identity-status", "正在保存…");
  try {
    const { player: entry } = await api(identityPath(target), "PUT", fields);
    identityName.value = entry.name;
    identityNumber.value = entry.number;
    for (const select of [player, identityPlayer, bundlePlayer, gachaHistoryPlayer]) {
      const option = Array.from(select.options).find((item) => item.value === target);
      if (option) option.text = playerLabel(entry);
    }
    note("identity-status", "玩家资料已保存。");
  } catch (error) {
    note("identity-status", error.message, true);
  } finally {
    identityPlayer.disabled = false;
    enableIdentity(true);
  }
});

el("skip-tutorial").addEventListener("click", async () => {
  const target = identityPlayer.value;
  if (!target || identityPlayer.disabled || identityName.disabled) return;
  const label = identityPlayer.selectedOptions[0].text;
  if (!window.confirm("为「" + label + "」跳过新手教程？操作前会备份存档，保留关卡、干员和资源。")) return;
  identityPlayer.disabled = true;
  enableIdentity(false);
  note("identity-status", "正在备份并跳过新手教程…");
  try {
    const { backup } = await api("players/" + encodeURIComponent(target) + "/skip-tutorial", "POST");
    note("identity-status", backup
      ? "已跳过新手教程。请重新登录游戏。原存档备份 " + backup
      : "新手教程已跳过。请重新登录游戏。");
  } catch (error) {
    note("identity-status", error.message, true);
  } finally {
    identityPlayer.disabled = false;
    enableIdentity(true);
  }
});

el("graduate-player").addEventListener("click", async () => {
  const target = identityPlayer.value;
  if (!target || identityPlayer.disabled || identityName.disabled) return;
  const label = identityPlayer.selectedOptions[0].text;
  if (!window.confirm("为「" + label + "」加载完全体存档？此操作会备份原存档并覆盖当前游戏进度。")) return;
  identityPlayer.disabled = true;
  enableIdentity(false);
  note("identity-status", "正在备份并加载完全体存档…");
  try {
    const { backup } = await api("players/" + encodeURIComponent(target) + "/graduate", "POST");
    note("identity-status", "完全体存档已载入。请重新登录游戏。原存档备份 " + backup);
    loadRoster();
  } catch (error) {
    note("identity-status", error.message, true);
  } finally {
    identityPlayer.disabled = false;
    enableIdentity(true);
  }
});

function selectedBundle() {
  return bundleRows.find((row) => row.id === bundleProduct.value);
}

function showBundleLimit() {
  const row = selectedBundle();
  bundleProduct.disabled = resettingBundle || !bundleRows.length;
  el("reset-bundle").disabled = resettingBundle || !row || row.remaining === row.limit;
  el("refresh-bundle").disabled = resettingBundle || !bundlePlayer.value;
  note("bundle-count", row
    ? "已购 " + (row.limit - row.remaining) + " / " + row.limit
      + " 次，剩余 " + row.remaining + " 次" + (row.onSale ? "" : " · 当前未上架")
    : "");
}

function bundlePath(playerId) {
  return "players/" + encodeURIComponent(playerId) + "/shop-bundle-limits";
}

async function loadBundleLimits(previous = "") {
  const request = ++bundleRequest;
  const target = bundlePlayer.value;
  bundleRows = [];
  bundleProduct.replaceChildren(new Option(target ? "正在读取礼包…" : "请先选择玩家", ""));
  showBundleLimit();
  note("bundle-status");
  if (!target) return;
  try {
    const { bundles } = await api(bundlePath(target));
    if (request !== bundleRequest) return;
    bundleRows = bundles;
    bundleProduct.replaceChildren(new Option("请选择礼包", ""));
    for (const row of bundles) {
      bundleProduct.append(new Option(itemLabel(row), row.id));
    }
    if (bundles.some((row) => row.id === previous)) bundleProduct.value = previous;
    showBundleLimit();
  } catch (error) {
    if (request !== bundleRequest) return;
    bundleProduct.replaceChildren(new Option("读取礼包失败", ""));
    note("bundle-status", error.message, true);
  }
}

bundlePlayer.addEventListener("change", () => loadBundleLimits());
el("refresh-bundle").addEventListener("click", () => loadBundleLimits(bundleProduct.value));

bundleProduct.addEventListener("change", () => {
  note("bundle-status");
  showBundleLimit();
});

el("reset-bundle").addEventListener("click", async () => {
  const target = bundlePlayer.value;
  const row = selectedBundle();
  if (!target || !row || resettingBundle || row.remaining === row.limit) return;
  const label = bundlePlayer.selectedOptions[0].text;
  if (!window.confirm("为「" + label + "」重置「" + row.name + "」的购买次数？已获奖励会保留。")) return;
  resettingBundle = bundlePlayer.disabled = true;
  showBundleLimit();
  note("bundle-status", "正在重置…");
  try {
    const { bundle } = await api(bundlePath(target) + "/" + encodeURIComponent(row.id), "DELETE");
    bundleRows[bundleRows.indexOf(row)] = bundle;
    note("bundle-status", "已重置。请在游戏中重新打开商店。");
  } catch (error) {
    note("bundle-status", error.message, true);
  } finally {
    resettingBundle = bundlePlayer.disabled = false;
    showBundleLimit();
  }
});

const operators = makeCatalog(
  "operator-search", "operator-result", "operator-search-note", () => "operator", 3, { for_pool: "true" },
);
const poolTotal = () => poolRows.reduce((total, entry) => total + (entry.weight ?? 0), 0);
const scheduleDate = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai", month: "numeric", day: "numeric",
});

function drawSchedule() {
  const limited = el("schedule-limited");
  const regular = el("schedule-regular");
  const profession = el("schedule-profession");
  limited.replaceChildren();
  regular.replaceChildren();
  profession.replaceChildren();
  el("schedule-profession-group").hidden = !schedulePools.some((pool) => pool.profession);
  el("pool-schedule-groups").hidden = !schedulePools.length;
  el("pool-schedule-actions").hidden = !schedulePools.length;
  for (const pool of schedulePools) {
    const row = node("li");
    const label = node("div", "", "row-label");
    label.append(node("strong", pool.name), node("small", pool.id));
    const desiredMode = pendingResourceScope("pool-schedules") ? resourceDraft.schedule[pool.id] ?? "default" : pool.mode;
    const details = [pool.active ? "开放中" : "未开放", ...pool.limited];
    if (desiredMode !== pool.mode) details.push("当前设定：" + scheduleModeLabels[pool.mode]);
    label.append(node("div", details.join(" · "), "hint"));
    if (!pool.profession) {
      const original = [pool.originalStart, pool.originalEnd].map((time) => scheduleDate.format(time * 1000));
      label.append(node("div", "原档期 " + original.join(" – "), "hint"));
    }
    const mode = node("select");
    mode.setAttribute("aria-label", pool.id + " 的开放档期");
    mode.replaceChildren(
      new Option(pool.profession ? "默认关闭" : "跟随原档期", "default"),
      new Option("手动开启", "open"),
      new Option("手动关闭", "closed")
    );
    mode.value = desiredMode;
    mode.addEventListener("change", () => saveSchedule(mode.value, pool.id));
    row.append(label, mode);
    (pool.profession ? profession : pool.limited.length ? limited : regular).append(row);
  }
  updateScheduleControls();
}

function updateScheduleControls() {
  const disabled = savingSchedule || resourceRebuilding();
  el("open-all-pools").disabled = disabled;
  el("restore-all-pools").disabled = disabled;
  for (const control of el("pool-schedule-groups").querySelectorAll("select")) {
    control.disabled = disabled;
  }
}

function updateScheduledOptions() {
  const availability = new Map(schedulePools.map((pool) => [pool.id, pool.active]));
  const [live, others] = poolSelect.querySelectorAll("optgroup");
  const selection = poolSelect.value;
  for (const option of Array.from(poolSelect.options)) {
    if (!availability.has(option.value)) continue;
    const active = availability.get(option.value);
    option.dataset.active = String(active);
    const group = active ? live : others;
    if (option.parentElement !== group) group.append(option);
  }
  poolSelect.value = selection;
  if (chosenPool && availability.has(chosenPool.id)) {
    chosenPool.active = availability.get(chosenPool.id);
    updatePoolNote();
  }
}

async function loadSchedule() {
  if (savingSchedule) return;
  const attempt = ++scheduleRequest;
  try {
    const [{ pools }] = await Promise.all([api("pool-schedules"), readResourceDraft()]);
    if (attempt !== scheduleRequest) return;
    schedulePools = pools;
    updateScheduledOptions();
    drawSchedule();
    note("schedule-status", pools.length ? "" : "当前服务端资源配置不支持调整寻访档期。");
  } catch (error) {
    if (attempt === scheduleRequest) note("schedule-status", error.message, true);
  }
}

async function saveSchedule(mode, poolId) {
  if (savingSchedule || resourceRebuilding()) return;
  ++scheduleRequest;
  savingSchedule = true;
  updateScheduleControls();
  note("schedule-status", "正在保存卡池档期…");
  try {
    const staged = await saveResourceDraft("pool-schedules", poolId ? { mode, poolId } : { mode });
    if (!staged) {
      const path = poolId ? "pool-schedules/" + encodeURIComponent(poolId) : "pool-schedules";
      const { pools } = await api(path, "PUT", { mode });
      schedulePools = pools;
      updateScheduledOptions();
    }
    note("schedule-status", staged ? "已保存。" : "档期已发布，请重启游戏同步。");
  } catch (error) {
    note("schedule-status", error.message, true);
  } finally {
    savingSchedule = false;
    drawSchedule();
  }
}

el("open-all-pools").addEventListener("click", () => saveSchedule("open"));
el("restore-all-pools").addEventListener("click", () => saveSchedule("default"));

function updatePoolNote() {
  note("pool-note", [chosenPool.active ? "开放中" : "当前未开放",
    chosenPool.customized ? "使用自定义配置" : "使用默认配置"].join(" · "));
}

function updatePoolTotal() {
  const total = poolTotal();
  const valid = total === 10000 && poolRows.every((entry) => entry.weight > 0);
  el("pool-total").textContent = "合计 " + (total / 100).toFixed(2) + "%";
  el("pool-total").dataset.state = valid ? "ok" : (poolRows.length ? "error" : "");
  el("save-pool").disabled = savingPool || !chosenPool || !valid;
  el("reset-pool").disabled = savingPool || !chosenPool?.customized;
  el("add-operator").disabled = savingPool || !chosenPool;
}

function drawPool() {
  const list = el("pool-rows");
  list.replaceChildren();
  for (const [index, entry] of poolRows.entries()) {
    const row = node("li");
    const control = node("input", "", "row-control");
    control.type = "number";
    control.min = "0.01";
    control.max = "100";
    control.step = "0.01";
    control.value = entry.weight === null ? "" : (entry.weight / 100).toFixed(2);
    control.setAttribute("aria-label", (entry.name || entry.id) + " 的概率百分比");
    control.addEventListener("input", () => {
      const match = /^(\d{1,3})(?:\.(\d{1,2}))?$/.exec(control.value);
      entry.weight = match ? Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0")) : null;
      updatePoolTotal();
    });
    row.append(rowTitle(itemLabel(entry)), control, node("span", "%"),
      removeButton(entry.name || entry.id, () => {
        poolRows.splice(index, 1);
        drawPool();
      }));
    list.append(row);
  }
  updatePoolTotal();
}

async function selectPool() {
  const attempt = ++poolSelection;
  const option = poolSelect.selectedOptions[0];
  chosenPool = null;
  poolRows = [];
  drawPool();
  note("pool-status");
  note("pool-note", option.value ? "正在读取卡池…" : "");
  if (!option.value) return;
  try {
    const state = await api("pools/" + encodeURIComponent(option.value));
    if (attempt !== poolSelection) return;
    chosenPool = { id: option.value, active: option.dataset.active === "true", customized: state.rows !== null };
    poolRows = (state.rows || []).map((row) => ({ ...row, name: state.names[row.id] }));
    updatePoolNote();
    drawPool();
  } catch (error) {
    if (attempt === poolSelection) note("pool-note", error.message, true);
  }
}

async function loadPools() {
  if (poolReady) return;
  try {
    const { pools } = await api("pools");
    const live = node("optgroup");
    live.label = "开放中";
    const others = node("optgroup");
    others.label = "其他档期";
    for (const pool of pools) {
      const option = new Option(itemLabel(pool), pool.id);
      option.dataset.active = String(pool.active);
      (pool.active ? live : others).append(option);
    }
    poolSelect.replaceChildren(new Option("请选择卡池", ""), live, others);
    updateScheduledOptions();
    if (live.children.length) {
      poolSelect.value = live.children[0].value;
      selectPool();
    }
    poolReady = true;
  } catch (error) {
    note("pool-note", error.message, true);
  }
}

poolSelect.addEventListener("change", selectPool);
el("add-operator").addEventListener("click", () => {
  const chosen = operators.chosen();
  if (!chosen) {
    note("pool-status", "请先选择干员。", true);
    return;
  }
  if (poolRows.some((entry) => entry.id === chosen.id)) {
    note("pool-status", "该干员已在卡池中。", true);
    return;
  }
  poolRows.push({ ...chosen, weight: Math.max(0, 10000 - poolTotal()) });
  note("pool-status");
  drawPool();
});

async function submitPool(method, rows) {
  if (!chosenPool || savingPool) return;
  savingPool = poolSelect.disabled = true;
  updatePoolTotal();
  note("pool-status", "正在保存…");
  try {
    await api("pools/" + encodeURIComponent(chosenPool.id), method, rows);
    await selectPool();
    if (!savingSchedule) await loadSchedule();
    note("pool-status", method === "PUT" ? "自定义卡池已保存。" : "已恢复默认卡池。");
  } catch (error) {
    note("pool-status", error.message, true);
  } finally {
    savingPool = poolSelect.disabled = false;
    updatePoolTotal();
  }
}

el("pool-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!el("save-pool").disabled) {
    submitPool("PUT", { rows: poolRows.map(({ id, weight }) => ({ id, weight })) });
  }
});
el("reset-pool").addEventListener("click", async () => {
  if (window.confirm("恢复这个卡池的默认配置？")) await submitPool("DELETE");
});

const drawTime = new Intl.DateTimeFormat("zh-CN", { dateStyle: "short", timeStyle: "medium" });
const drawRate = new Intl.NumberFormat("zh-CN", { style: "percent", maximumFractionDigits: 1 });

function renderDrawTotals(title, { pullCount, rarities, sixStarRate }) {
  const card = node("div", "", "draw-total");
  card.append(node("strong", title), node("p", pullCount + " 抽", "total"));
  if (pullCount) {
    const stars = ["6", "5", "4", "3", "2", "1", "unknown"]
      .filter((star) => Number(star) >= 3 || rarities[star])
      .map((star) => (star === "unknown" ? "未知" : star + "★") + " " + (rarities[star] || 0));
    card.append(
      node("div", stars.join(" · "), "hint"),
      node("small", "六星占比 " + drawRate.format(sixStarRate)),
    );
  }
  return card;
}

function drawSummary(tag, name, noteText, countText, className) {
  const line = node(tag, "", className);
  const label = node("span", "", "draw-label");
  label.append(node("strong", name), node("small", noteText));
  line.append(label, node("span", countText, "draw-count"));
  return line;
}

function renderDrawSegment({ otherPulls, sixStar, partial, pullCount, createdAt }) {
  const summary = drawSummary(
    otherPulls.length ? "summary" : "div",
    sixStar ? "6★ " + sixStar.name : "本段尚未出六星",
    drawTime.format(createdAt * 1000),
    (partial ? "至少 " : "") + pullCount + " 抽",
    "draw-line",
  );
  const segment = node(otherPulls.length ? "details" : "div", "", "draw-segment");
  if (sixStar) segment.classList.add("draw-six-star");
  segment.append(summary);
  if (otherPulls.length) {
    const pulls = node("ol", "", "draw-pulls");
    for (const { name, rarity, createdAt } of otherPulls) {
      const row = node("li");
      const label = node("span", name, "draw-operator");
      label.append(node("span", rarity ? rarity + "★" : "星级未知", "draw-rarity"));
      row.append(label, node("small", drawTime.format(createdAt * 1000)));
      pulls.append(row);
    }
    segment.append(pulls);
  }
  return segment;
}

async function loadGachaHistory() {
  const attempt = ++gachaHistoryRequest;
  const target = gachaHistoryPlayer.value;
  const list = el("gacha-history-rows");
  const overview = el("gacha-history-totals");
  el("refresh-gacha-history").disabled = !target;
  overview.replaceChildren();
  list.replaceChildren();
  note("gacha-history-status", target ? "正在读取…" : "选择玩家后查看。");
  if (!target) return;
  try {
    const { pools, totals, limit, atLimit } = await api(
      "players/" + encodeURIComponent(target) + "/gacha-history?grouped=true",
    );
    if (attempt !== gachaHistoryRequest) return;
    note("gacha-history-status", pools.length
      ? "按单个卡池的已保存记录计数。" +
        (atLimit ? "已达 " + limit + " 批保留上限，各池最早一段可能还有更早的抽数。" : "")
      : "暂无抽卡记录。");
    if (pools.length) {
      overview.append(
        renderDrawTotals("全部寻访", totals.all),
        renderDrawTotals("标准寻访（Common）", totals.standard),
      );
    }
    for (const { poolId, poolName, segments, pullCount, sixStarCount } of pools) {
      const pool = node("details", "", "draw-pool");
      pool.open = !list.childElementCount;
      pool.append(drawSummary(
        "summary", poolName, poolName === poolId ? "" : poolId,
        pullCount + " 抽 · " + sixStarCount + " 个六星", "draw-line",
      ));
      const rows = node("div", "", "draw-segments");
      rows.append(...segments.map(renderDrawSegment));
      pool.append(rows);
      list.append(pool);
    }
  } catch (error) {
    if (attempt === gachaHistoryRequest) note("gacha-history-status", error.message, true);
  }
}

gachaHistoryPlayer.addEventListener("change", loadGachaHistory);
el("refresh-gacha-history").addEventListener("click", loadGachaHistory);

function renderStageDropCalibration() {
  stageDropCacheRefresh.disabled = stageDropCacheBusy || !stageDropCalibration?.canRefresh;
  if (!stageDropCalibration) {
    note("stage-drop-cache-info", "未能读取缓存状态。");
    return;
  }
  const { source, updatedAt } = stageDropCalibration;
  const label = source === "user" ? "用户缓存" : "内置缓存";
  const time = updatedAt ? new Date(updatedAt).toLocaleString("zh-CN", { timeZoneName: "short" }) : "无时间戳";
  note("stage-drop-cache-info", label + " · " + time);
}

async function refreshStageDropCache() {
  if (stageDropCacheBusy || !stageDropCalibration?.canRefresh) return;
  stageDropCacheBusy = true;
  stageDropCacheRequest++;
  renderStageDropCalibration();
  note("stage-drop-cache-status", "正在更新…");
  try {
    stageDropCalibration = await api("stage-drops/refresh", "POST");
    note("stage-drop-cache-status", "更新完成。");
  } catch (error) {
    note("stage-drop-cache-status", error.message, true);
  } finally {
    stageDropCacheBusy = false;
    renderStageDropCalibration();
  }
}

async function updateStageDrops(multiplier) {
  if (stageDropsBusy) return;
  stageDropsBusy = true;
  const saving = multiplier !== undefined;
  const cacheRequest = stageDropCacheBusy ? null : stageDropCacheRequest;
  for (const control of stageDropForm.elements) control.disabled = true;
  note("stage-drop-status", saving ? "保存中…" : "读取中…");
  try {
    const settings = saving
      ? await api("stage-drops", "PUT", { multiplier })
      : await api("stage-drops");
    stageDropMultiplier.value = settings.multiplier;
    stageDropsReady = true;
    if (!saving && cacheRequest === stageDropCacheRequest) {
      stageDropCalibration = settings.calibration;
      renderStageDropCalibration();
    }
    note("stage-drop-status", saving ? "已保存，下次结算生效。" : "");
  } catch (error) {
    note("stage-drop-status", error.message, true);
    if (!saving && !stageDropCalibration) renderStageDropCalibration();
  } finally {
    stageDropsBusy = false;
    for (const control of stageDropForm.elements) control.disabled = !stageDropsReady;
  }
}

stageDropForm.addEventListener("submit", (event) => {
  event.preventDefault();
  updateStageDrops(stageDropMultiplier.valueAsNumber);
});
el("reset-stage-drops").addEventListener("click", () => updateStageDrops(1));
stageDropCacheRefresh.addEventListener("click", refreshStageDropCache);

async function updateTrustSettings(multiplier) {
  if (trustBusy) return;
  trustBusy = true;
  const saving = multiplier !== undefined;
  for (const control of trustForm.elements) control.disabled = true;
  note("trust-status", saving ? "保存中…" : "读取中…");
  try {
    const settings = saving
      ? await api("trust", "PUT", { multiplier })
      : await api("trust");
    trustMultiplier.value = settings.multiplier;
    trustReady = true;
    note("trust-status", saving ? "已保存，下次战斗结算或基建领取生效。" : "");
  } catch (error) {
    note("trust-status", error.message, true);
  } finally {
    trustBusy = false;
    for (const control of trustForm.elements) control.disabled = !trustReady;
  }
}

trustForm.addEventListener("submit", (event) => {
  event.preventDefault();
  updateTrustSettings(trustMultiplier.valueAsNumber);
});
el("reset-trust").addEventListener("click", () => updateTrustSettings(1));

function renderExploreRules(settings) {
  exploreRulesDefault = settings.default;
  const list = el("explore-rules-list");
  list.replaceChildren();
  for (const set of settings.sets) {
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "explore-rule";
    radio.value = set.id;
    radio.checked = set.id === settings.active;
    radio.dataset.unavailable = String(!set.available);
    const row = node("label", "", "assist-toggle");
    row.append(radio, node("span", set.name + (set.id === settings.default ? " · 默认" : "")));
    if (!set.available) row.append(node("span", "（不可用：" + set.reason + "）", "assist-bad"));
    list.append(row, node("p", set.hint, "hint"));
  }
}

async function updateExploreRules(setId) {
  if (exploreRulesBusy) return;
  exploreRulesBusy = true;
  const saving = setId !== undefined;
  for (const control of exploreRulesForm.elements) control.disabled = true;
  note("explore-rules-status", saving ? "保存中…" : "读取中…");
  try {
    const settings = saving
      ? await api("explore-rules", "PUT", { set: setId })
      : await api("explore-rules");
    renderExploreRules(settings);
    exploreRulesReady = true;
    note("explore-rules-status", saving ? "已保存，从下一局开始生效。" : "");
  } catch (error) {
    note("explore-rules-status", error.message, true);
  } finally {
    exploreRulesBusy = false;
    for (const control of exploreRulesForm.elements) {
      control.disabled = !exploreRulesReady || control.dataset.unavailable === "true";
    }
    el("reset-explore-rules").disabled = !exploreRulesReady || !exploreRulesDefault;
  }
}

exploreRulesForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const chosen = exploreRulesForm.querySelector('input[name="explore-rule"]:checked');
  if (chosen) updateExploreRules(chosen.value);
  else note("explore-rules-status", "请先选择一套规则。", true);
});
el("reset-explore-rules").addEventListener("click", () => updateExploreRules(exploreRulesDefault));

async function updateBaseEfficiency(multiplier) {
  if (baseEfficiencyBusy) return;
  baseEfficiencyBusy = true;
  const saving = multiplier !== undefined;
  for (const control of baseEfficiencyForm.elements) control.disabled = true;
  note("base-efficiency-status", saving ? "保存中…" : "读取中…");
  try {
    const settings = saving
      ? await api("base-efficiency", "PUT", { multiplier })
      : await api("base-efficiency");
    baseEfficiencyMultiplier.value = settings.multiplier;
    baseEfficiencyReady = true;
    note("base-efficiency-status", saving ? "已保存，下次同步基建时更新进度和倒计时。" : "");
  } catch (error) {
    note("base-efficiency-status", error.message, true);
  } finally {
    baseEfficiencyBusy = false;
    for (const control of baseEfficiencyForm.elements) control.disabled = !baseEfficiencyReady;
  }
}

baseEfficiencyForm.addEventListener("submit", (event) => {
  event.preventDefault();
  updateBaseEfficiency(baseEfficiencyMultiplier.valueAsNumber);
});
el("reset-base-efficiency").addEventListener("click", () => updateBaseEfficiency(1));

async function updateRecruitSettings(enabled) {
  if (recruitSettingsBusy) return;
  recruitSettingsBusy = true;
  recruitSwitch.disabled = true;
  const saving = enabled !== undefined;
  note("recruit-settings-status", saving ? "保存中…" : "读取中…");
  try {
    const settings = saving
      ? await api("recruit-settings", "PUT", { enabled })
      : await api("recruit-settings");
    recruitEnabled = settings.enabled;
    note("recruit-settings-status", saving ? "已保存。" : "");
  } catch (error) {
    note("recruit-settings-status", error.message, true);
  } finally {
    recruitSettingsBusy = false;
    recruitSwitch.checked = recruitEnabled ?? false;
    recruitSwitch.disabled = recruitEnabled === null;
  }
}

recruitSwitch.addEventListener("change", () => updateRecruitSettings(recruitSwitch.checked));

function updateWeeklySupplyControls() {
  weeklySupplySwitch.disabled = Boolean(weeklySupplyRequest) || resourceRebuilding() || !weeklySupplySettings
    || (!resourceDraft && Boolean(weeklySupplySettings.unavailableReason) && !weeklySupplySettings.enabled);
}

async function updateWeeklySupply(enabled, refresh = false) {
  const saving = enabled !== undefined;
  if (weeklySupplyRequest && (!refresh || saving || weeklySupplyRequest.saving)) return;
  if (saving && resourceRebuilding()) return;
  const request = { saving };
  weeklySupplyRequest = request;
  updateWeeklySupplyControls();
  note("weekly-supply-status", saving ? "保存中…" : "读取中…");
  try {
    if (saving) {
      const staged = await saveResourceDraft("weekly-supply", { enabled });
      if (!staged) weeklySupplySettings = await api("weekly-supply", "PUT", { enabled });
      note("weekly-supply-status", staged ? "已保存。" : "已保存，请重新启动游戏。");
      return;
    }
    const [settings] = await Promise.all([api("weekly-supply"), readResourceDraft()]);
    if (weeklySupplyRequest !== request) return;
    weeklySupplySettings = settings;
    const reason = weeklySupplySettings.unavailableReason;
    if (reason) note("weekly-supply-status", reason, true);
    else if (weeklySupplySettings.enabled && !weeklySupplySettings.active) {
      note("weekly-supply-status", "资源未就绪，请重新开启全周开放。", true);
    } else note("weekly-supply-status");
  } catch (error) {
    if (weeklySupplyRequest === request) note("weekly-supply-status", error.message, true);
  } finally {
    if (weeklySupplyRequest === request) {
      weeklySupplyRequest = null;
      weeklySupplySwitch.checked = pendingResourceScope("weekly-supply")
        ? resourceDraft.weeklySupply : weeklySupplySettings?.enabled ?? false;
      updateWeeklySupplyControls();
      drawResourceDraftNotes();
    }
  }
}

weeklySupplySwitch.addEventListener("change", () => updateWeeklySupply(weeklySupplySwitch.checked));

function chinaTimeInput(timestamp) {
  if (timestamp == null) return "";
  const date = new Date((timestamp + 8 * 3600) * 1000);
  return Number.isFinite(date.getTime()) ? date.toISOString().slice(0, 19) : "";
}

function sideStoryActivityInfo(id) {
  return sideStoryReopenSettings?.activities.find((activity) => activity.id === id);
}

function sideStoryBattleEndTime() {
  return Date.parse(`${sideStoryBattleEnd.value}+08:00`) / 1000;
}

function renderSideStoryReopenControls() {
  const activity = sideStoryActivityInfo(sideStoryActivity.value);
  const disabled = Boolean(sideStoryReopenRequest) || resourceRebuilding() || !sideStoryReopenSettings;
  const bundledEnd = activity?.bundledBattleEndTime;
  sideStoryActivity.disabled = disabled;
  sideStoryBattleEnd.disabled = disabled || !activity;
  if (bundledEnd != null && !sideStoryBattleEnd.value) sideStoryBattleEnd.value = chinaTimeInput(bundledEnd);
  sideStoryReopenForm.querySelector('button[type="submit"]').disabled = disabled;
  const selectedActivity = pendingResourceScope("side-story-reopen")
    ? resourceDraft.sideStoryReopen?.activityId : sideStoryReopenSettings?.configuredActivityId;
  sideStoryReopenReset.disabled = disabled || !selectedActivity;
  el("side-story-reopen-window").hidden = !activity;
  el("side-story-history-hint").hidden = !activity || activity.id === "act56side";
  const minEnd = activity ? activity.originalBattleEndTime + 1 : null;
  sideStoryBattleEnd.min = chinaTimeInput(minEnd);
  const requestedEnd = sideStoryBattleEndTime();
  const rewardEnd = activity && Number.isSafeInteger(requestedEnd) && requestedEnd >= minEnd
    ? chinaTimeInput(requestedEnd + activity.rewardDuration).replace("T", " ") : "";
  note("side-story-reward-end", rewardEnd ? `领奖与兑换至 ${rewardEnd}（UTC+8）` : "领奖期沿用该活动原有长度。");
}

function drawSideStorySettings() {
  const { activities, configuredActivityId, activeActivityId, configuredBattleEndTime, resVersion } = sideStoryReopenSettings;
  sideStoryActivity.replaceChildren(
    new Option("默认当前官方活动", ""),
    ...activities.map((activity) => new Option(activity.name, activity.id)),
  );
  const staged = pendingResourceScope("side-story-reopen");
  sideStoryActivity.value = (staged ? resourceDraft.sideStoryReopen?.activityId : configuredActivityId) ?? "";
  sideStoryBattleEnd.value = chinaTimeInput(staged ? resourceDraft.sideStoryReopen?.battleEndTime : configuredBattleEndTime);
  const activeName = sideStoryActivityInfo(activeActivityId)?.name ?? "默认当前官方活动";
  const end = activeActivityId && chinaTimeInput(configuredBattleEndTime).replace("T", " ");
  note("side-story-active", "当前生效：" + activeName + (end ? " · " + end + "（UTC+8）" : "")
    + (resVersion ? " · 资源版本 " + resVersion : ""));
  drawResourceDraftNotes();
}

async function updateSideStoryReopen(draft, refresh = false) {
  const saving = draft !== undefined;
  if (sideStoryReopenRequest && (!refresh || saving || sideStoryReopenRequest.saving)) return;
  if (saving && resourceRebuilding()) return;
  const request = { saving };
  sideStoryReopenRequest = request;
  renderSideStoryReopenControls();
  note("side-story-reopen-status", saving ? "保存中…" : "读取中…");
  try {
    if (saving) {
      const staged = await saveResourceDraft("side-story-reopen", draft);
      if (!staged) sideStoryReopenSettings = await api("side-story-reopen", "PUT", draft);
      const reason = staged ? "" : sideStoryReopenSettings.unavailableReason;
      note("side-story-reopen-status", reason || (staged ? "已保存。" : "已应用，请完全退出并重新打开游戏。"), Boolean(reason));
    } else {
      const [settings] = await Promise.all([api("side-story-reopen"), readResourceDraft()]);
      if (sideStoryReopenRequest !== request) return;
      sideStoryReopenSettings = settings;
      const reason = sideStoryReopenSettings.unavailableReason;
      note("side-story-reopen-status", reason, Boolean(reason));
    }
    drawSideStorySettings();
  } catch (error) {
    if (sideStoryReopenRequest === request) {
      if (saving && sideStoryReopenSettings) drawSideStorySettings();
      note("side-story-reopen-status", error.message, true);
    }
  } finally {
    if (sideStoryReopenRequest === request) {
      sideStoryReopenRequest = null;
      renderSideStoryReopenControls();
    }
  }
}

sideStoryActivity.addEventListener("change", () => {
  const activity = sideStoryActivityInfo(sideStoryActivity.value);
  if (activity?.bundledBattleEndTime != null) sideStoryBattleEnd.value = chinaTimeInput(activity.bundledBattleEndTime);
  renderSideStoryReopenControls();
});
sideStoryBattleEnd.addEventListener("input", renderSideStoryReopenControls);
sideStoryReopenForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const activityId = sideStoryActivity.value || null;
  const battleEndTime = activityId ? sideStoryBattleEndTime() : null;
  if (!activityId || Number.isSafeInteger(battleEndTime)) updateSideStoryReopen({ activityId, battleEndTime });
});
sideStoryReopenReset.addEventListener("click", () => updateSideStoryReopen({ activityId: null }));

function assistToggle(key, label) {
  const box = document.createElement("input");
  box.type = "checkbox";
  box.dataset.assistKey = key;
  box.disabled = true;
  const bad = node("span", "安装失败", "assist-bad");
  bad.hidden = true;
  const row = node("label", "", "assist-toggle");
  row.append(box, node("span", label), bad);
  return row;
}

for (const [index, group] of assistGroups.entries()) {
  if (!group) continue;
  const card = node("div", "", "card identity-card assist-card");
  card.append(node("h3", group[0]), node("p", group[1], "hint"));
  for (const [key, label, groupIndex] of assistFeatures) {
    if (groupIndex === index) card.append(assistToggle(key, label));
  }
  el("assist-groups").append(card);
}

function renderAssist() {
  const { state, client } = assistView;
  const status = client?.status ?? {};
  const bad = new Set((status.bad ?? "").split(",").filter(Boolean));
  for (const [key] of assistFeatures) {
    const box = document.querySelector('#assist [data-assist-key="' + key + '"]');
    if (!assistPending.has(key)) box.checked = state[key];
    box.disabled = assistPending.has(key);
    const marker = box.parentElement.querySelector(".assist-bad");
    if (marker) marker.hidden = !bad.has(key);
  }
  if (!assistPending.has("win_delay_s") && document.activeElement !== assistDelay) {
    assistDelay.value = state.win_delay_s;
  }
  assistDelay.disabled = assistPending.has("win_delay_s");

  let text = "离线";
  if (client !== null && client.age_s <= 10) {
    const wins = Number.parseInt(status.wins, 10) || 0;
    const synced = status.rev === String(state.rev) ? "已生效" : "等待游戏同步…";
    text = "游戏脚本在线 · " + Math.floor(client.age_s) + " 秒前 · 已自动胜利 " + wins + " 次 · " + synced;
  }
  note("assist-status", text);
}

async function refreshAssist() {
  const attempt = ++assistRequest;
  try {
    const view = await api("assist");
    if (attempt !== assistRequest) return;
    assistView = view;
    renderAssist();
  } catch (error) {
    if (attempt === assistRequest) note("assist-status", error.message, true);
  }
}

async function saveAssist(key, value) {
  assistPending.add(key);
  assistRequest++;
  renderAssist();
  note("assist-message");
  try {
    assistView = await api("assist", "PUT", { [key]: value });
  } catch (error) {
    note("assist-message", error.message, true);
  } finally {
    assistPending.delete(key);
    if (key === "win_delay_s") assistDelay.value = assistView.state.win_delay_s;
    renderAssist();
  }
}

for (const box of document.querySelectorAll("#assist [data-assist-key]")) {
  box.addEventListener("change", () => saveAssist(box.dataset.assistKey, box.checked));
}

assistDelay.addEventListener("change", () => {
  const seconds = assistDelay.valueAsNumber;
  if (Number.isFinite(seconds) && seconds >= 0 && seconds <= 600) saveAssist("win_delay_s", seconds);
  else {
    note("assist-message", "延迟秒数需在 0 到 600 之间。", true);
    assistDelay.value = assistView.state.win_delay_s;
  }
});

async function revealAssistTab() {
  if (document.hidden) return;
  try {
    if ((await api("assist")).client === null) return;
    assistTab.hidden = false;
    clearInterval(assistRevealTimer);
  } catch (error) {
    console.warn("战斗辅助状态检查失败：" + error.message);
  }
}

setInterval(() => {
  if (!el("assist").hidden && !document.hidden) refreshAssist();
}, 2000);

for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => {
    for (const tab of document.querySelectorAll("nav button")) {
      if (tab === button) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
      el(tab.dataset.panel).hidden = tab !== button;
    }
    if (button.dataset.panel === "pools") {
      loadSchedule();
      updateRecruitSettings();
      if (!poolReady) {
        loadPools();
        operators.search();
      }
    }
    if (button.dataset.panel === "stage-drops") {
      updateStageDrops();
      updateWeeklySupply();
      updateSideStoryReopen();
    }
    if (button.dataset.panel === "base-efficiency") updateBaseEfficiency();
    if (button.dataset.panel === "trust") updateTrustSettings();
    if (button.dataset.panel === "explore-rules") updateExploreRules();
    if (button.dataset.panel === "assist") refreshAssist();
  });
}

async function showSessionNote() {
  try {
    const session = await api("session");
    if (session.kind !== "lan") return;
    const note = el("session-note");
    note.textContent = "局域网会话 · 有效期至 " + new Date(session.expiresAt * 1000).toLocaleString("zh-CN");
    note.hidden = false;
  } catch (error) {
    console.warn("会话状态读取失败：" + error.message);
  }
}

updateSend();
updatePoolTotal();
loadPlayers();
showSessionNote();
giftSearch.search();
revealAssistTab();
assistRevealTimer = setInterval(revealAssistTab, 10000);
restoreResourceRebuild();
