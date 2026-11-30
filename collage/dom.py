"""Read and operate the native DeepDraw form so its validation stays in charge."""

HELPERS = r"""
const all = (selector, root = document) => [...root.querySelectorAll(selector)];
const one = (selector, root = document) => root.querySelector(selector);
const visible = el => Boolean(el?.getClientRects().length);
const text = el => el?.textContent.trim().replace(/\s+/g, ' ') || '';
const inputs = name => all('#mainForm input').filter(el => el.name === name);
const visibleChoices = name => inputs(name).filter(el => visible(el.closest('label')));
const choice = el => ({
    value: el.value, label: el.dataset.name || text(el.closest('label')) || el.value,
    shoe: el.dataset.type === 'shoe' || (el.dataset.name || '').includes('鞋'),
    checked: el.checked, disabled: el.disabled,
});
const selected = name => inputs(name).find(el => el.checked)?.value ||
    inputs(name).find(el => el.type === 'hidden')?.value || '';
const modules = () => all('#moduleContainer > li[data-module-type]').filter(visible);
const slots = (module, includeHidden = false) => all('li[data-content-type="PREFERED"] .select_model', module)
    .filter(el => (includeHidden || visible(el)) && pictureOptions(el).length);
const columnControls = row => {
    const controller = one('.column-controller', row);
    if (!visible(controller)) return [];
    return ['add', 'remove'].flatMap(action => {
        const button = one('.' + action + '-column', controller);
        return visible(button) ? [{
            action, label: button.title, enabled: button.classList.contains('csucces') &&
                !button.classList.contains('disabled') && button.getAttribute('aria-disabled') !== 'true',
        }] : [];
    });
};
const radioSettings = (root, excluded) => {
    const groups = new Map();
    for (const el of all('li.form_li input[type="radio"]', root)) {
        const row = el.closest('li.form_li');
        if (excluded.includes(el.name) || el.closest('.model-list') || !visible(el.closest('label'))) continue;
        const label = text(one(':scope > em', row));
        if (!label) continue;
        if (!groups.has(el.name)) groups.set(el.name, {key: el.name, label, kind: 'radio', value: '', options: []});
        const setting = groups.get(el.name);
        if (el.checked) setting.value = el.value;
        setting.options.push({value: el.value, label: text(el.closest('label')), disabled: el.disabled});
    }
    return [...groups.values()];
};
const selectSetting = (el, key, label) => ({
    key, label, kind: 'select', value: one('input[type="hidden"]', el)?.value || '',
    options: all('input[type="radio"]', el).map(option => ({
        value: option.value, label: option.dataset.optionName || option.dataset.value || text(option.closest('label')),
        disabled: option.disabled,
    })),
});
const sourceSettings = module => all('[data-row-type="SOURCE_SPECIFIED"]', module).filter(visible).flatMap(container =>
    all('input[type="text"][name*="_source_specified_target_indexes_"]', container).filter(visible).map(el => {
        const row = el.parentElement;
        const choices = all('.select_model', row)
            .map(menu => selectSetting(menu, pictureOptions(menu)[0]?.name || one('input[type="radio"]', menu)?.name, ''))
            .filter(setting => setting.key);
        return {key: el.name, value: el.value, disabled: el.disabled, choices};
    })
);
const dialogs = () => all('.bootbox-body').filter(visible).map(text);
const pictureOptions = slot => all('input[type="radio"][data-name][data-option-name]', slot);
const slotKey = slot => pictureOptions(slot)[0].name;
const clickChoice = el => {
    const menu = el.closest('.model-list');
    const oldDisplay = menu?.style.display;
    if (menu && !visible(el)) menu.style.display = 'block';
    try { el.click(); }
    finally { if (menu && oldDisplay !== undefined) menu.style.display = oldDisplay; }
};
const optionCode = el => el.dataset.bannerCode || el.value;
const readOption = el => ({
    id: el.value, code: optionCode(el), name: el.dataset.optionName,
    size: el.dataset.size || '', custom: Boolean(el.dataset.bannerCode),
});
const slotValue = slot => one('input[type="hidden"]', slot)?.value || '';
const shoeModal = () => one('#shoesSetupModal');
const alternativeModal = () => one('#alternativeModal');
const alternativeKey = modal => ['module', 'rowType', 'actualIndex']
    .map(name => one('input[name="' + name + '"]', modal)?.value)
    .map((value, index) => index === 2 ? 'items_' + value : value).join('_');
const alternativeTrigger = key => all('#mainForm .add-alternative-modal').find(el => el.dataset.relevance === key);
const alternativeItems = modal => all('#sortable > li[data-item-value]', modal);
const alternativeValue = el => window.jQuery?.(el).data('item-value') || el.dataset.itemValue;
const alternativeValues = button => button ? all('input[type="hidden"]', button).map(el => el.value) : [];
const alternativeChoices = modal => all('input[type="checkbox"][name="elements"]', modal);
const alternativeState = modal => ({
    slot: alternativeKey(modal),
    options: alternativeChoices(modal).map(el => ({value: el.value, label: el.dataset.itemName, checked: el.checked, disabled: el.disabled})),
    selected: alternativeItems(modal).map(el => ({value: alternativeValue(el), label: text(one('span', el)) || el.dataset.itemName})),
});
const settle = () => new Promise(resolve => setTimeout(resolve, 200));
const shoeSettings = modal => ({
    slot: visible(alternativeModal()) ? alternativeKey(alternativeModal()) :
        one('button[onclick*="composeShoeValue"]', modal)?.dataset.name,
    quantity: one('#shoesNumber', modal)?.value,
    face: one('#shoesOrientation', modal)?.value,
    angle: one('#shoesHeadOrientation', modal)?.value,
    quantities: all('input[name="optionsRadios"]', modal).map(el => el.value),
    faces: all('a[data-toggle="tab"]', modal).map(el => ({value: el.dataset.value, label: text(el)})),
    angles: all('.shoes-item', modal).map(el => ({
        face: el.dataset.forwardValue, quantity: el.dataset.number,
        value: el.dataset.value, label: el.dataset.name,
    })),
});
const confirmShoe = async (modal, {face, angle, quantity}) => {
    const count = all('input[name="optionsRadios"]', modal).find(el => el.value === quantity);
    const tab = all('a[data-toggle="tab"]', modal).find(el => el.dataset.value === face);
    const confirm = one('button[onclick*="composeShoeValue"]', modal);
    if (!count || !tab || !confirm) return false;
    count.click();
    tab.click();
    await settle();
    const direction = all('.shoes-item', modal).find(el => el.dataset.forwardValue === face &&
        el.dataset.value === angle && el.dataset.number === quantity && visible(el));
    if (!direction) return false;
    direction.click();
    const settings = shoeSettings(modal);
    if (visible(alternativeModal())) {
        const expected = [face, angle, quantity].join('.');
        if (!all('.selectedItem', modal).some(el => el.dataset.value === expected)) return false;
    } else if (settings.quantity !== quantity || settings.face !== face || settings.angle !== angle) return false;
    confirm.click();
    await settle();
    return true;
};
const currentOption = slot => {
    const options = pictureOptions(slot);
    const value = slotValue(slot);
    if (!value) return null;
    const checked = options.find(el => el.checked);
    const label = text(one('.select-item2 > span', slot));
    const exact = options.find(el => el.value === value);
    const byName = options.filter(el => el.dataset.optionName === label);
    return exact || checked || (byName.length === 1 ? byName[0] : null);
};
const sizeInput = module => one('[data-row-type="SIZE"] input[type="hidden"]', module);
const moduleSizes = module => all('[data-row-type="SIZE"] input[type="radio"]', module);
"""

LIST = r"""
return all('table.usertable2 tr').flatMap(row => {
    const cells = all('td', row);
    const link = all('a', row).find(el => text(el) === '修改');
    const id = link?.getAttribute('onclick')?.match(/\/derivativePictureSetting\/(\d+)\/edit/)?.[1];
    return id ? [{id, site: text(cells[1]), trades: text(cells[2]), type: text(cells[3])}] : [];
});
"""

FORM = r"""
const groups = modules().flatMap(module => {
    const state = selected(module.dataset.moduleType + '_enable');
    const positions = slots(module, state === 'false').map((slot, index) => {
        const current = currentOption(slot);
        const backup = alternativeTrigger(slotKey(slot));
        const row = slot.closest('li[data-content-type="PREFERED"]');
        const isLast = slots(module).filter(el => row.contains(el)).at(-1) === slot;
        return {
            key: slotKey(slot), position: Number(slotKey(slot).match(/_(\d+)$/)?.[1] ?? index) + 1,
            current: current ? {...readOption(current), configured: slotValue(slot)} : null,
            hasAlternative: Boolean(backup), alternatives: alternativeValues(backup),
            columnActions: isLast ? columnControls(row) : [],
            options: pictureOptions(slot).filter(el => !el.disabled || el === current).map(readOption),
        };
    });
    return state || positions.length ? [{
        key: module.dataset.moduleType, label: text(one('em', module)),
        size: sizeInput(module)?.value || '', sizes: moduleSizes(module).filter(el => !el.disabled).map(el => el.value),
        slots: positions, enabled: state !== 'false', toggle: Boolean(state),
        settings: radioSettings(module, [module.dataset.moduleType + '_enable']), sources: sourceSettings(module),
    }] : [];
});
const images = groups.flatMap(group => group.slots.flatMap(slot => slot.options));
const catalog = [...new Map(images.filter(image => image.custom).map(image => [image.code, image])).values()];
const modal = shoeModal();
const backup = alternativeModal();
const form = one('#mainForm');
const settings = radioSettings(form, ['site', 'type']).filter(setting =>
    !modules().some(module => all('input', module).some(el => el.name === setting.key))
);
const crop = one('#cropRule');
if (visible(crop) && one('input[type="radio"]', crop)) settings.push(selectSetting(crop, 'cropRuleOption', '裁图规则'));
return {
    sites: visibleChoices('site').map(choice),
    trades: visibleChoices('tradeIds').map(choice),
    types: visibleChoices('type').map(choice),
    site: selected('site'), type: selected('type'),
    tradeIds: inputs('tradeIds').filter(el => el.checked).map(el => el.value),
    groups, catalog, settings,
    waitingForNotice: all('.bootbox .bootbox-body').some(el => text(el).includes('当前平台所有行业都已配置')),
    alternative: visible(backup) ? alternativeState(backup) : null, shoePending: visible(modal), shoe: visible(modal) ? shoeSettings(modal) : null,
};
"""

FILL = r"""
return (async ({images, allowShoe}) => {
const jobs = [];
for (const entry of images) {
    const module = modules().find(el => el.dataset.moduleType === entry.group);
    const slot = module && slots(module).find(el => slotKey(el) === entry.slot);
    const matches = el => optionCode(el) === entry.code && (el.dataset.size || '') === entry.size;
    const option = slot && pictureOptions(slot).find(matches);
    const size = module && moduleSizes(module).find(el => !el.disabled && el.value === entry.size);
    if (!option || (entry.size && sizeInput(module) && entry.size !== sizeInput(module).value && !size))
        return {error: '当前表单没有可用图片：' + entry.code};
    jobs.push({entry, module, size, matches});
}
for (const {entry, module, size} of jobs) {
    if (size && sizeInput(module)?.value !== entry.size) {
        clickChoice(size);
        if (sizeInput(module)?.value !== entry.size)
            return {error: '深绘未切换到指定尺寸，请检查同组图片尺寸'};
    }
}
for (const {entry, module, matches} of jobs) {
    const slot = slots(module).find(el => slotKey(el) === entry.slot);
    const option = slot && pictureOptions(slot).find(matches);
    if (!option) return {error: '切换尺寸后找不到图片：' + entry.code};
    const expected = entry.configured || option.value;
    if (slotValue(slot) === expected || (!allowShoe && !entry.configured &&
        option.value === 'G' && /^G\.[A-Z]+\.[A-Z]+\.[12]$/.test(slotValue(slot)))) continue;
    if (option.disabled) return {error: '当前尺寸下无法选择图片：' + entry.code};
    const previousModal = shoeModal();
    clickChoice(option);
    const modal = shoeModal();
    if (modal && modal !== previousModal) await settle();
    if (visible(modal)) {
        const details = entry.configured?.match(/^G\.([A-Z]+)\.([A-Z]+)\.([12])$/);
        if (details) {
            const [, face, angle, quantity] = details;
            await confirmShoe(modal, {face, angle, quantity});
        }
        if (slotValue(slot) === expected) { await settle(); continue; }
        return allowShoe ? {shoePending: true} : {error: '请先确认静物图的角度和数量'};
    }
    if (slotValue(slot) !== expected)
        return {error: '深绘未写入图片：' + entry.code};
}
return {};
})(arguments[0]);
"""


CONFIRM_SHOE = r"""
return (async (settings) => {
    const modal = shoeModal();
    if (!visible(modal)) return false;
    const expected = ['G', settings.face, settings.angle, settings.quantity].join('.');
    const backup = alternativeModal();
    if (visible(backup)) {
        return await confirmShoe(modal, settings) && alternativeItems(backup).some(el => alternativeValue(el).split('|').includes(expected));
    }
    const target = shoeSettings(modal).slot;
    const slot = modules().flatMap(module => slots(module, true)).find(slot => slotKey(slot) === target);
    if (!slot || !await confirmShoe(modal, settings)) return false;
    return slotValue(slot) === expected;
})(arguments[0]);
"""


SIZE = r"""
const {group, size} = arguments[0];
const module = modules().find(el => el.dataset.moduleType === group);
if (!module || selected(group + '_enable') === 'false') return false;
const option = moduleSizes(module).find(el => !el.disabled && el.value === size);
if (!option) return false;
if (sizeInput(module)?.value !== size) clickChoice(option);
return sizeInput(module)?.value === size;
"""

ALTERNATIVE = r"""
return (async ({kind, value}) => {
    let modal = alternativeModal();
    if (kind === 'open') {
        const slot = modules().flatMap(module => slots(module)).find(el => slotKey(el) === value);
        const button = alternativeTrigger(value);
        if (!slot || !slotValue(slot) || !visible(button)) return false;
        button.click();
        await settle();
        modal = alternativeModal();
        return visible(modal) && alternativeKey(modal) === value;
    }
    if (!visible(modal) || visible(shoeModal())) return false;
    if (kind === 'select') {
        const option = alternativeChoices(modal).find(el => el.value === value.code && !el.disabled);
        if (!option) return false;
        if (option.checked !== value.checked) option.click();
        await settle();
        return option.checked === value.checked;
    }
    if (kind === 'move') {
        const items = alternativeItems(modal);
        const item = items[value.index];
        const adjacent = items[value.index + value.direction];
        if (!item || !adjacent || ![-1, 1].includes(value.direction)) return false;
        if (value.direction === -1) adjacent.before(item);
        else adjacent.after(item);
        return true;
    }
    if (kind === 'restore') {
        const options = alternativeChoices(modal);
        const items = [];
        for (const configured of value) {
            const bare = options.find(el => el.value === configured);
            const shoe = /^G\.[A-Z]+\.[A-Z]+\.[12](?:\|G\.[A-Z]+\.[A-Z]+\.[12])*$/;
            const option = bare || (shoe.test(configured) && options.find(el => el.value === 'G'));
            if (!option) return false;
            items.push({name: option.dataset.itemName, value: option.value});
        }
        const list = one('#sortable', modal);
        const module = one('input[name="module"]', modal)?.value;
        list.innerHTML = window.template('selectedAlternativePictureItemTemplate', {items, module, alternative: 'alternative'});
        alternativeItems(modal).forEach((el, index) => window.jQuery(el).data('item-value', value[index]));
    }
    const key = alternativeKey(modal);
    const expected = alternativeItems(modal).map(alternativeValue);
    const commit = ['confirm', 'restore'].includes(kind);
    const selector = commit ? 'button[onclick*="confirmAlternativePictureItems"]' :
        'button.btn-default[data-dismiss="modal"]';
    const button = one(selector, modal);
    if (!button) return false;
    button.click();
    await settle();
    return !visible(modal) && (!commit ||
        JSON.stringify(alternativeValues(alternativeTrigger(key))) === JSON.stringify(expected));
})(arguments[0]);
"""


COLUMN = r"""
const {group, slot: key, action} = arguments[0];
const module = modules().find(el => el.dataset.moduleType === group);
if (!module || selected(group + '_enable') === 'false') return false;
const slot = slots(module).find(el => slotKey(el) === key);
const row = slot?.closest('li[data-content-type="PREFERED"]');
if (!row) return false;
const rowSlots = () => slots(module).filter(el => row.contains(el));
const before = rowSlots();
if (before.at(-1) !== slot || !columnControls(row).some(control => control.action === action && control.enabled))
    return false;
one('.column-controller .' + action + '-column', row).click();
return rowSlots().length === before.length + (action === 'add' ? 1 : -1);
"""


SETTING = r"""
const {key, value} = arguments[0];
const controls = inputs(key);
const textInput = controls.find(el => el.type === 'text' && !el.disabled && visible(el) &&
    el.name.includes('_source_specified_target_indexes_'));
if (textInput) {
    textInput.value = value;
    textInput.dispatchEvent(new Event('input', {bubbles: true}));
    textInput.dispatchEvent(new Event('change', {bubbles: true}));
    textInput.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
    return true;
}
const option = controls.find(el => el.type === 'radio' && el.value === value && !el.disabled &&
    (visible(el.closest('label')) || visible(el.closest('.select_model'))));
if (!option) return false;
if (option.closest('.model-list')) clickChoice(option);
else if (!option.checked) option.click();
return true;
"""


CLOSE_SITE_NOTICE = r"""
return (async (message) => {
    const body = all('.bootbox .bootbox-body').find(el => text(el).includes(message));
    if (!body) return true;
    const modal = body.closest('.bootbox');
    for (let i = 0; i < 5 && modal.isConnected && !modal.classList.contains('in'); i++) await settle();
    if (!modal.isConnected) return true;
    window.jQuery(modal).modal('hide');
    for (let i = 0; i < 5 && modal.isConnected; i++) await settle();
    return !modal.isConnected;
})(arguments[0]);
"""
