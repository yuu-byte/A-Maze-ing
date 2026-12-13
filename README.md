*This project has been created as part of the 42 curriculum by mterada, yuito.*

## Description

A-Maze-ing は、設定ファイルから迷路を生成し、端末に描画する Python プログラムです。壁の配置と入口から出口までの最短経路をテキストファイルに保存します。ループのない完全迷路と、追いかけっこに使えるループ付きの迷路を生成できます。

## Instructions

Python 3.10 以降が必要です。生成と端末での実行には標準ライブラリを使います。

```sh
python3 a_maze_ing.py config.txt
```

既定の 20×15 マスは端末で横 41 文字、縦 31 行になります。端末の幅は `2 × WIDTH + 1` 列以上にしてください。

端末では `R` で再生成してファイルを更新、`P` で最短経路を表示・非表示、`C` で壁の色を切り替え、`Q` で終了します。`S` が入口、`E` が出口、`#` が「42」、`.` が最短経路です。

```sh
python3 -m venv .venv
. .venv/bin/activate
make install
make run            # CONFIG=別の設定.txt を指定可能
make debug
make lint
make lint-strict
make package        # リポジトリ直下に wheel を生成
make clean
```

### 設定ファイル

UTF-8 のテキストで、1 行に `KEY=VALUE` を 1 組書きます。空行と `#` で始まる行は読み飛ばします。キー名の前後の空白は無視されます。

| キー | 必須 | 形式と意味 |
| --- | --- | --- |
| `WIDTH` | はい | 正の整数。横方向のマス数 |
| `HEIGHT` | はい | 正の整数。縦方向のマス数 |
| `ENTRY` | はい | 入口の `x,y` 座標 |
| `EXIT` | はい | 出口の `x,y` 座標。入口と別のマス |
| `OUTPUT_FILE` | はい | 出力パス。相対パスは実行時の作業ディレクトリが基準 |
| `PERFECT` | はい | `True` は完全迷路、`False` はループ付き迷路 |
| `SEED` | 任意 | 乱数シード。任意の整数 |

座標の原点は左上です。「42」は横 7 マス・縦 5 マスの図形です。周囲に通路を確保できる位置を優先し、盤面の端に置く場合は通路が分断されないことを確認します。出入口などを避けて収まる場所がない場合は、警告を出して「42」を省略します。ループ付き迷路には、少なくとも独立したループを 2 つ作れるサイズが必要です。

出力の先頭は迷路の各行です。1 マスを 16 進数 1 桁で表し、下位ビットから北・東・南・西の閉じた壁を記録します。空行を 1 行挟んで入口座標、出口座標、最短経路を 1 行ずつ書きます。

### コードの読み方

まず `a_maze_ing.py` の `run()` で「生成 → 保存 → 表示 → 入力」の流れを追えます。`P` と `C` は表示だけを変え、`R` は新しい迷路を作って保存します。

迷路のデータは `mazegen/__init__.py` の `MazeGenerator` が管理します。例えば `grid[2][3]` は左から 4 番目、上から 3 番目のマスです。東に進むには、このマスの東壁と、右隣のマスの西壁を同時に取り除きます。この処理を `_carve()` にまとめています。

端末では、マスの中心と中心の間に壁を描く場所を 1 文字分取ります。例えば入口から右に 2 歩進む経路は `S...E` です。中央の点が途中のマス、左右の点が壁の開口です。

### アルゴリズム

1. `_place_pattern()` で「42」の位置を決めます。下の `#` は四方が壁のマス、`.` は通路です。ループ付きでは四隅と中央も通路として残します。

   ```text
   #...###
   #.....#
   ###.###
   ..#.#..
   ..#.###
   ```

2. `_make_tree()` では全ての壁が閉じた状態から始めます。入口からランダムに未訪問の隣接マスを選び、共有する壁を両側から取り除きます。進めなくなったら、スタックを使って分岐まで戻ります。未訪問のマスだけに進むため、すべての通路がつながった木になります。
3. `PERFECT=False` の場合だけ、`_make_playable()` で行き止まりを優先して共有壁を開けます。壁を 1 枚開けると独立したループが 1 つ増えます。内部に壁のない 3×3 の領域ができる場合は、その壁を閉じ直します。行き止まりが 3 か所以上なら作り直します。「42」がある場合は「2」の上下のくぼみに 1 か所ずつ残ります。
4. `_shortest_path()` では幅優先探索で入口から近い順に調べ、出口から親を逆にたどって最短経路を復元します。

深さ優先探索を選んだのは、スタックと訪問済みの集合で、すべての通路をループなしにつなげられるためです。同じ土台から、壁を追加で数枚取り除くだけでループ付き迷路を構成できます。

### 再利用

`mazegen` は生成と最短経路の取得を担当します。配布ファイルはリポジトリ直下にあります。

```sh
python3 -m pip install ./mazegen-1.0.0-py3-none-any.whl
```

```python
from mazegen import MazeGenerator

maze = MazeGenerator(
    20, 15, entry=(0, 0), exit=(19, 14), perfect=True, seed=42,
)
maze.generate()
print(maze.grid[0][0])  # 左上の壁ビットマスク
print(maze.solution)    # N、E、S、W で表した最短経路
```

`generate()` を呼ぶたびに `grid` と `solution` が更新されます。`pattern` には「42」の座標集合が入ります。入口と出口を省略すると、それぞれ左上と右下になります。`seed` は省略でき、指定すると同じ設定から同じ順序で迷路を生成できます。

### 役割と進め方

- 提出時の役割とレビューの記録は、実際のチーム構成に合わせて記載してください。
- 当初は生成、保存、表示の順に進める計画でした。課題のループ付き迷路の制約に合わせて、保存の前に行き止まりと 3×3 領域の検証を追加しました。
- 生成を表示やファイル入出力から分けたことで、迷路の構造を単独で検証できました。今後の改善点は、行き止まりをさらに減らせる「42」の配置を検討することです。
- 開発と検証には Python、Git、Make、flake8、mypy、PyPA build を使いました。

## Resources

- Python のキューと乱数生成器のリファレンス。[collections.deque](https://docs.python.org/3/library/collections.html#collections.deque)・[random.Random](https://docs.python.org/3/library/random.html#random.Random)
- 迷路生成の代表的な手法とグラフの探索。[Maze generation algorithm](https://en.wikipedia.org/wiki/Maze_generation_algorithm)・[Breadth-first search](https://en.wikipedia.org/wiki/Breadth-first_search)
- 配布可能な Python パッケージの作り方。[Python Packaging User Guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/)
- AI は課題 PDF の要件整理、アルゴリズムと構成の設計、実装、日本語コメント、ドキュメント、検証用コードの作成に使用しました。
