"""记忆插件配置：D1 的「决定对象」。配置一改，旧 decision record 就失效（指纹对不上）。

`multi_hop_ratio` 也在这里（规格标「暂定」）—— 调阈值改配置、不改代码，而且会自动让旧记录失效：
在 30% 阈值下做的决定，不该在 50% 阈值下继续有效。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field

TABLES_DEFAULT = ("facts", "cards")
# 重建一致率下限（鲸鲸 P823/P827）：守的是「行和 chunk 对得上」，**不证明抽取质量**；不进配置指纹。
REPLAY_MIN = 0.80


@dataclass(frozen=True)
class MemoryConfig:
    tables: tuple = field(default_factory=lambda: TABLES_DEFAULT)
    fold: bool = True
    multi_field_bm25: bool = False
    multi_hop_ratio: float = 0.30  # 暂定阈值（规格 §1.2，板上拍的）

    def fingerprint(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode()).hexdigest()[:12]


def default_config() -> MemoryConfig:
    return MemoryConfig()
