"use strict";
(() => {
  // index.ts
  var HOOK_NAME = "halfidle_skill_price";
  var resident = globalThis.obcResident;
  function install() {
    const model = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Activity.Act1VHalfIdle.Act1VHalfIdleCharUpgradeViewModel");
    const price = model.method("_GetSkillExpToSkillRank", 3);
    const discount = model.field("discountNormalizedSkillRank");
    if (price.isStatic || price.virtualAddress.isNull() || price.parameters[0].type.enumValue !== Il2Cpp.Type.Enum.INT || discount.isStatic || discount.type.enumValue !== Il2Cpp.Type.Enum.INT) {
      throw new Error(`unexpected signature ${price} / ${discount}`);
    }
    Interceptor.attach(price.virtualAddress, {
      onEnter(args) {
        const last = args[0].add(discount.offset);
        const chosen = args[1].toInt32();
        if (chosen >= last.readS32())
          return;
        this.last = last;
        this.rank = last.readS32();
        last.writeS32(chosen);
      },
      onLeave() {
        if (this.last)
          this.last.writeS32(this.rank);
      }
    });
  }
  if (resident === void 0 || resident === null) {
    console.log(`${HOOK_NAME}: no resident API`);
  } else {
    resident.addHook({ name: HOOK_NAME, install });
  }
})();
