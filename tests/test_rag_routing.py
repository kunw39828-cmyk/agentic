import unittest

from app.agent.rag_bridge import should_use_rag


class RagRoutingTests(unittest.TestCase):
    def test_planning_style_message_should_not_use_rag(self):
        self.assertFalse(should_use_rag("武汉一日游，预算200，想拍照和吃本地美食"))

    def test_fact_question_can_use_rag(self):
        self.assertTrue(should_use_rag("黄鹤楼门票多少钱，开放到几点"))


if __name__ == "__main__":
    unittest.main()
