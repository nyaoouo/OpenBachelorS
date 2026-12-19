const HOOK_NAME = "stage_cutoff_mask";
const MARKER = "obs_stage_cutoff";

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

/** Reads a reference-type field by offset, so the declared (possibly generic) field type is never consulted. */
function refAt(owner: Il2Cpp.Object, field: Il2Cpp.Field): Il2Cpp.Object | null {
    const handle = owner.handle.add(field.offset).readPointer();
    return handle.isNull() ? null : new Il2Cpp.Object(handle);
}

function install(): void {
    const cs = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const ui = Il2Cpp.domain.assembly("UnityEngine.UI").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;

    const maskPlugin = cs.class("Torappu.UI.Squad.SquadCharSelectMaskPlugin");
    const render = maskPlugin.method<void>("Render", 1);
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
    list.field("_version"); list.field("_size"); list.field("_items");
    // The open generic's offsets are not trusted: read through the closed List<ExcludeRune> of the field's type.
    const closedList = excludeRunes.type.class;
    const listItems = closedList.field("_items");
    const listSize = closedList.field("_size");
    const listVersion = closedList.field("_version");

    cs.class("Torappu.UI.CharacterCardViewModel").method("GetCharQuery", 0);
    cs.class("Torappu.CharQuery");
    ui.class("UnityEngine.UI.Text").method("set_text", 1);
    core.class("UnityEngine.GameObject").method("SetActive", 1);

    const assistPlugin = squadHome.nested("SquadAssistPlugin");
    const assistValid = assistPlugin.method<boolean>("CheckIfCharValid", 2);
    const assistContext = assistPlugin.field("m_context");
    const lockedStyle = cs.class("Torappu.UI.Squad.SquadFriendListItem").nested("LockedStyle");
    lockedStyle.field("lockedText"); lockedStyle.field("extraText"); lockedStyle.field("textBkgColor"); lockedStyle.field("iconColor");
    const runeStyle = cs.class("Torappu.UI.CommonSquadUtil").method<Il2Cpp.ValueType>("GenLockedStyle4CharRuneInvalid", 0);

    // One checker lives per SquadHomeStateBean and is reloaded in place, so the flag is keyed on its list version too.
    let cachedChecker: NativePointer | null = null;
    let cachedVersion = 0;
    let cachedMarked = false;

    function hasMarker(runes: Il2Cpp.Object): boolean {
        const items = refAt(runes, listItems);
        if (items === null) return false;
        const size = runes.handle.add(listSize.offset).readS32();
        const array = new Il2Cpp.Array<Il2Cpp.Object>(items.handle);
        const key = Il2Cpp.string(MARKER);
        for (let i = 0; i < size; i++) {
            const rune = array.get(i);
            if (rune.isNull()) continue;
            const data = refAt(rune, runeData);
            const blackboard = data === null ? null : refAt(data, blackboardField);
            if (blackboard !== null && blackboard.method<boolean>("ContainsKey", 1).invoke(key)) return true;
        }
        return false;
    }

    function markedChecker(context: Il2Cpp.Object | null): Il2Cpp.Object | null {
        if (context === null || !context.class.handle.equals(squadHome.handle)) return null;
        const bean = refAt(context, stateBean);
        const found = bean === null ? null : refAt(bean, externalRuneChecker);
        const runes = found === null ? null : refAt(found, excludeRunes);
        if (found === null || runes === null) return null;
        const version = runes.handle.add(listVersion.offset).readS32();
        if (cachedChecker === null || !cachedChecker.equals(found.handle) || cachedVersion !== version) {
            cachedMarked = hasMarker(runes);
            cachedChecker = found.handle;
            cachedVersion = version;
        }
        return cachedMarked ? found : null;
    }

    function setActive(target: Il2Cpp.Object | null, active: boolean): void {
        target?.method("SetActive", 1).invoke(active);
    }

    render.implementation = function (cardModel): void {
        const plugin = this as Il2Cpp.Object;
        plugin.method("Render", 1).invoke(cardModel);
        try {
            const card = cardModel as Il2Cpp.Object;
            const found = card.isNull() ? null : markedChecker(refAt(plugin, maskContext));
            if (found === null) return;
            const valid = found.method<boolean>("CheckIfCharValid", 1).invoke(card.method<Il2Cpp.ValueType>("GetCharQuery", 0).invoke());
            setActive(refAt(plugin, panelBlock), !valid);
            if (!valid) setActive(refAt(plugin, panelExclusiveInfo), false);
        } catch (error) {
            report("mask", error);
        }
    };

    assistValid.implementation = function (charQuery, lockStyleConfig): boolean {
        const plugin = this as Il2Cpp.Object;
        const selectable = plugin.method<boolean>("CheckIfCharValid", 2).invoke(charQuery, lockStyleConfig);
        if (!selectable) return selectable;
        try {
            const found = markedChecker(refAt(plugin, assistContext));
            if (found !== null && !found.method<boolean>("CheckIfCharValid", 1).invoke(charQuery)) {
                (lockStyleConfig as Il2Cpp.Reference).value = runeStyle.invoke();
                return false;
            }
        } catch (error) {
            report("support", error);
        }
        return selectable;
    };
}

if (resident === undefined || resident === null) {
    console.log("stage_cutoff_mask: no resident API");
} else {
    resident.addHook({ name: HOOK_NAME, install });
}
