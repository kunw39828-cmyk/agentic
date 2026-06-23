import unittest

from app.city_detection import detect_city_from_text


class CityDetectionTests(unittest.TestCase):
    def test_detects_qingdao_from_explicit_plan_request(self):
        self.assertEqual(
            detect_city_from_text("青岛一日游，预算300，想看海和拍照"),
            "青岛",
        )

    def test_detects_alias_city(self):
        self.assertEqual(
            detect_city_from_text("想去山城吃火锅顺便拍照"),
            "重庆",
        )


if __name__ == "__main__":
    unittest.main()
