"use strict";
(() => {
  // index.ts
  var HOOK_NAME = "stage_cutoff_mask";
  var MARKER = "obs_stage_cutoff";
  var resident = globalThis.obcResident;
  var reported = /* @__PURE__ */ new Set();
  function report(hook, error) {
    if (reported.has(hook))
      return;
    reported.add(hook);
    resident?.log(`${HOOK_NAME}: ${hook} hook failed: ${error}`);
  }
  function refAt(owner, field) {
    const handle = owner.handle.add(field.offset).readPointer();
    return handle.isNull() ? null : new Il2Cpp.Object(handle);
  }
  function install() {
    const cs = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const ui = Il2Cpp.domain.assembly("UnityEngine.UI").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;
    const maskPlugin = cs.class("Torappu.UI.Squad.SquadCharSelectMaskPlugin");
    const render = maskPlugin.method("Render", 1);
    const maskContext = maskPlugin.field("m_context");
    const panelBlock = maskPlugin.field("_panelBlock");
    maskPlugin.field("_textForbid");
    const panelExclusiveInfo = maskPlugin.field("_panelExclusiveInfo");
    const squadHome = cs.class("Torappu.UI.Squad.SquadHomeState");
    const stateBean = squadHome.field("_stateBean");
    const externalRuneChecker = cs.class("Torappu.UI.Squad.SquadHomeStateBean").field("m_externalRuneChecker");
    const checker = cs.class("Torappu.UI.Squad.ExternalRuneChecker");
    const excludeRunes = checker.field("m_excludeRunes");
    checker.method("CheckIfCharValid", 1);
    const runeData = checker.nested("ExcludeRune").field("m_data");
    const blackboardField = cs.class("Torappu.RuneData").field("blackboard");
    const bb = cs.class("Torappu.Blackboard");
    bb.method("ContainsKey", 1);
    bb.method("GetFloatOrDefault", 3);
    const list = Il2Cpp.corlib.class("System.Collections.Generic.List`1");
    list.field("_version");
    list.field("_size");
    list.field("_items");
    const closedList = excludeRunes.type.class;
    const listItems = closedList.field("_items");
    const listSize = closedList.field("_size");
    const listVersion = closedList.field("_version");
    cs.class("Torappu.UI.CharacterCardViewModel").method("GetCharQuery", 0);
    cs.class("Torappu.CharQuery");
    ui.class("UnityEngine.UI.Text").method("set_text", 1);
    core.class("UnityEngine.GameObject").method("SetActive", 1);
    const assistPlugin = squadHome.nested("SquadAssistPlugin");
    const assistValid = assistPlugin.method("CheckIfCharValid", 2);
    const assistContext = assistPlugin.field("m_context");
    const lockedStyle = cs.class("Torappu.UI.Squad.SquadFriendListItem").nested("LockedStyle");
    lockedStyle.field("lockedText");
    lockedStyle.field("extraText");
    lockedStyle.field("textBkgColor");
    lockedStyle.field("iconColor");
    const runeStyle = cs.class("Torappu.UI.CommonSquadUtil").method("GenLockedStyle4CharRuneInvalid", 0);
    let cachedChecker = null;
    let cachedVersion = 0;
    let cachedMarked = false;
    function hasMarker(runes) {
      const items = refAt(runes, listItems);
      if (items === null)
        return false;
      const size = runes.handle.add(listSize.offset).readS32();
      const array = new Il2Cpp.Array(items.handle);
      const key = Il2Cpp.string(MARKER);
      for (let i = 0; i < size; i++) {
        const rune = array.get(i);
        if (rune.isNull())
          continue;
        const data = refAt(rune, runeData);
        const blackboard = data === null ? null : refAt(data, blackboardField);
        if (blackboard !== null && blackboard.method("ContainsKey", 1).invoke(key))
          return true;
      }
      return false;
    }
    function markedChecker(context) {
      if (context === null || !context.class.handle.equals(squadHome.handle))
        return null;
      const bean = refAt(context, stateBean);
      const found = bean === null ? null : refAt(bean, externalRuneChecker);
      const runes = found === null ? null : refAt(found, excludeRunes);
      if (found === null || runes === null)
        return null;
      const version = runes.handle.add(listVersion.offset).readS32();
      if (cachedChecker === null || !cachedChecker.equals(found.handle) || cachedVersion !== version) {
        cachedMarked = hasMarker(runes);
        cachedChecker = found.handle;
        cachedVersion = version;
      }
      return cachedMarked ? found : null;
    }
    function setActive(target, active) {
      target?.method("SetActive", 1).invoke(active);
    }
    render.implementation = function(cardModel) {
      const plugin = this;
      plugin.method("Render", 1).invoke(cardModel);
      try {
        const card = cardModel;
        const found = card.isNull() ? null : markedChecker(refAt(plugin, maskContext));
        if (found === null)
          return;
        const valid = found.method("CheckIfCharValid", 1).invoke(card.method("GetCharQuery", 0).invoke());
        setActive(refAt(plugin, panelBlock), !valid);
        if (!valid)
          setActive(refAt(plugin, panelExclusiveInfo), false);
      } catch (error) {
        report("mask", error);
      }
    };
    assistValid.implementation = function(charQuery, lockStyleConfig) {
      const plugin = this;
      const selectable = plugin.method("CheckIfCharValid", 2).invoke(charQuery, lockStyleConfig);
      if (!selectable)
        return selectable;
      try {
        const found = markedChecker(refAt(plugin, assistContext));
        if (found !== null && !found.method("CheckIfCharValid", 1).invoke(charQuery)) {
          lockStyleConfig.value = runeStyle.invoke();
          return false;
        }
      } catch (error) {
        report("support", error);
      }
      return selectable;
    };
  }
  if (resident === void 0 || resident === null) {
    console.log("stage_cutoff_mask: no resident API");
  } else {
    resident.addHook({ name: HOOK_NAME, install });
  }
})();
