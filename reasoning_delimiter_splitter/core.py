"""Real-time incremental splitter for reasoning, tool-call, and user prose channels."""
from dataclasses import dataclass
from typing import Dict, List, Optional


class Channel:
    REASONING = "reasoning"
    TOOL_CALL = "tool_call"
    PROSE = "prose"


@dataclass(frozen=True)
class DelimiterRule:
    channel: str
    open_tag: str
    close_tag: str


@dataclass
class ChannelDelta:
    channel: str
    text: str


DEFAULT_RULES = [
    DelimiterRule(Channel.REASONING, "<think>", "</think>"),
    DelimiterRule(Channel.REASONING, "<thought>", "</thought>"),
    DelimiterRule(Channel.TOOL_CALL, "<tool_call>", "</tool_call>"),
]


class ReasoningDelimiterSplitter:
    """Splits live LLM token streams into typed channels with prefix-holdback tag safety."""

    def __init__(
        self,
        rules: Optional[List[DelimiterRule]] = None,
        initial_channel: str = Channel.PROSE,
        implicit_close_tag: Optional[str] = None,
    ):
        self.rules = list(rules) if rules is not None else list(DEFAULT_RULES)
        if not self.rules:
            raise ValueError("At least one DelimiterRule is required")
        self.current_channel = initial_channel
        self._active_close_tag: Optional[str] = implicit_close_tag
        self._buffer = ""
        self.totals: Dict[str, str] = {
            Channel.REASONING: "",
            Channel.TOOL_CALL: "",
            Channel.PROSE: "",
        }

    def _emit(self, out: List[ChannelDelta], channel: str, text: str) -> None:
        if not text:
            return
        self.totals[channel] = self.totals.get(channel, "") + text
        if out and out[-1].channel == channel:
            out[-1].text += text
        else:
            out.append(ChannelDelta(channel=channel, text=text))

    def _longest_prefix_hold(self, buf: str, tags: List[str]) -> int:
        """Returns length of suffix of buf that matches a strict prefix of any tag."""
        max_hold = 0
        for tag in tags:
            limit = min(len(buf), len(tag) - 1)
            for k in range(limit, 0, -1):
                if buf.endswith(tag[:k]) and k > max_hold:
                    max_hold = k
                    break
        return max_hold

    def feed(self, chunk: str) -> List[ChannelDelta]:
        self._buffer += chunk
        out: List[ChannelDelta] = []

        while self._buffer:
            if self._active_close_tag is not None:
                ctag = self._active_close_tag
                idx = self._buffer.find(ctag)
                if idx != -1:
                    self._emit(out, self.current_channel, self._buffer[:idx])
                    self._buffer = self._buffer[idx + len(ctag):]
                    self.current_channel = Channel.PROSE
                    self._active_close_tag = None
                    continue
                hold = self._longest_prefix_hold(self._buffer, [ctag])
                safe_len = len(self._buffer) - hold
                if safe_len > 0:
                    self._emit(out, self.current_channel, self._buffer[:safe_len])
                    self._buffer = self._buffer[safe_len:]
                break
            else:
                # In prose mode: look for earliest open tag
                best_idx = -1
                best_rule: Optional[DelimiterRule] = None
                for rule in self.rules:
                    pos = self._buffer.find(rule.open_tag)
                    if pos != -1 and (best_idx == -1 or pos < best_idx):
                        best_idx = pos
                        best_rule = rule
                if best_rule is not None:
                    self._emit(out, Channel.PROSE, self._buffer[:best_idx])
                    self._buffer = self._buffer[best_idx + len(best_rule.open_tag):]
                    self.current_channel = best_rule.channel
                    self._active_close_tag = best_rule.close_tag
                    continue
                open_tags = [r.open_tag for r in self.rules]
                hold = self._longest_prefix_hold(self._buffer, open_tags)
                safe_len = len(self._buffer) - hold
                if safe_len > 0:
                    self._emit(out, Channel.PROSE, self._buffer[:safe_len])
                    self._buffer = self._buffer[safe_len:]
                break

        return out

    def flush(self) -> List[ChannelDelta]:
        out: List[ChannelDelta] = []
        if self._buffer:
            self._emit(out, self.current_channel, self._buffer)
            self._buffer = ""
        return out
