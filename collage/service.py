"""Session, template storage and native form operations for 选图配置."""
import json
import re
import time
from threading import RLock
from urllib.parse import urlsplit

from common.app_paths import app_data_dir
from common.browser import create_browser

from . import dom

ROOT = "/authorized/merchant/setting/"
LIST_PATH = ROOT + "derivativePictureSettings"
FORM_PATH = ROOT + "derivativePictureSetting/"
LIST_URL = "https://deepdraw.biz" + LIST_PATH + "?testStatue=true"
HOSTS = {"deepdraw.biz", "www.deepdraw.biz"}
FULL = "当前平台所有行业都已配置"


def match_picture_series(group, number):
    query = number.strip().upper()
    if not re.fullmatch(r"PZAA\d+[A-Z0-9_-]*", query) or len(query) > 80:
        raise ValueError("请输入 PZAA 模板编号，例如 PZAA984 或 PZAA984_WP_Z1")

    base = re.match(r"PZAA\d+", query).group()
    suffix = query[len(base):]
    # A complete numbered code is also accepted as a seed for its series.
    seed = base + re.sub(r"\d+$", "", suffix)
    slots = group["slots"]
    candidates = {}
    for slot in slots:
        for option in slot["options"]:
            code = option["code"].upper()
            code_base = re.match(r"PZAA\d+", code)
            if not code.startswith(seed) or not code_base or code_base.group() != base:
                continue
            numbered = re.fullmatch(r"(.*?)(\d+)", code[len(base):])
            if len(slots) == 1:
                series = code
                if seed != query and series != query:
                    continue
            elif numbered and int(numbered[2]) == slot["position"]:
                series = base + numbered[1]
                if seed != query and series != seed:
                    continue
            else:
                continue
            key = (series, option["size"])
            positions = candidates.setdefault(key, {})
            positions.setdefault(slot["key"], {})[code] = {
                **option, "group": group["key"], "slot": slot["key"],
            }

    complete = {
        key: positions for key, positions in candidates.items()
        if len(positions) == len(slots) and all(len(options) == 1 for options in positions.values())
        and (not key[1] or key[1] == group["size"] or key[1] in group.get("sizes", [])
             or (not group["size"] and not group.get("sizes")))
    }
    if len(slots) == 1:
        exact = {key: positions for key, positions in complete.items() if key[0] == query}
        complete = exact or complete
    preferred = {key: positions for key, positions in complete.items() if key[1] == group["size"]}
    complete = preferred or complete
    if not complete:
        raise ValueError("没有找到覆盖当前所有图片位置的模板，请检查编号、序号和尺寸")
    if len(complete) > 1:
        raise ValueError("匹配到多组图片，请输入更完整的编号，例如 PZAA984_WP_Z1")
    positions = next(iter(complete.values()))
    return [next(iter(positions[slot["key"]].values())) for slot in slots]


class CollageService:
    def __init__(self, settings):
        self.settings = settings
        self.lock = RLock()
        self.browser = None
        self.target = None
        self.path = app_data_dir() / "collage-templates.json"

    def _path(self):
        url = urlsplit(self.browser.url)
        return url.path if url.scheme == "https" and url.hostname in HOSTS else ""

    def _js(self, body, *args):
        path = self._path()
        if path != LIST_PATH and not path.startswith(FORM_PATH):
            raise ValueError("请在 Chrome 中打开当前深绘配置页")
        return self.browser.run_js(dom.HELPERS + body, *args, timeout=10)

    def _templates(self):
        if not self.path.exists():
            return []
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            raise ValueError("无法读取本地拼图模板，请检查模板文件") from None

    def _list(self):
        rows = self._js(dom.LIST)
        if not isinstance(rows, list):
            raise ValueError("无法读取选图配置，请刷新深绘页面")
        return {"rows": rows, "templates": self._templates()}

    def _browser(self):
        try:
            if self.browser is not None:
                self.browser.url
                return
        except Exception:
            self.browser = None
        self.browser = create_browser(
            self.settings.settings.get("chrome_path"), profile_name="collage-browser-profile",
            port=19334, load_timeout=15,
        )

    def open(self, check=False):
        if check and self.browser is None:
            return {"login": True}
        self._browser()
        if not check or self._path().startswith("/authorized/"):
            self.target = None
            self.browser.get(LIST_URL)
        if self._path() != LIST_PATH:
            return {"login": True}
        if not self._js("return Boolean(one('table.usertable2'));"):
            raise ValueError("深绘未显示配置列表，请在 Chrome 中检查账号权限")
        return self._list()

    def form(self, row_id=""):
        if not isinstance(row_id, str) or (row_id and not re.fullmatch(r"\d+", row_id)):
            raise ValueError("配置编号无效")
        self._browser()
        path = FORM_PATH + (row_id + "/edit" if row_id else "add")
        self.browser.get("https://deepdraw.biz" + path)
        if self._path() != path or not self._js("return Boolean(one('#mainForm'));"):
            raise ValueError("深绘未打开配置表单，请检查登录状态后重新打开")
        self.target = path
        return self._form()

    def _form(self):
        if not self.target or self._path() != self.target:
            raise ValueError("请重新打开新增或修改表单")
        result = self._js(dom.FORM)
        if not isinstance(result, dict):
            raise ValueError("无法读取深绘表单，请重新打开")
        return result

    def _click(self, field, value):
        return self._js("""
            const input = visibleChoices(arguments[0]).find(el => el.value === arguments[1] && !el.disabled);
            if (!input) return false;
            if (arguments[0] === 'site') {
                window.ddasCollageTradesFull = false;
                window.jQuery?.(document).off('ajaxComplete.ddasCollage').on('ajaxComplete.ddasCollage',
                    (_event, xhr, settings) => {
                        const path = new URL(settings.url, location.href).pathname;
                        if (!path.endsWith('/getAvailableTrades') || xhr.status !== 200) return;
                        let trades = xhr.responseJSON;
                        if (!trades) {
                            try { trades = JSON.parse(xhr.responseText); } catch { return; }
                        }
                        window.ddasCollageTradesFull = Array.isArray(trades) && trades.length === 0;
                    });
            }
            input.click();
            return true;
        """, field, value)

    def _wait_page(self, check_trades=False):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self._path() == LIST_PATH:
                return []
            state = self._js("""
                return {ajax: window.jQuery?.active || 0, messages: dialogs(),
                        full: Boolean(window.ddasCollageTradesFull)};
            """)
            if state and (state["messages"] or not state["ajax"]):
                if check_trades and state["full"] and not state["messages"]:
                    return [FULL]
                return state["messages"]
            time.sleep(.15)
        raise ValueError("等待深绘表单更新超时，请在 Chrome 中检查页面")

    def select(self, field, value):
        if field not in {"site", "tradeIds", "type"}:
            raise ValueError("平台、行业或适用类型选项无效")
        form = self._form()
        if form.get("waitingForNotice") and self._path() != FORM_PATH + "add":
            if field != "site" or value == form["site"]:
                return form
            if not self._js(dom.CLOSE_SITE_NOTICE, FULL):
                raise ValueError("未能关闭上一个平台的提示，请在浏览器中关闭后再切换")
        if field == "tradeIds":
            if not form["site"]:
                raise ValueError("请先选择平台")
            trade = next((trade for trade in form["trades"] if trade["value"] == value), None)
            if trade and not trade["checked"] and any(
                other["checked"] and other["shoe"] != trade["shoe"] for other in form["trades"]
            ):
                return form
        if form.get("shoePending"):
            self._cancel_shoe()
        if not self._click(field, value):
            raise ValueError("这个选项当前不可用，请重新选择")
        messages = self._wait_page(check_trades=field == "site")
        if field == "site" and any(FULL in message for message in messages):
            if self._path() != FORM_PATH + "add":
                return {**form, "pendingSite": value, "waitingForNotice": True}
            self._js("""
                all('.bootbox-body').find(el => visible(el) && text(el).includes(arguments[0]))
                    ?.closest('.modal')?.querySelector('[data-bb-handler="ok"]')?.click();
            """, FULL)
            return {**self._form(), "site": value, "skipped": True, "waitingForNotice": False,
                    "trades": [], "groups": [], "catalog": []}
        if messages:
            raise ValueError("深绘提示：" + messages[0])
        form = self._form()
        if field != "type" and form["types"] and (not form["type"] or (field == "site" and form["type"] != "DEFAULT")):
            if self._click("type", "DEFAULT"):
                self._wait_page()
                form = self._form()
        return form

    def _entries(self, entries, *, complete=True):
        if not isinstance(entries, list):
            raise ValueError("请至少选择一张图片")
        form = self._form()
        if complete and form.get("shoePending"):
            raise ValueError("请确认静物图的角度和数量，或取消鞋图设置")
        if complete and form.get("alternative"):
            raise ValueError("请先确认或取消备选图设置")
        groups = {group["key"]: group for group in form["groups"]}
        seen = set()
        sizes = {}
        result = []
        for item in entries:
            group = groups.get(item.get("group"))
            slot = next((slot for slot in group["slots"] if slot["key"] == item.get("slot")), None) if group else None
            option = next((option for option in slot["options"] if option["code"] == item.get("code")
                           and option["size"] == item.get("size")), None) if slot else None
            if option is None or (group["key"], slot["key"]) in seen:
                raise ValueError("当前表单找不到模板中的图片或位置，请重新选择图片")
            seen.add((group["key"], slot["key"]))
            if option["size"]:
                if sizes.setdefault(group["key"], option["size"]) != option["size"]:
                    raise ValueError("同一组图片需要使用相同尺寸，请调整所选图片")
            configured = item.get("configured", "")
            if configured and configured not in {option["id"], (slot.get("current") or {}).get("configured")}:
                if option["id"] != "G" or not re.fullmatch(r"G\.[A-Z]+\.[A-Z]+\.[12]", configured):
                    raise ValueError("图片设置已变化，请重新选择")
            result.append({**option, "group": group["key"], "slot": slot["key"], "configured": configured})
        if complete:
            for group in groups.values():
                if group.get("enabled", True) and any(
                    (group["key"], slot["key"]) not in seen for slot in group["slots"]
                ):
                    raise ValueError(f'表单未填写完整，请选择「{group.get("label") or group["key"]}」的所有图片')
        return form, result

    def update_form(self, kind, value=None):
        if kind == "read" and self.browser is not None:
            path = self._path()
            if path == LIST_PATH:
                return {"listing": self._list()}
            if path != self.target:
                return None
        form = self._form()
        if kind == "status":
            self._set_group(value["group"], value["enabled"], form)
        elif kind == "size":
            self._set_size(value)
        elif kind == "smart-config":
            group = next((group for group in form["groups"] if group["key"] == value["group"]), None)
            if not group or not group["enabled"] or not group["slots"] or form.get("waitingForNotice"):
                raise ValueError("当前图片组无法智能配置")
            self._fill(match_picture_series(group, value["number"]))
        elif kind == "setting":
            settings = [*form.get("settings", [])]
            for group in form["groups"]:
                if group["enabled"]:
                    settings.extend(group.get("settings", []))
                    for source in group.get("sources", []):
                        settings.extend([source, *source["choices"]])
            if not any(setting["key"] == value["key"] for setting in settings) or not self._js(dom.SETTING, value):
                raise ValueError("深绘当前无法修改这项设置")
        elif kind == "column":
            if not self._js(dom.COLUMN, value):
                messages = self._js("return dialogs();")
                raise ValueError(messages[0] if messages else "该位置当前无法添加或移除图片")
        elif kind in {"open-alternative", "select-alternative", "move-alternative", "confirm-alternative", "cancel-alternative"}:
            if not self._js(dom.ALTERNATIVE, {"kind": kind.removesuffix("-alternative"), "value": value}):
                raise ValueError("无法更新备选图，请先确认首选图并检查选项")
        elif kind == "confirm-shoe":
            if not form.get("shoePending") or not self._js(dom.CONFIRM_SHOE, value):
                raise ValueError("深绘未写入鞋图设置，请重新选择角度和数量")
        elif kind in {"image", "template", "cancel-shoe"}:
            if form.get("shoePending"):
                self._cancel_shoe()
            if kind == "cancel-shoe":
                return self._form()
            if kind == "template":
                for group, enabled in value.get("states", {}).items():
                    self._set_group(group, enabled, self._form())
                for group, size in value.get("sizes", {}).items():
                    self._set_size({"group": group, "size": size})
            _, entries = self._entries([value] if kind == "image" else value["images"], complete=False)
            self._fill(entries, allow_shoe=kind == "image")
            if kind == "template" and "alternatives" in value:
                self._restore_alternatives(value["alternatives"])
        elif kind != "read":
            raise ValueError("表单操作无效")
        return self._form()

    def _restore_alternatives(self, alternatives):
        slots = {
            slot["key"]: slot for group in self._form()["groups"] if group["enabled"]
            for slot in group["slots"] if slot.get("hasAlternative")
        }
        for key, values in alternatives.items():
            if key in slots and slots[key]["alternatives"] == values:
                continue
            if key not in slots or not self._js(dom.ALTERNATIVE, {"kind": "open", "value": key}):
                raise ValueError("模板中的备选图位置不可用，请检查首选图")
            if not self._js(dom.ALTERNATIVE, {"kind": "restore", "value": values}):
                self._js(dom.ALTERNATIVE, {"kind": "cancel"})
                raise ValueError("模板中的备选图选项不可用，请重新选择")

    def _set_size(self, value):
        if not self._js(dom.SIZE, value):
            raise ValueError("当前图片组无法使用这个尺寸")

    def _cancel_shoe(self):
        closed = self._js("""
            const modal = shoeModal();
            if (!visible(modal)) return true;
            const cancel = one('button[data-dismiss="modal"][onclick*="resetTheSet"]', modal);
            if (!cancel) return false;
            cancel.click();
            return new Promise(resolve => setTimeout(() => resolve(!visible(modal)), 400));
        """)
        if not closed:
            raise ValueError("无法取消鞋图设置，请重新打开配置")

    def _set_group(self, key, enabled, form):
        group = next((group for group in form["groups"] if group["key"] == key and group["toggle"]), None)
        if group is None or not isinstance(enabled, bool):
            raise ValueError("当前表单没有对应的图片配置组")
        if group["enabled"] == enabled:
            return
        if not self._click(key + "_enable", str(enabled).lower()):
            raise ValueError("无法切换图片配置状态")
        self._wait_page()
        if self._js("return selected(arguments[0]);", key + "_enable") != str(enabled).lower():
            raise ValueError("深绘未切换图片配置状态")

    def _fill(self, entries, *, allow_shoe=False):
        args = {"images": entries}
        if allow_shoe:
            args["allowShoe"] = True
        result = self._js(dom.FILL, args)
        if not isinstance(result, dict) or result.get("error"):
            raise ValueError(result.get("error") if isinstance(result, dict) else "深绘未填入图片，请在 Chrome 中检查表单")

    def save_template(self, name, entries):
        name = name.strip()
        if not name or len(name) > 80:
            raise ValueError("请输入 1 到 80 个字符的模板名称")
        form, entries = self._entries(entries)
        templates = self._templates()
        if any(template["name"] == name for template in templates):
            raise ValueError("模板名称已存在，请换一个名称")
        templates.append({
            "name": name, "site": form["site"], "type": form["type"],
            "tradeIds": form["tradeIds"], "images": entries,
            "states": {group["key"]: group["enabled"] for group in form["groups"] if group.get("toggle")},
            "sizes": {group["key"]: group["size"] for group in form["groups"]
                      if group.get("enabled", True) and group.get("size") in group.get("sizes", [])},
            "alternatives": {slot["key"]: slot["alternatives"] for group in form["groups"]
                             if group.get("enabled", True) for slot in group["slots"]
                             if slot.get("hasAlternative")},
        })
        return self._write_templates(templates)

    def delete_template(self, name):
        templates = self._templates()
        remaining = [template for template in templates if template["name"] != name]
        if len(remaining) == len(templates):
            return templates
        return self._write_templates(remaining)

    def _write_templates(self, templates):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(templates, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self.path)
        return templates

    def save(self, entries, target):
        form, entries = self._entries(entries)
        if (form["site"], form["type"], sorted(form["tradeIds"])) != (
            target["site"], target["type"], sorted(target["tradeIds"])
        ):
            raise ValueError("Chrome 中的表单选择已变化，请重新打开配置核对")
        if not form["site"] or not form["tradeIds"] or (form["types"] and not form["type"]):
            raise ValueError("请先选择平台、行业和适用类型")
        self._fill(entries)
        submitted = self._js("""
            const button = all('.fixed_bottom [onclick], #mainForm [onclick]').find(el =>
                visible(el) && text(el) === '保存' && /checkForm\\s*\\(/.test(el.getAttribute('onclick')));
            if (!button) return false;
            setTimeout(() => button.click(), 0);
            return true;
        """)
        if not submitted:
            raise ValueError("找不到深绘的保存按钮，请在 Chrome 中检查表单")
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            time.sleep(.25)
            if self._path() == LIST_PATH:
                return self._list()
            if not self._path().startswith(FORM_PATH):
                break
            messages = self._js("return dialogs();")
            if messages:
                raise ValueError("请在 Chrome 中处理深绘提示：" + messages[0])
        raise ValueError("未能确认保存结果，请先在 Chrome 中核对配置，再决定是否重试")
