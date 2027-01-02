// The server puts this in front. Events only it opens, each with its card and with the next official start of the event
// itself and of any edition on its card (0 = running, null = none); the mini stories among them as card id -> event id.
interface Opened {
    card: string;
    ownLimit: number | null;
    cardLimit: number | null;
}
declare const EVENT_CARDS: { events: Record<string, Opened>; direct: Record<string, string> };

interface ResidentApi {
    addHook(hook: { name: string; install(): void }): void;
    log(message: string): void;
}

const resident: ResidentApi | undefined = (globalThis as any).obcResident;
const installed = new Set<string>();
const reported = new Set<string>();

function report(hook: string, error: unknown): void {
    if (reported.has(hook)) return;
    reported.add(hook);
    resident?.log(`event_cards: ${hook} hook failed: ${error}`);
}

function gameClass(name: string): Il2Cpp.Class {
    return Il2Cpp.domain.assembly("Assembly-CSharp").image.class(`Torappu.${name}`);
}

/** The method, or an error when its signature is not the one this hook was written for. */
function known(owner: Il2Cpp.Class, name: string, result: string, ...parameters: string[]): Il2Cpp.Method {
    const method = owner.method(name, parameters.length);
    const found = [method.returnType.name, ...method.parameters.map(parameter => parameter.type.name)].join();
    const expected = [result, ...parameters].join();
    if (found !== expected) throw new Error(`${name} is ${found}, not ${expected}`);
    return method;
}

/** The text behind a string reference, or null. */
function text(value: NativePointerValue): string | null {
    const string = new Il2Cpp.String(value as NativePointer);
    return string.isNull() ? null : string.content;
}

/** The event while it is ours: on the list, and nothing official has begun for it since the list was made. */
function clock(): (id: string | null, limit: "ownLimit" | "cardLimit") => Opened | null {
    const now = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.DateTimeUtil")
        .method<Int64>("get_timeStampNow", 0);
    return (id, limit) => {
        const event = id === null ? undefined : EVENT_CARDS.events[id];
        if (event === undefined) return null;
        const end = event[limit];
        return end === null || now.invoke().toNumber() < end ? event : null;
    };
}

// The client drops the card of an event while the event itself is open.
function showCards(): void {
    const ours = clock();
    const check = known(gameClass("UI.Stage.MixStory.MixStoryUtil"), "CheckStorySetPresentedAndBlocked", "System.Void",
        "Torappu.StorylineStorySetData", "System.Boolean&", "System.Boolean&");
    check.parameters[0].type.class.field("relevantActivityId");
    Interceptor.attach(check.virtualAddress, {
        onEnter(args) {
            try {
                const id = text(new Il2Cpp.Object(args[0]).field<Il2Cpp.String>("relevantActivityId").value);
                if (ours(id, "ownLimit") !== null) this.blocked = args[2];
            } catch (error) {
                report("cards", error);
            }
        },
        onLeave() {
            this.blocked?.writeU8(0);
        },
    });
}

/** The page shown now and the state in front of it, while it is the page of the terminal. */
function terminal(): () => { page: Il2Cpp.Object; state: Il2Cpp.Object } | null {
    const activePage = known(gameClass("UI.UIPageController"), "get_activePage", "Torappu.UI.UIPage");
    const stagePage = gameClass("UI.Stage.StagePage");
    known(gameClass("UI.StateEnginePage"), "get_stateEngine", "Torappu.UI.StateEngine");
    known(gameClass("UI.StateEngine"), "GetFrontState", "Torappu.UI.State");
    return () => {
        const page = activePage.invoke() as Il2Cpp.Object;
        if (page.isNull() || !page.class.handle.equals(stagePage.handle)) return null;
        const engine = page.method<Il2Cpp.Object>("get_stateEngine", 0).invoke();
        return { page, state: engine.method<Il2Cpp.Object>("GetFrontState", 0).invoke() };
    };
}

// Where the last card was tapped: in 乐章收录, and in which of its orders, or in the tab below it.
const tapped = { overview: true, order: 0 };
// The order 乐章收录 takes when it opens next, 0 being its own first one.
let nextOrder = 0;

/** The status of the list in 乐章收录; changes reach the game. */
function overviewStatus(state: Il2Cpp.Object): Il2Cpp.ValueType {
    return state.field<Il2Cpp.Object>("_view").value.field<Il2Cpp.ValueType>("status").value;
}

// The page behind the card of a mini story has no button to its event.
function openMiniStories(): void {
    const ours = clock();
    const select = known(gameClass("UI.Stage.MixStory.MixStoryZoneGroupViewModel"), "SelectBrief", "System.Boolean", "System.String");
    const playable = known(gameClass("UI.ActivityUtil"), "CheckIfActivityInPlayerData", "System.Boolean", "System.String");
    const route = known(gameClass("UI.UIRouteUtil"), "RouteToStageActivity", "System.Void", "System.String");
    const overview = gameClass("UI.Stage.StageMixStoryOverallState");
    let shown: ReturnType<typeof terminal> = () => null;
    try {
        shown = terminal();
    } catch (error) {
        report("tap", error); // only the return needs it
    }
    select.implementation = function (storySetId): boolean {
        try {
            const state = shown()?.state;
            tapped.overview = state !== undefined && state.class.handle.equals(overview.handle);
            tapped.order = tapped.overview ? overviewStatus(state!).field<Il2Cpp.ValueType>("sortMode").value.handle.readS32() : 0;
        } catch (error) {
            report("tap", error);
        }
        try {
            const activity = EVENT_CARDS.direct[text(storySetId as Il2Cpp.String) ?? ""];
            if (activity !== undefined && ours(activity, "cardLimit") !== null && playable.invoke(Il2Cpp.string(activity))) {
                route.invoke(Il2Cpp.string(activity));
                return false;
            }
        } catch (error) {
            report("mini story", error);
        }
        return (this as Il2Cpp.Object).method<boolean>("SelectBrief", 1).invoke(storySetId);
    };
}

// Home, the event list and the cover of the terminal ask this; the page of an event does not.
function clearLists(): void {
    for (const hook of ["cards", "mini story"]) {
        if (!installed.has(hook)) throw new Error(`left out, the ${hook} hook is missing and the lists are the way in`);
    }
    const ours = clock();
    const check = known(gameClass("UI.ActivityEntryDisplayPolicyRegistry"), "CheckDisplayValid", "System.Boolean",
        "System.String", "Torappu.UI.ActivityEntryDisplayType", "System.Int64", "System.Int64&");
    Interceptor.attach(check.virtualAddress, {
        onEnter(args) {
            try {
                this.hidden = ours(text(args[0]), "ownLimit") !== null;
            } catch (error) {
                report("lists", error);
            }
        },
        onLeave(result) {
            if (this.hidden) result.replace(ptr(0));
        },
    });
}

// Leaving the page of an event goes to the tab kept from before, which is always the first one after a jump.
function returnToCards(): void {
    const ours = clock();
    const shown = terminal();
    const bean = gameClass("UI.Stage.StageStateBean");
    const restore = known(bean, "RestoreZoneTypeBeforeActivity", "System.Void");
    known(bean, "SetZoneTypeMixStory", "System.Void");
    known(bean.field("selectedZoneProperty").type.class, "get_actId", "System.String");
    known(gameClass("UI.Stage.StagePage"), "OpenMixStoryOverall", "System.Void");
    restore.implementation = function (): void {
        const self = this as Il2Cpp.Object;
        try {
            const zone = self.field<Il2Cpp.Object>("selectedZoneProperty").value;
            const event = ours(text(zone.method<Il2Cpp.String>("get_actId", 0).invoke()), "cardLimit");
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

/** Both lists scroll to the focused card when they are drawn. */
function focusCard(state: Il2Cpp.Object, card: string): void {
    try {
        const property = state.field<Il2Cpp.Object>("m_mixStoryGroupViewProperty").value;
        property.method<Il2Cpp.Object>("get_Value", 0).invoke().method("SetFocusedStorySet", 1).invoke(Il2Cpp.string(card));
    } catch (error) {
        report("position", error);
    }
}

// 乐章收录 always opens in its first order; its second one is set as it opens, before anything is seen.
function restoreOrder(): void {
    const state = gameClass("UI.Stage.StageMixStoryOverallState");
    const enter = known(state, "OnEnter", "System.Void");
    const status = state.field("_view").type.class.field("status").type.class;
    status.field("sortMode");
    status.field("skipFocusStorySetId");
    state.field("m_mixStoryProperty").type.class.method("NotifyUpdate", 0);
    enter.implementation = function (): void {
        const self = this as Il2Cpp.Object;
        const order = nextOrder;
        nextOrder = 0;
        self.method("OnEnter", 0).invoke();
        if (order === 0) return;
        try {
            const current = overviewStatus(self);
            current.field<Il2Cpp.ValueType>("sortMode").value.handle.writeS32(order);
            current.field<NativePointer>("skipFocusStorySetId").value = NULL; // the first order has used up the focus
            self.field<Il2Cpp.Object>("m_mixStoryProperty").value.method("NotifyUpdate", 0).invoke();
        } catch (error) {
            report("order", error);
        }
    };
}

// Events with a page of their own lie on a terminal page built with them; it gets the client's bundle for a card.
function returnFromOwnPages(): void {
    const ours = clock();
    const build = gameClass("Activity.ActivityPageRoutePolicy").method<Il2Cpp.Object>("_GeneratePageStackByRoutePath", 1);
    const cardBundle = known(gameClass("UI.Stage.StagePage"), "DataBundleToMixStoryBrief", "Torappu.DataBundle", "System.String");
    known(cardBundle.returnType.class, "GetString", "System.String", "System.String", "System.String");
    let held: Il2Cpp.GCHandle | null = null;

    function activityOf(paths: Il2Cpp.Object): string | null {
        const path = paths.field<Il2Cpp.Array<Il2Cpp.ValueType>>("_items").value.get(0);
        const param = path.field<Il2Cpp.Object>("param").value;
        if (!param.isNull()) return text(param.field<Il2Cpp.String>("actId").value);
        const saved = path.field<Il2Cpp.Object>("savedInst").value;
        return saved.isNull() ? null : text(saved.method<Il2Cpp.String>("GetString", 2).invoke(Il2Cpp.string("key_actId"), Il2Cpp.string("")));
    }

    build.implementation = function (paths): Il2Cpp.Object {
        const stack = (this as Il2Cpp.Object).method<Il2Cpp.Object>("_GeneratePageStackByRoutePath", 1).invoke(paths);
        try {
            const routes = paths as Il2Cpp.Object;
            if (routes.isNull() || routes.field<number>("_size").value === 0 || stack.field<number>("_size").value < 3) return stack;
            const event = ours(activityOf(routes), "cardLimit");
            const below = stack.field<Il2Cpp.Array<Il2Cpp.ValueType>>("_items").value.get(1);
            if (event === null || text(below.field<Il2Cpp.String>("pageName").value) !== "stage") return stack;
            const bundle = cardBundle.invoke(Il2Cpp.string(event.card)) as Il2Cpp.Object;
            held?.free();
            held = bundle.ref(false); // written without the game's write barrier
            below.field<Il2Cpp.Object>("savedInst").value = bundle;
        } catch (error) {
            report("own page", error);
        }
        return stack;
    };
}

const HOOKS: [string, () => void][] = [
    ["cards", showCards], ["mini story", openMiniStories], ["lists", clearLists], ["return", returnToCards],
    ["order", restoreOrder], ["own page", returnFromOwnPages],
];

if (resident === undefined || resident === null) {
    console.log("event_cards: no resident API");
} else {
    for (const [name, install] of HOOKS) {
        resident.addHook({
            name: `event_cards ${name}`,
            install() {
                install();
                installed.add(name);
            },
        });
    }
}
