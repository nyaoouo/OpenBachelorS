"use strict";
(() => {
  // index.ts
  var HOOK_NAME = "deep_sea_chests";
  var PERMANENT_GROUP = "permanent_sub_4_Stultifera_Navis";
  var COMPASS = "act17side_token_compass";
  var RERUN = "act17sre";
  var PLACES = {
    "1": [
      ["p1_6", 774.6, 121],
      ["p1_12", 1173, -193.8],
      ["p1_17", 1803.4, 54.1],
      ["p1_22", 2292.4, 97.1],
      ["p1_29", 3488.1, 36.3]
    ],
    "2": [["p2_17", 330.4, 35.9], ["p2_21", 1353.1, 79.2], ["p2_4", 1353.1, -165.7], ["p2_7", 1851.2, -175.8]],
    "3": [["p3_8", 1170.3, -55.4], ["p3_13", 2111.1, 105.1]],
    "4": [
      ["p4_4", 261, -28.3],
      ["p4_6", 452, -100.7],
      ["p4_8", 452, -220.8],
      ["p4_s_2", 787.2, -96.8],
      ["p4_s_3", 787.2, -217.1],
      ["p4_10", 847.6, 136.2],
      ["p4_s_4", 962.3, 210.9],
      ["p4_13", 1271, 123.5],
      ["p4_15", 1271, -10.9],
      ["p4_17", 1271, -144.6],
      ["p4_s_5", 1629.2, 145],
      ["p4_s_6", 1629.2, 11.7],
      ["p4_s_7", 1629.2, -122.5],
      ["p4_20", 1943.5, 183.8],
      ["p4_s_8", 1949.3, 15.4]
    ],
    "5": [
      ["p5_4", 355.2, 83.7],
      ["p5_5", 355.2, -51.8],
      ["p5_9", 795.3, 83.7],
      ["p5_10", 795.3, -52.6],
      ["p5_14", 1245, 83.7],
      ["p5_15", 1245, -52.6],
      ["p5_19", 1695.3, 83.7],
      ["p5_20", 1695.3, -51.8],
      ["p5_23", 2227.7, -108.2]
    ]
  };
  var resident = globalThis.obcResident;
  var reported = /* @__PURE__ */ new Set();
  function report(hook, error) {
    if (reported.has(hook))
      return;
    reported.add(hook);
    resident?.log(`${HOOK_NAME}: ${hook} hook failed: ${error}`);
  }
  function previewRewards(rewards) {
    const count = rewards.method("get_Count", 0).invoke();
    const itemAt = rewards.method("get_Item", 1);
    const visible = [];
    for (let i = 0; i < count; i++) {
      const item = itemAt.invoke(i);
      if (item.field("id").value.content !== COMPASS)
        visible.push(item);
    }
    if (visible.length === count)
      return rewards;
    const copy = rewards.class.new();
    const add = copy.method("Add", 1);
    for (const item of visible)
      add.invoke(item);
    return copy;
  }
  function install() {
    const cs = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;
    const model = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPModel");
    const initData = model.method("_InitData", 2);
    const zoneInit = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapModel").method("InitData", 2);
    const techInit = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPTechModel").method("InitModel", 3);
    const loadZoneMap = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapLoader").method("LoadZoneMap", 2);
    cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapView").field("_placeHolderList");
    cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPPlaceHolder").field("_placeId");
    const instantiate = core.class("UnityEngine.Object").method("Instantiate", 3).overload("UnityEngine.Object", "UnityEngine.Transform", "System.Boolean");
    core.class("UnityEngine.Object").method("set_name", 1);
    core.class("UnityEngine.Transform").method("get_parent", 0);
    core.class("UnityEngine.RectTransform").method("get_anchoredPosition", 0);
    core.class("UnityEngine.RectTransform").method("set_anchoredPosition", 1);
    const placeIds = /* @__PURE__ */ new Map();
    function placeIdString(id) {
      let held = placeIds.get(id);
      if (held === void 0) {
        held = Il2Cpp.string(id);
        new Il2Cpp.Object(held.handle).ref(false);
        placeIds.set(id, held);
      }
      return held;
    }
    function addHolders(view) {
      const holders = view.field("_placeHolderList").value;
      const present = /* @__PURE__ */ new Set();
      const empty = [];
      let template = null;
      for (let i = 0; i < holders.length; i++) {
        const holder = holders.get(i);
        if (holder.isNull()) {
          empty.push(i);
          continue;
        }
        const id = holder.field("_placeId").value;
        if (id.isNull())
          continue;
        present.add(id.content);
        template ??= holder;
      }
      const zone = present.values().next().value?.match(/^p(\d+)_/)?.[1];
      if (template === null || zone === void 0)
        return;
      const parent = template.method("get_transform").invoke().method("get_parent").invoke();
      for (const [id, x, y] of PLACES[zone] ?? []) {
        if (present.has(id) || empty.length === 0)
          continue;
        const clone = instantiate.invoke(template, parent, false);
        clone.method("set_name", 1).invoke(Il2Cpp.string(`obs_holder_${id}`));
        clone.field("_placeId").value = placeIdString(id);
        const transform = clone.method("get_transform").invoke();
        const position = transform.method("get_anchoredPosition").invoke();
        position.field("x").value = x;
        position.field("y").value = y;
        transform.method("set_anchoredPosition", 1).invoke(position);
        holders.set(empty.shift(), clone);
      }
    }
    let permanent = false;
    initData.implementation = function(isRetro, actData) {
      const self = this;
      const before = permanent;
      permanent = !!isRetro;
      try {
        self.method("_InitData", 2).invoke(false, actData);
      } finally {
        permanent = before;
      }
    };
    zoneInit.implementation = function(isRetro, zoneData) {
      this.method("InitData", 2).invoke(permanent ? true : isRetro, zoneData);
    };
    techInit.implementation = function(isRetro, groupId, unlockEventId) {
      this.method("InitModel", 3).invoke(permanent ? true : isRetro, groupId, unlockEventId);
    };
    loadZoneMap.implementation = function(assetPath, parent) {
      const view = this.method("LoadZoneMap", 2).invoke(assetPath, parent);
      try {
        if (!view.isNull())
          addHolders(view);
      } catch (error) {
        report("places", error);
      }
      return view;
    };
    try {
      const activityId = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPCoinView").method("get_activityId", 0);
      activityId.implementation = function() {
        const id = this.method("get_activityId", 0).invoke();
        return id.content ? id : Il2Cpp.string(RERUN);
      };
    } catch (error) {
      report("compasses", error);
    }
    try {
      const detail = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPNodeDetailView");
      const setData = detail.nested("MissionRewardListAdapter").method("SetData", 5);
      setData.implementation = function(actId, rewards, scale, claimed, color) {
        try {
          if (actId.content === PERMANENT_GROUP) {
            rewards = previewRewards(rewards);
          }
        } catch (error) {
          report("rewards", error);
        }
        this.method("SetData", 5).invoke(actId, rewards, scale, claimed, color);
      };
    } catch (error) {
      report("preview", error);
    }
  }
  if (resident === void 0 || resident === null) {
    console.log(`${HOOK_NAME}: no resident API`);
  } else {
    resident.addHook({ name: HOOK_NAME, install });
  }
})();
