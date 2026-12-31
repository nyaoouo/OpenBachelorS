const HOOK_NAME = "halfidle_skill_price";

interface ResidentApi {
    addHook(hook: { name: string; install(): void }): void;
    log(message: string): void;
}

const resident: ResidentApi | undefined = (globalThis as any).obcResident;

function install(): void {
    const model = Il2Cpp.domain.assembly("Assembly-CSharp").image
        .class("Torappu.Activity.Act1VHalfIdle.Act1VHalfIdleCharUpgradeViewModel");
    const price = model.method<boolean>("_GetSkillExpToSkillRank", 3);
    const discount = model.field<number>("discountNormalizedSkillRank");
    if (price.isStatic || price.virtualAddress.isNull() || price.parameters[0].type.enumValue !== Il2Cpp.Type.Enum.INT
        || discount.isStatic || discount.type.enumValue !== Il2Cpp.Type.Enum.INT) {
        throw new Error(`unexpected signature ${price} / ${discount}`);
    }

    // The client takes the discount up to its last rank even if the chosen rank is lower, so that rank is lowered for the call.
    Interceptor.attach(price.virtualAddress, {
        onEnter(args) {
            const last = args[0].add(discount.offset);
            const chosen = args[1].toInt32();
            if (chosen >= last.readS32()) return;
            this.last = last;
            this.rank = last.readS32();
            last.writeS32(chosen);
        },
        onLeave() {
            if (this.last) this.last.writeS32(this.rank);
        },
    });
}

if (resident === undefined || resident === null) {
    console.log(`${HOOK_NAME}: no resident API`);
} else {
    resident.addHook({ name: HOOK_NAME, install });
}
