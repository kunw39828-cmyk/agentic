import unittest

from app.agent.conversation import ConversationState, build_followup_prompt


class ConversationStateTests(unittest.TestCase):
    def test_core_fields_from_single_turn_are_extracted(self):
        state = ConversationState()
        state.update_from_text("武汉一日游，预算200，想拍照和吃本地美食")

        self.assertEqual(state.city, "武汉")
        self.assertEqual(state.days, 1)
        self.assertEqual(state.budget, 200)
        self.assertIn("出片", state.interests)
        self.assertIn("美食", state.interests)
        self.assertTrue(state.is_ready())

    def test_weekend_implies_single_day_plan(self):
        state = ConversationState()
        state.update_from_text("周末去武汉，预算 150，想出片")

        self.assertEqual(state.days, 1)

    def test_followup_no_longer_blocks_on_group_size_or_days(self):
        state = ConversationState(budget=150, city="武汉", interests=["出片"])

        prompt = build_followup_prompt(state)

        self.assertNotIn("几个人一起", prompt)
        self.assertNotIn("打算玩几天", prompt)
        self.assertIn("默认的一人、一日", prompt)


if __name__ == "__main__":
    unittest.main()
