"use strict";
(() => {
  // index.ts
  var HOOK_NAME = "siracusa_opera_entry";
  var ENTRY_NAME = "obs_opera_entry";
  var PAGE_NAME = "siracusa_map_opera_page";
  var LABEL = "\u827A\u672F\n\u8BC4\u8BBA";
  var SHIFT_X = -112;
  var resident = globalThis.obcResident;
  var reported = /* @__PURE__ */ new Set();
  function report(hook, error) {
    if (reported.has(hook))
      return;
    reported.add(hook);
    resident?.log(`${HOOK_NAME}: ${hook} hook failed: ${error}`);
  }
  function install() {
    const cs = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;
    const ui = Il2Cpp.domain.assembly("UnityEngine.UI").image;
    const navigation = cs.class("Torappu.UI.SiracusaMap.SiracusaMapNavigationView");
    const initIfNot = navigation.method("_InitIfNot", 0);
    navigation.method("get_closure", 0);
    navigation.field("m_isInited");
    navigation.field("_entryCharCardBtn");
    const controller = cs.class("Torappu.UI.SiracusaMap.SiracusaMapController");
    controller.method("get_isRetro", 0);
    controller.method("get_groupId", 0);
    controller.field("_coinView");
    cs.class("Torappu.UI.SiracusaMap.SiracusaMapCoinView").field("_coinCount");
    const click = cs.class("Torappu.UI.SiracusaMap.SiracusaMapNavigationCharButtonView").method("OnEntryClick", 0);
    const openPage = cs.class("Torappu.UI.UIPageController").method("OpenPage", 2).overload("System.String", "Torappu.UI.UIPageOption");
    const pageOption = cs.class("Torappu.UI.UIPageOption");
    pageOption.field("args");
    const pageParam = cs.class("Torappu.UI.SiracusaMap.SiracusaMapOperaPage").nested("Param");
    pageParam.field("groupId");
    const instantiate = core.class("UnityEngine.Object").method("Instantiate", 3).overload("UnityEngine.Object", "UnityEngine.Transform", "System.Boolean");
    core.class("UnityEngine.Object").method("get_name", 0);
    core.class("UnityEngine.Object").method("set_name", 1);
    core.class("UnityEngine.GameObject").method("SetActive", 1);
    core.class("UnityEngine.Transform").method("Find", 1);
    core.class("UnityEngine.Transform").method("get_parent", 0);
    const rect = core.class("UnityEngine.RectTransform");
    for (const name of ["set_anchorMin", "set_anchorMax", "set_pivot", "set_anchoredPosition", "set_sizeDelta"]) {
      rect.method(name, 1);
    }
    const text = ui.class("UnityEngine.UI.Text");
    for (const name of ["set_text", "set_alignment", "set_fontSize", "set_horizontalOverflow", "set_verticalOverflow"]) {
      text.method(name, 1);
    }
    ui.class("UnityEngine.UI.Graphic").method("set_raycastTarget", 1);
    let groupId = "";
    function call(target, name) {
      return target.method(name, 0).invoke();
    }
    function addButton(view) {
      const owner = call(view, "get_closure");
      if (owner.isNull() || !owner.method("get_isRetro", 0).invoke())
        return;
      groupId = owner.method("get_groupId", 0).invoke().content;
      const source = view.field("_entryCharCardBtn").value;
      const sourceRect = call(source, "get_transform");
      const clone = instantiate.invoke(source, call(sourceRect, "get_parent"), false);
      clone.method("set_name", 1).invoke(Il2Cpp.string(ENTRY_NAME));
      const cloneRect = call(clone, "get_transform");
      const position = sourceRect.method("get_anchoredPosition").invoke();
      position.field("x").value += SHIFT_X;
      cloneRect.method("set_anchoredPosition", 1).invoke(position);
      for (const child of ["img", "circle"]) {
        const found = cloneRect.method("Find", 1).invoke(Il2Cpp.string(child));
        if (!found.isNull())
          call(found, "get_gameObject").method("SetActive", 1).invoke(false);
      }
      const coin = owner.field("_coinView").value.field("_coinCount").value;
      const label = instantiate.invoke(coin, cloneRect, false);
      label.method("set_text", 1).invoke(Il2Cpp.string(LABEL));
      label.method("set_alignment", 1).invoke(4);
      label.method("set_fontSize", 1).invoke(17);
      label.method("set_horizontalOverflow", 1).invoke(1);
      label.method("set_verticalOverflow", 1).invoke(1);
      label.method("set_raycastTarget", 1).invoke(false);
      const labelRect = call(label, "get_transform");
      const vector = labelRect.method("get_anchoredPosition").invoke();
      function set(setter, x, y) {
        vector.field("x").value = x;
        vector.field("y").value = y;
        labelRect.method(setter, 1).invoke(vector);
      }
      set("set_anchorMin", 0.5, 0.5);
      set("set_anchorMax", 0.5, 0.5);
      set("set_pivot", 0.5, 0.5);
      set("set_anchoredPosition", 0.7, 4.3);
      set("set_sizeDelta", 60, 46);
      call(label, "get_gameObject").method("SetActive", 1).invoke(true);
    }
    function openOpera() {
      const option = pageOption.alloc();
      const param = pageParam.new();
      param.field("groupId").value = Il2Cpp.string(groupId);
      option.field("args").value = param;
      openPage.invoke(Il2Cpp.string(PAGE_NAME), option.unbox());
    }
    initIfNot.implementation = function() {
      const view = this;
      const built = view.field("m_isInited").value;
      view.method("_InitIfNot", 0).invoke();
      if (built)
        return;
      try {
        addButton(view);
      } catch (error) {
        report("button", error);
      }
    };
    click.implementation = function() {
      const button = this;
      try {
        if (call(button, "get_gameObject").method("get_name", 0).invoke().content === ENTRY_NAME) {
          openOpera();
          return;
        }
      } catch (error) {
        report("click", error);
      }
      button.method("OnEntryClick", 0).invoke();
    };
  }
  if (resident === void 0 || resident === null) {
    console.log(`${HOOK_NAME}: no resident API`);
  } else {
    resident.addHook({ name: HOOK_NAME, install });
  }
})();
