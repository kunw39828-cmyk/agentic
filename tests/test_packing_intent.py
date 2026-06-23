import unittest

from app.agent.conversation import is_packing_request, wants_plan


class PackingIntentTests(unittest.TestCase):
    def test_packing_request_is_not_treated_as_plan(self):
        text = "帮我生成一份城市一日游的行李清单，时长是2天1晚，天气是夏天，风格偏好是拍照。"
        self.assertTrue(is_packing_request(text))
        self.assertFalse(wants_plan(text))

    def test_plain_trip_request_still_counts_as_plan(self):
        text = "武汉一日游，预算200，想拍照和吃本地美食"
        self.assertFalse(is_packing_request(text))
        self.assertTrue(wants_plan(text))


if __name__ == "__main__":
    unittest.main()
