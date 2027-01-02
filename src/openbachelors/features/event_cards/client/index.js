"use strict";
(() => {
  // index.ts
  var resident = globalThis.obcResident;
  var installed = /* @__PURE__ */ new Set();
  var reported = /* @__PURE__ */ new Set();
  function report(hook, error) {
    if (reported.has(hook))
      return;
    reported.add(hook);
    resident?.log(`event_cards: ${hook} hook failed: ${error}`);
  }
  function gameClass(name) {
    return Il2Cpp.domain.assembly("Assembly-CSharp").image.class(`Torappu.${name}`);
  }
  function known(owner, name, result, ...parameters) {
    const method = owner.method(name, parameters.length);
    const found = [method.returnType.name, ...method.parameters.map((parameter) => parameter.type.name)].join();
    const expected = [result, ...parameters].join();
    if (found !== expected)
      throw new Error(`${name} is ${found}, not ${expected}`);
    return method;
  }
  function text(value) {
    const string = new Il2Cpp.String(value);
    return string.isNull() ? null : string.content;
  }
  function clock() {
    const now = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.DateTimeUtil").method("get_timeStampNow", 0);
    return (id, limit) => {
      const event = id === null ? void 0 : EVENT_CARDS.events[id];
      if (event === void 0)
        return null;
      const end = event[limit];
      return end === null || now.invoke().toNumber() < end ? event : null;
    };
  }
  function showCards() {
    const ours = clock();
    const check = known(gameClass("UI.Stage.MixStory.MixStoryUtil"), "CheckStorySetPresentedAndBlocked", "System.Void", "Torappu.StorylineStorySetData", "System.Boolean&", "System.Boolean&");
    check.parameters[0].type.class.field("relevantActivityId");
    Interceptor.attach(check.virtualAddress, {
      onEnter(args) {
        try {
          const id = text(new Il2Cpp.Object(args[0]).field("relevantActivityId").value);
          if (ours(id, "ownLimit") !== null)
            this.blocked = args[2];
        } catch (error) {
          report("cards", error);
        }
      },
      onLeave() {
        this.blocked?.writeU8(0);
      }
    });
  }
  function terminal() {
    const activePage = known(gameClass("UI.UIPageController"), "get_activePage", "Torappu.UI.UIPage");
    const stagePage = gameClass("UI.Stage.StagePage");
    known(gameClass("UI.StateEnginePage"), "get_stateEngine", "Torappu.UI.StateEngine");
    known(gameClass("UI.StateEngine"), "GetFrontState", "Torappu.UI.State");
    return () => {
      const page = activePage.invoke();
      if (page.isNull() || !page.class.handle.equals(stagePage.handle))
        return null;
      const engine = page.method("get_stateEngine", 0).invoke();
      return { page, state: engine.method("GetFrontState", 0).invoke() };
    };
  }
  var tapped = { overview: true, order: 0 };
  var nextOrder = 0;
  function overviewStatus(state) {
    return state.field("_view").value.field("status").value;
  }
  function openMiniStories() {
    const ours = clock();
    const select = known(gameClass("UI.Stage.MixStory.MixStoryZoneGroupViewModel"), "SelectBrief", "System.Boolean", "System.String");
    const playable = known(gameClass("UI.ActivityUtil"), "CheckIfActivityInPlayerData", "System.Boolean", "System.String");
    const route = known(gameClass("UI.UIRouteUtil"), "RouteToStageActivity", "System.Void", "System.String");
    const overview = gameClass("UI.Stage.StageMixStoryOverallState");
    let shown = () => null;
    try {
      shown = terminal();
    } catch (error) {
      report("tap", error);
    }
    select.implementation = function(storySetId) {
      try {
        const state = shown()?.state;
        tapped.overview = state !== void 0 && state.class.handle.equals(overview.handle);
        tapped.order = tapped.overview ? overviewStatus(state).field("sortMode").value.handle.readS32() : 0;
      } catch (error) {
        report("tap", error);
      }
      try {
        const activity = EVENT_CARDS.direct[text(storySetId) ?? ""];
        if (activity !== void 0 && ours(activity, "cardLimit") !== null && playable.invoke(Il2Cpp.string(activity))) {
          route.invoke(Il2Cpp.string(activity));
          return false;
        }
      } catch (error) {
        report("mini story", error);
      }
      return this.method("SelectBrief", 1).invoke(storySetId);
    };
  }
  function clearLists() {
    for (const hook of ["cards", "mini story"]) {
      if (!installed.has(hook))
        throw new Error(`left out, the ${hook} hook is missing and the lists are the way in`);
    }
    const ours = clock();
    const check = known(gameClass("UI.ActivityEntryDisplayPolicyRegistry"), "CheckDisplayValid", "System.Boolean", "System.String", "Torappu.UI.ActivityEntryDisplayType", "System.Int64", "System.Int64&");
    Interceptor.attach(check.virtualAddress, {
      onEnter(args) {
        try {
          this.hidden = ours(text(args[0]), "ownLimit") !== null;
        } catch (error) {
          report("lists", error);
        }
      },
      onLeave(result) {
        if (this.hidden)
          result.replace(ptr(0));
      }
    });
  }
  function returnToCards() {
    const ours = clock();
    const shown = terminal();
    const bean = gameClass("UI.Stage.StageStateBean");
    const restore = known(bean, "RestoreZoneTypeBeforeActivity", "System.Void");
    known(bean, "SetZoneTypeMixStory", "System.Void");
    known(bean.field("selectedZoneProperty").type.class, "get_actId", "System.String");
    known(gameClass("UI.Stage.StagePage"), "OpenMixStoryOverall", "System.Void");
    restore.implementation = function() {
      const self = this;
      try {
        const zone = self.field("selectedZoneProperty").value;
        const event = ours(text(zone.method("get_actId", 0).invoke()), "cardLimit");
        const terminalNow = event === null ? null : shown();
        if (event !== null && terminalNow !== null) {
          focusCard(terminalNow.state, event.card);
          self.method("SetZoneTypeMixStory", 0).invoke();
          if (tapped.overview) {
            nextOrder = tapped.order;
            terminalNow.page.method("OpenMixStoryOverall", 0).invoke();
          }
          return;
        }
      } catch (error) {
        report("return", error);
      }
      self.method("RestoreZoneTypeBeforeActivity", 0).invoke();
    };
  }
  function focusCard(state, card) {
    try {
      const property = state.field("m_mixStoryGroupViewProperty").value;
      property.method("get_Value", 0).invoke().method("SetFocusedStorySet", 1).invoke(Il2Cpp.string(card));
    } catch (error) {
      report("position", error);
    }
  }
  function restoreOrder() {
    const state = gameClass("UI.Stage.StageMixStoryOverallState");
    const enter = known(state, "OnEnter", "System.Void");
    const status = state.field("_view").type.class.field("status").type.class;
    status.field("sortMode");
    status.field("skipFocusStorySetId");
    state.field("m_mixStoryProperty").type.class.method("NotifyUpdate", 0);
    enter.implementation = function() {
      const self = this;
      const order = nextOrder;
      nextOrder = 0;
      self.method("OnEnter", 0).invoke();
      if (order === 0)
        return;
      try {
        const current = overviewStatus(self);
        current.field("sortMode").value.handle.writeS32(order);
        current.field("skipFocusStorySetId").value = NULL;
        self.field("m_mixStoryProperty").value.method("NotifyUpdate", 0).invoke();
      } catch (error) {
        report("order", error);
      }
    };
  }
  function returnFromOwnPages() {
    const ours = clock();
    const build = gameClass("Activity.ActivityPageRoutePolicy").method("_GeneratePageStackByRoutePath", 1);
    const cardBundle = known(gameClass("UI.Stage.StagePage"), "DataBundleToMixStoryBrief", "Torappu.DataBundle", "System.String");
    known(cardBundle.returnType.class, "GetString", "System.String", "System.String", "System.String");
    let held = null;
    function activityOf(paths) {
      const path = paths.field("_items").value.get(0);
      const param = path.field("param").value;
      if (!param.isNull())
        return text(param.field("actId").value);
      const saved = path.field("savedInst").value;
      return saved.isNull() ? null : text(saved.method("GetString", 2).invoke(Il2Cpp.string("key_actId"), Il2Cpp.string("")));
    }
    build.implementation = function(paths) {
      const stack = this.method("_GeneratePageStackByRoutePath", 1).invoke(paths);
      try {
        const routes = paths;
        if (routes.isNull() || routes.field("_size").value === 0 || stack.field("_size").value < 3)
          return stack;
        const event = ours(activityOf(routes), "cardLimit");
        const below = stack.field("_items").value.get(1);
        if (event === null || text(below.field("pageName").value) !== "stage")
          return stack;
        const bundle = cardBundle.invoke(Il2Cpp.string(event.card));
        held?.free();
        held = bundle.ref(false);
        below.field("savedInst").value = bundle;
      } catch (error) {
        report("own page", error);
      }
      return stack;
    };
  }
  var HOOKS = [
    ["cards", showCards],
    ["mini story", openMiniStories],
    ["lists", clearLists],
    ["return", returnToCards],
    ["order", restoreOrder],
    ["own page", returnFromOwnPages]
  ];
  if (resident === void 0 || resident === null) {
    console.log("event_cards: no resident API");
  } else {
    for (const [name, install] of HOOKS) {
      resident.addHook({
        name: `event_cards ${name}`,
        install() {
          install();
          installed.add(name);
        }
      });
    }
  }
})();
