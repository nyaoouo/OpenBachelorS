"use strict";
(() => {
  // index.ts
  var HOOK_NAME = "agreement_focus";
  var resident = globalThis.obcResident;
  function install() {
    const view = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Login.LoginServiceLicenseView");
    const events = Il2Cpp.domain.assembly("UnityEngine.UI").image.class("UnityEngine.EventSystems.EventSystem");
    const show = view.method("Show", 1).virtualAddress;
    const hide = view.method("Hide", 0).virtualAddress;
    const disable = events.method("OnDisable", 0).virtualAddress;
    const current = events.method("get_current", 0);
    events.method("get_DisableFocusLogic", 0);
    events.method("set_DisableFocusLogic", 1);
    let active = null;
    function restore() {
      if (active === null)
        return;
      active.events.method("set_DisableFocusLogic", 1).invoke(false);
      active = null;
      resident?.log(`${HOOK_NAME}: restored Unity focus handling`);
    }
    function restoreFor(owner, expectedOwner) {
      if (expectedOwner === void 0 || !owner.equals(expectedOwner))
        return;
      try {
        restore();
      } catch (error) {
        resident?.log(`${HOOK_NAME}: could not restore focus handling: ${error}`);
      }
    }
    Interceptor.attach(hide, function(args) {
      restoreFor(args[0], active?.view);
    });
    Interceptor.attach(disable, function(args) {
      restoreFor(args[0], active?.events.handle);
    });
    Interceptor.attach(show, function(args) {
      if (active?.view.equals(args[0]))
        return;
      try {
        restore();
        const eventSystem = current.invoke();
        if (eventSystem.isNull() || eventSystem.method("get_DisableFocusLogic", 0).invoke())
          return;
        eventSystem.method("set_DisableFocusLogic", 1).invoke(true);
        active = { view: args[0], events: eventSystem };
        resident?.log(`${HOOK_NAME}: kept Unity input active for agreement controls`);
      } catch (error) {
        resident?.log(`${HOOK_NAME}: could not preserve focus handling: ${error}`);
      }
    });
  }
  if (resident === void 0) {
    console.log(`${HOOK_NAME}: no resident API`);
  } else {
    resident.addHook({ name: HOOK_NAME, install });
  }
})();
