# mazegen

Python 3.10 以降向けの迷路生成パッケージです。実行時の外部依存はありません。

```sh
python3 -m pip install ./mazegen-1.0.0-py3-none-any.whl
```

```python
from mazegen import MazeGenerator

maze = MazeGenerator(
    width=20, height=15, entry=(0, 0), exit=(19, 14),
    perfect=True, seed=42,
)
maze.generate()
print(maze.grid[0][0])
print(maze.solution)
```

- 座標は左上を原点とする `(x, y)`。入口の既定値は左上、出口の既定値は右下です。
- `perfect=True` ではループのない迷路を、既定の `False` ではループのある迷路を生成します。
- `seed` に整数を渡すと、同じ設定とシードで生成を繰り返したとき、同じ順番で迷路が得られます。省略時は毎回異なる乱数列で初期化します。
- `grid[y][x]` は壁のビットマスクです。北が `1`、東が `2`、南が `4`、西が `8` で、立っているビットが閉じた壁です。
- `solution` は入口から出口への最短経路を `N`、`E`、`S`、`W` で表した文字列です。
- `pattern` は「42」を作る閉鎖マスの座標集合です。配置できる領域が足りない場合は空です。
- サイズや座標が不正な場合や、指定条件を満たす迷路を作れない場合は `ValueError` が発生します。
