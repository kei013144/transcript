"""ダウンロードと文字起こしで共通の進捗バー。"""

from __future__ import annotations

from tqdm import tqdm


class ProgressBar:
    """累計値を渡して進める進捗バー。無効のときは何も表示しない。"""

    def __init__(
        self,
        desc: str,
        unit: str,
        total: float | None = None,
        unit_scale: bool = False,
        enabled: bool = True,
    ) -> None:
        self._bar = tqdm(
            total=total,
            desc=desc,
            unit=unit,
            unit_scale=unit_scale,
            dynamic_ncols=True,
            leave=False,
            disable=not enabled,
        )

    def __enter__(self) -> ProgressBar:
        return self

    def __exit__(self, *_: object) -> None:
        self._bar.close()

    def advance_to(self, value: float, total: float | None = None) -> None:
        """累計値まで進める。全体量が途中で分かったときは total も更新する。"""
        if total:
            self._bar.total = total
        if value > self._bar.n:
            self._bar.update(value - self._bar.n)

    def complete(self, desc: str | None = None) -> None:
        """最後まで進める。desc を渡すと表示名も切り替える。"""
        if desc:
            self._bar.set_description(desc)
        if self._bar.total:
            self.advance_to(self._bar.total)
