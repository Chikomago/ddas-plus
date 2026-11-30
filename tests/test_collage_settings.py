import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from collage import dom
from collage.service import CollageService, FORM_PATH, FULL, match_picture_series


class PictureSeriesTests(unittest.TestCase):
    def group(self, positions):
        return {
            "key": "HOME", "size": "1200*1200",
            "slots": [
                {"key": f"slot_{position}", "position": position, "options": [
                    {"code": code, "size": "1200*1200"} for code in codes
                ]}
                for position, codes in enumerate(positions, start=1)
            ],
        }

    def test_numbered_seed_uses_the_series_and_the_current_position_count(self):
        group = self.group([
            ["PZAA984_WP_TV2", "PZAA984_WP_TV1", "PZAA984_WP_Z1"],
            ["PZAA984_WP_TV1", "PZAA984_WP_TV2", "PZAA984_WP_Z2"],
        ])
        result = match_picture_series(group, "pzaa984_wp_tv2")
        self.assertEqual([entry["code"] for entry in result], ["PZAA984_WP_TV1", "PZAA984_WP_TV2"])

    def test_short_number_requires_one_complete_matching_series(self):
        group = self.group([
            ["PZAA984_WP_X1", "PZAA984_WP_Z1", "PZAA9840_WP_Z1"],
            ["PZAA984_WP_X2", "PZAA984_WP_Z2", "PZAA9840_WP_Z2"],
        ])
        with self.assertRaisesRegex(ValueError, "匹配到多组"):
            match_picture_series(group, "PZAA984")
        with self.assertRaisesRegex(ValueError, "覆盖当前所有"):
            match_picture_series(self.group([["PZAA984_WP_X1"], ["PZAA984_WP_X3"]]), "PZAA984_WP_X")

    def test_single_position_can_match_an_unnumbered_code(self):
        group = self.group([["PZAA1412_TOU_WP"]])
        result, = match_picture_series(group, "PZAA1412")
        self.assertEqual(result["code"], "PZAA1412_TOU_WP")


class CollageSettingsTests(unittest.TestCase):
    def setUp(self):
        self.service = CollageService(SimpleNamespace(settings={}))
        self.service.target = FORM_PATH + "add"
        self.service.browser = SimpleNamespace(url="https://deepdraw.biz" + self.service.target)
        self.form = {
            "site": "TMALL", "type": "DEFAULT", "tradeIds": ["515"], "types": [],
            "trades": [
                {"value": "515", "shoe": True, "checked": True},
                {"value": "516", "shoe": True, "checked": False},
                {"value": "5", "shoe": False, "checked": False},
            ],
            "groups": [{"key": "HOME", "slots": [{"key": "HOME_DEFAULT_items_0", "options": [
                {"id": "101", "code": "example", "name": "展示图", "size": "1440*1440"},
            ]}]}],
        }
        self.entry = {"group": "HOME", "slot": "HOME_DEFAULT_items_0", "code": "example", "size": "1440*1440"}
        self.service._form = Mock(return_value=self.form)
        self.service._click = Mock(return_value=True)
        self.service._js = Mock()

    def test_edit_opens_with_catalog_from_native_form(self):
        path = FORM_PATH + "7133/edit"
        self.service.browser = Mock(url="https://deepdraw.biz" + path)
        self.service._form.return_value = {**self.form, "catalog": [{"id": "101", "code": "example"}]}
        self.service._js.return_value = True
        result = self.service.form("7133")
        self.assertEqual(result["catalog"], [{"id": "101", "code": "example"}])
        self.service.browser.run_cdp.assert_not_called()

    def test_shoe_industries_can_only_be_combined_with_other_shoe_industries(self):
        self.service._wait_page = Mock(return_value=[])
        self.service.select("tradeIds", "5")
        self.service._click.assert_not_called()
        self.service.select("tradeIds", "516")
        self.service._click.assert_called_once_with("tradeIds", "516")

    def test_full_platform_is_skipped_and_option_can_be_changed(self):
        self.service._wait_page = Mock(return_value=[FULL + "完整, 无需再配置"])
        result = self.service.select("site", "JD")
        self.assertTrue(result["skipped"])
        self.assertEqual(result["site"], "JD")
        self.assertEqual(result["trades"], [])
        self.assertEqual(result["groups"], [])

    def test_edit_waits_for_full_platform_notice_without_dismissing_it(self):
        self.service.target = FORM_PATH + "7133/edit"
        self.service.browser.url = "https://deepdraw.biz" + self.service.target
        self.service._wait_page = Mock(return_value=[FULL + "完整, 无需再配置"])
        result = self.service.select("site", "TMALL")
        self.assertTrue(result["waitingForNotice"])
        self.assertEqual(result["pendingSite"], "TMALL")
        self.assertNotIn("skipped", result)
        self.assertEqual(result["site"], self.form["site"])
        self.service._js.assert_not_called()

    def test_edit_can_switch_platform_while_the_previous_notice_is_open(self):
        self.service.target = FORM_PATH + "7133/edit"
        self.service.browser.url = "https://deepdraw.biz" + self.service.target
        pending = {**self.form, "site": "TMALL", "waitingForNotice": True}
        new = {**self.form, "site": "DOUYIN", "waitingForNotice": False}
        self.service._form.side_effect = [pending, new]
        self.service._js.return_value = True
        self.service._wait_page = Mock(return_value=[])
        self.assertEqual(self.service.select("site", "DOUYIN"), new)
        self.service._js.assert_called_once_with(dom.CLOSE_SITE_NOTICE, FULL)
        self.service._click.assert_called_once_with("site", "DOUYIN")

    def test_visible_applicable_type_defaults_to_general(self):
        self.form["type"] = ""
        self.form["types"] = [{"value": "DEFAULT"}]
        self.service._wait_page = Mock(return_value=[])
        self.service.select("site", "TMALL")
        self.assertEqual(self.service._click.call_args.args, ("type", "DEFAULT"))

    def test_templates_persist_matching_image_options(self):
        group = self.form["groups"][0]
        group.update(size="1440*1440", sizes=["1440*1440"])
        group["slots"][0].update(hasAlternative=True, alternatives=["G.I.L.2", "M.F"])
        with tempfile.TemporaryDirectory() as directory:
            self.service.path = Path(directory) / "templates.json"
            self.service.save_template("展示图模板", [self.entry])
            template, = self.service._templates()
            self.assertEqual(template["images"][0]["id"], "101")
            self.assertEqual(template["site"], "TMALL")
            self.assertEqual(template["sizes"], {"HOME": "1440*1440"})
            self.assertEqual(template["alternatives"], {"HOME_DEFAULT_items_0": ["G.I.L.2", "M.F"]})
            with self.assertRaisesRegex(ValueError, "模板名称已存在"):
                self.service.save_template("展示图模板", [self.entry])

    def test_delete_template_preserves_other_local_templates(self):
        with tempfile.TemporaryDirectory() as directory:
            self.service.path = Path(directory) / "templates.json"
            self.service.save_template("保留", [self.entry])
            self.service.save_template("删除", [self.entry])
            self.assertEqual([item["name"] for item in self.service.delete_template("删除")], ["保留"])
            self.assertEqual([item["name"] for item in self.service._templates()], ["保留"])

    def test_pending_shoe_settings_are_not_backed_up_as_a_finished_template(self):
        self.form["shoePending"] = True
        with tempfile.TemporaryDirectory() as directory:
            self.service.path = Path(directory) / "templates.json"
            with self.assertRaisesRegex(ValueError, "角度和数量"):
                self.service.save_template("鞋图", [self.entry])
            self.assertFalse(self.service.path.exists())

    def test_new_picture_selection_replaces_unconfirmed_shoe_selection(self):
        pending = {**self.form, "shoePending": True}
        self.service._form.side_effect = [pending, self.form, self.form]
        self.service._cancel_shoe = Mock()
        self.service._fill = Mock()
        self.service.update_form("image", self.entry)
        self.service._cancel_shoe.assert_called_once_with()
        self.service._fill.assert_called_once()
        self.assertTrue(self.service._fill.call_args.kwargs["allow_shoe"])

    def test_group_status_remains_editable_while_shoe_popup_is_open(self):
        self.form["shoePending"] = True
        self.service._set_group = Mock()
        self.service.update_form("status", {"group": "HOME", "enabled": False})
        self.service._set_group.assert_called_once_with("HOME", False, self.form)

    def test_enabled_groups_require_every_position_and_disabled_groups_do_not(self):
        group = self.form["groups"][0]
        group["enabled"] = True
        with self.assertRaisesRegex(ValueError, "表单未填写完整"):
            self.service._entries([])
        group["enabled"] = False
        self.assertEqual(self.service._entries([])[1], [])

    def test_save_checks_target_and_passes_images_as_a_cdp_object(self):
        with self.assertRaisesRegex(ValueError, "表单选择已变化"):
            self.service.save([self.entry], {**self.form, "site": "JD"})
        self.service._js.assert_not_called()
        self.service._js.side_effect = [{}, False]
        with self.assertRaisesRegex(ValueError, "找不到深绘的保存按钮"):
            self.service.save([self.entry], self.form)
        fill, submit = self.service._js.call_args_list
        self.assertEqual(fill.args[0], dom.FILL)
        self.assertEqual(fill.args[1]["images"][0]["code"], "example")
        self.assertIn(".fixed_bottom", submit.args[0])
