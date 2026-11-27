"""Tests for Reasoning Delimiter Splitter."""
import unittest
from reasoning_delimiter_splitter.core import Channel, DelimiterRule, ReasoningDelimiterSplitter


class TestReasoningDelimiterSplitter(unittest.TestCase):
    def test_splits_reasoning_tool_and_prose_across_tiny_chunks(self):
        stream = "<thi" + "nk>analyze</th" + 'ink>Hi <tool_call>{"id":1}</tool_' + "call>done"
        splitter = ReasoningDelimiterSplitter()
        deltas = []
        for ch in stream:
            deltas.extend(splitter.feed(ch))
        deltas.extend(splitter.flush())

        self.assertEqual(splitter.totals[Channel.REASONING], "analyze")
        self.assertEqual(splitter.totals[Channel.TOOL_CALL], '{"id":1}')
        self.assertEqual(splitter.totals[Channel.PROSE], "Hi done")
        for d in deltas:
            self.assertNotIn("<think>", d.text)
            self.assertNotIn("</think>", d.text)

    def test_implicit_open_reasoning_mode(self):
        splitter = ReasoningDelimiterSplitter(
            initial_channel=Channel.REASONING,
            implicit_close_tag="</think>",
        )
        d1 = splitter.feed("internal chain</thi")
        self.assertEqual([(d.channel, d.text) for d in d1], [(Channel.REASONING, "internal chain")])
        d2 = splitter.feed("nk>Final answer.")
        d2.extend(splitter.flush())
        self.assertEqual([(d.channel, d.text) for d in d2], [(Channel.PROSE, "Final answer.")])

    def test_false_prefix_flushes_cleanly(self):
        splitter = ReasoningDelimiterSplitter()
        d1 = splitter.feed("2 < 3 and <th")
        self.assertEqual([(d.channel, d.text) for d in d1], [(Channel.PROSE, "2 < 3 and ")])
        d2 = splitter.feed("is is normal")
        d2.extend(splitter.flush())
        self.assertEqual(splitter.totals[Channel.PROSE], "2 < 3 and <this is normal")

    def test_empty_rules_raises_and_custom_rules_work(self):
        with self.assertRaises(ValueError):
            ReasoningDelimiterSplitter(rules=[])
        custom = ReasoningDelimiterSplitter(rules=[DelimiterRule(Channel.REASONING, "[[R]]", "[[/R]]")])
        custom.feed("[[R]]hidden[[/R]]visible")
        custom.flush()
        self.assertEqual(custom.totals[Channel.REASONING], "hidden")
        self.assertEqual(custom.totals[Channel.PROSE], "visible")
