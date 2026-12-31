const HOOK_NAME = "deep_sea_chests";
const PERMANENT_GROUP = "permanent_sub_4_Stultifera_Navis";
const COMPASS = "act17side_token_compass";
const RERUN = "act17sre";

// [placeId, x, y]: the place holders of the event maps (activity_[uc]act17sre) which the permanent zone prefabs lack.
const PLACES: Record<string, [string, number, number][]> = {
    "1": [["p1_6", 774.6, 121], ["p1_12", 1173, -193.8], ["p1_17", 1803.4, 54.1], ["p1_22", 2292.4, 97.1],
        ["p1_29", 3488.1, 36.3]],
    "2": [["p2_17", 330.4, 35.9], ["p2_21", 1353.1, 79.2], ["p2_4", 1353.1, -165.7], ["p2_7", 1851.2, -175.8]],
    "3": [["p3_8", 1170.3, -55.4], ["p3_13", 2111.1, 105.1]],
    "4": [["p4_4", 261, -28.3], ["p4_6", 452, -100.7], ["p4_8", 452, -220.8], ["p4_s_2", 787.2, -96.8],
        ["p4_s_3", 787.2, -217.1], ["p4_10", 847.6, 136.2], ["p4_s_4", 962.3, 210.9], ["p4_13", 1271, 123.5],
        ["p4_15", 1271, -10.9], ["p4_17", 1271, -144.6], ["p4_s_5", 1629.2, 145], ["p4_s_6", 1629.2, 11.7],
        ["p4_s_7", 1629.2, -122.5], ["p4_20", 1943.5, 183.8], ["p4_s_8", 1949.3, 15.4]],
    "5": [["p5_4", 355.2, 83.7], ["p5_5", 355.2, -51.8], ["p5_9", 795.3, 83.7], ["p5_10", 795.3, -52.6],
        ["p5_14", 1245, 83.7], ["p5_15", 1245, -52.6], ["p5_19", 1695.3, 83.7], ["p5_20", 1695.3, -51.8],
        ["p5_23", 2227.7, -108.2]],
};

interface ResidentApi {
    addHook(hook: { name: string; install(): void }): void;
    log(message: string): void;
}

const resident: ResidentApi | undefined = (globalThis as any).obcResident;
const reported = new Set<string>();

function report(hook: string, error: unknown): void {
    if (reported.has(hook)) return;
    reported.add(hook);
    resident?.log(`${HOOK_NAME}: ${hook} hook failed: ${error}`);
}

function previewRewards(rewards: Il2Cpp.Object): Il2Cpp.Object {
    const count = rewards.method<number>("get_Count", 0).invoke();
    const itemAt = rewards.method<Il2Cpp.Object>("get_Item", 1);
    const visible: Il2Cpp.Object[] = [];
    for (let i = 0; i < count; i++) {
        const item = itemAt.invoke(i);
        if (item.field<Il2Cpp.String>("id").value.content !== COMPASS) visible.push(item);
    }
    if (visible.length === count) return rewards;
    // The table owns the original list. Only the preview receives the filtered copy.
    const copy = rewards.class.new();
    const add = copy.method<void>("Add", 1);
    for (const item of visible) add.invoke(item);
    return copy;
}

function install(): void {
    const cs = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;

    const model = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPModel");
    const initData = model.method<void>("_InitData", 2);
    const zoneInit = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapModel").method<void>("InitData", 2);
    const techInit = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPTechModel").method<void>("InitModel", 3);
    const loadZoneMap = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapLoader").method<Il2Cpp.Object>("LoadZoneMap", 2);
    cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPZoneMapView").field("_placeHolderList");
    cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPPlaceHolder").field("_placeId");
    const instantiate = core.class("UnityEngine.Object").method<Il2Cpp.Object>("Instantiate", 3)
        .overload("UnityEngine.Object", "UnityEngine.Transform", "System.Boolean");
    core.class("UnityEngine.Object").method("set_name", 1);
    core.class("UnityEngine.Transform").method("get_parent", 0);
    core.class("UnityEngine.RectTransform").method("get_anchoredPosition", 0);
    core.class("UnityEngine.RectTransform").method("set_anchoredPosition", 1);

    // The holders keep these strings; a strong handle each, so no collection depends on a write barrier.
    const placeIds = new Map<string, Il2Cpp.String>();
    function placeIdString(id: string): Il2Cpp.String {
        let held = placeIds.get(id);
        if (held === undefined) {
            held = Il2Cpp.string(id);
            new Il2Cpp.Object(held.handle).ref(false);
            placeIds.set(id, held);
        }
        return held;
    }

    function addHolders(view: Il2Cpp.Object): void {
        const holders = view.field<Il2Cpp.Array<Il2Cpp.Object>>("_placeHolderList").value;
        const present = new Set<string>();
        const empty: number[] = [];
        let template: Il2Cpp.Object | null = null;
        for (let i = 0; i < holders.length; i++) {
            const holder = holders.get(i);
            if (holder.isNull()) {
                empty.push(i);
                continue;
            }
            const id = holder.field<Il2Cpp.String>("_placeId").value;
            if (id.isNull()) continue;
            present.add(id.content!);
            template ??= holder;
        }
        const zone = present.values().next().value?.match(/^p(\d+)_/)?.[1];
        if (template === null || zone === undefined) return;
        const parent = template.method<Il2Cpp.Object>("get_transform").invoke().method<Il2Cpp.Object>("get_parent").invoke();
        for (const [id, x, y] of PLACES[zone] ?? []) {
            if (present.has(id) || empty.length === 0) continue;
            const clone = instantiate.invoke(template, parent, false);
            clone.method("set_name", 1).invoke(Il2Cpp.string(`obs_holder_${id}`));
            clone.field<Il2Cpp.String>("_placeId").value = placeIdString(id);
            const transform = clone.method<Il2Cpp.Object>("get_transform").invoke();
            const position = transform.method<Il2Cpp.ValueType>("get_anchoredPosition").invoke();
            position.field<number>("x").value = x;
            position.field<number>("y").value = y;
            transform.method("set_anchoredPosition", 1).invoke(position);
            holders.set(empty.shift()!, clone);
        }
    }

    // Set while a permanent map's model is built as the event's: only then are chest nodes created.
    let permanent = false;

    initData.implementation = function (isRetro, actData): void {
        const self = this as Il2Cpp.Object;
        const before = permanent;
        permanent = !!isRetro;
        try {
            self.method("_InitData", 2).invoke(false, actData);
        } finally {
            permanent = before;
        }
    };

    zoneInit.implementation = function (isRetro, zoneData): void {
        (this as Il2Cpp.Object).method("InitData", 2).invoke(permanent ? true : isRetro, zoneData);
    };

    techInit.implementation = function (isRetro, groupId, unlockEventId): void {
        (this as Il2Cpp.Object).method("InitModel", 3).invoke(permanent ? true : isRetro, groupId, unlockEventId);
    };

    loadZoneMap.implementation = function (assetPath, parent): Il2Cpp.Object {
        const view = (this as Il2Cpp.Object).method<Il2Cpp.Object>("LoadZoneMap", 2).invoke(assetPath, parent);
        try {
            if (!view.isNull()) addHolders(view);
        } catch (error) {
            report("places", error);
        }
        return view;
    };

    // After a battle or a story the map is drawn before the event page under it is loaded, and the counter finds no activity.
    try {
        const activityId = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPCoinView").method<Il2Cpp.String>("get_activityId", 0);
        activityId.implementation = function (): Il2Cpp.String {
            const id = (this as Il2Cpp.Object).method<Il2Cpp.String>("get_activityId", 0).invoke();
            return id.content ? id : Il2Cpp.string(RERUN);
        };
    } catch (error) {
        report("compasses", error);
    }

    try {
        const detail = cs.class("Torappu.UI.DeepSeaRP.DeepSeaRPNodeDetailView");
        const setData = detail.nested("MissionRewardListAdapter").method<void>("SetData", 5);
        setData.implementation = function (actId, rewards, scale, claimed, color): void {
            // The view passes the page's group ID here, long after _InitData has returned.
            try {
                if ((actId as Il2Cpp.String).content === PERMANENT_GROUP) {
                    rewards = previewRewards(rewards as Il2Cpp.Object);
                }
            } catch (error) {
                report("rewards", error);
            }
            (this as Il2Cpp.Object).method("SetData", 5).invoke(actId, rewards, scale, claimed, color);
        };
    } catch (error) {
        report("preview", error);
    }
}

if (resident === undefined || resident === null) {
    console.log(`${HOOK_NAME}: no resident API`);
} else {
    resident.addHook({ name: HOOK_NAME, install });
}
