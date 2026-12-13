"""設定ファイルを読み、迷路の保存とターミナル表示を行う。"""

import argparse
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from mazegen import DIRECTIONS, MazeGenerator, Point

REQUIRED_KEYS = {"WIDTH", "HEIGHT", "ENTRY", "EXIT", "OUTPUT_FILE", "PERFECT"}
COLORS = ("", "\033[36m", "\033[33m", "\033[35m")


def read_config(path: Path) -> tuple[MazeGenerator, Path]:
    """KEY=VALUE を検証し、生成器と出力先を返す。"""
    values: dict[str, str] = {}
    with path.open(encoding="utf-8") as config:
        for number, raw_line in enumerate(config, 1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            key, separator, value = (
                part.strip() for part in line.partition("=")
            )
            if not separator or not key or not value:
                raise ValueError(f"設定の {number} 行目は KEY=VALUE が必要です。")
            if key not in REQUIRED_KEYS and key != "SEED":
                raise ValueError(f"設定の {number} 行目に未知のキー {key} があります。")
            if key in values:
                raise ValueError(f"設定の {number} 行目で {key} が重複しています。")
            values[key] = value

    missing = REQUIRED_KEYS - values.keys()
    if missing:
        raise ValueError(f"設定が不足しています: {', '.join(sorted(missing))}")
    perfect = values["PERFECT"].lower()
    if perfect not in ("true", "false"):
        raise ValueError("PERFECT は True または False にしてください。")
    output = Path(values["OUTPUT_FILE"])
    if path.resolve() == output.resolve():
        raise ValueError("OUTPUT_FILE は設定ファイルと別のパスにしてください。")
    seed = read_integer(values["SEED"], "SEED") if "SEED" in values else None
    maze = MazeGenerator(
        read_integer(values["WIDTH"], "WIDTH"),
        read_integer(values["HEIGHT"], "HEIGHT"),
        read_point(values["ENTRY"], "ENTRY"),
        read_point(values["EXIT"], "EXIT"),
        perfect=perfect == "true",
        seed=seed,
    )
    return maze, output


def read_integer(value: str, key: str) -> int:
    """設定値を整数に変換し、不正な値にはキー名を付けて報告する。"""
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{key} は整数にしてください。") from error


def read_point(value: str, key: str) -> Point:
    """カンマ区切りの座標を整数の組に変換する。"""
    coordinates = value.split(",")
    if len(coordinates) != 2:
        raise ValueError(f"{key} は x,y の形式で指定してください。")
    return read_integer(coordinates[0], key), read_integer(coordinates[1], key)


def save_maze(maze: MazeGenerator, output: Path) -> None:
    """壁を16進数で書き、空行の後に座標と最短経路を出力する。"""
    temporary = None
    try:
        # 書き込みが完了してから差し替え、途中のファイルを残さない。
        with NamedTemporaryFile(
            mode="w", encoding="ascii", newline="\n", dir=output.parent,
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            for row in maze.grid:
                stream.write("".join(f"{walls:X}" for walls in row) + "\n")
            ex, ey = maze.entry
            gx, gy = maze.exit
            stream.write(f"\n{ex},{ey}\n{gx},{gy}\n{maze.solution}\n")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def render(maze: MazeGenerator, show_path: bool, color: str) -> str:
    """壁、42、出入口、任意の最短経路を ASCII で描く。"""
    width, height = maze.width, maze.height
    # マスの中心は奇数行・4列ごと。壁とは別の座標に文字を描く。
    canvas = [[" "] * (4 * width + 1) for _ in range(2 * height + 1)]
    for y, row in enumerate(maze.grid):
        for x, walls in enumerate(row):
            left, top = 4 * x, 2 * y
            if walls & 1:
                canvas[top][left:left + 5] = "+---+"
            if walls & 8:
                canvas[top + 1][left] = "|"
            if x == width - 1:
                canvas[top + 1][left + 4] = "|"
            if y == height - 1:
                canvas[top + 2][left:left + 5] = "+---+"
    # 横壁がない交点でも、上下の縦壁が途切れないようにつなぐ。
    for top in range(2, 2 * height, 2):
        for left in range(0, 4 * width + 1, 4):
            if canvas[top][left] == " " and (
                canvas[top - 1][left] == "|" or canvas[top + 1][left] == "|"
            ):
                canvas[top][left] = "+"
    for x, y in maze.pattern:
        canvas[2 * y + 1][4 * x + 1:4 * x + 4] = "###"

    if show_path:
        steps = {letter: (dx, dy) for dx, dy, letter, _, _ in DIRECTIONS}
        x, y = maze.entry
        for step in maze.solution:
            dx, dy = steps[step]
            # 隣のマスの中心まで、壁の開口も含めて経路をつなぐ。
            distance = 4 if dx else 2
            for offset in range(1, distance + 1):
                canvas[2 * y + 1 + dy * offset][4 * x + 2 + dx * offset] = "."
            x, y = x + dx, y + dy

    for (x, y), marker in ((maze.entry, "S"), (maze.exit, "E")):
        canvas[2 * y + 1][4 * x + 2] = marker
    if color:
        for line in canvas:
            for index, char in enumerate(line):
                if char in "+-|":
                    line[index] = f"{color}{char}\033[0m"
    return "\n".join("".join(line) for line in canvas)


def run(maze: MazeGenerator, output: Path) -> None:
    """生成・保存・表示の後、入力に応じて表示や迷路を更新する。"""
    if not maze.pattern:
        print("警告: 42 を配置できる領域がないため省略します。", file=sys.stderr)
    maze.generate()
    save_maze(maze, output)
    show_path = False
    color_index = 0
    while True:
        print(render(maze, show_path, COLORS[color_index]))
        print("S: 入口  E: 出口  #: 42  .: 最短経路")
        while True:
            try:
                choice = input("[R] 再生成  [P] 経路  [C] 壁の色  [Q] 終了 > ")
            except EOFError:
                return
            choice = choice.strip().lower()
            if choice == "q":
                return
            if choice == "r":
                maze.generate()
                save_maze(maze, output)
                break
            if choice == "p":
                show_path = not show_path
                break
            if choice == "c":
                color_index = (color_index + 1) % len(COLORS)
                break
            print("R、P、C、Q のいずれかを入力してください。")


def main() -> int:
    """コマンドライン引数を読み、処理結果を終了コードで返す。"""
    parser = argparse.ArgumentParser(description="迷路を生成して表示します。")
    parser.add_argument("config", type=Path, help="KEY=VALUE 形式の設定ファイル")
    args = parser.parse_args()
    try:
        maze, output = read_config(args.config)
        run(maze, output)
    except (
        OSError, ValueError, RuntimeError, OverflowError, MemoryError
    ) as error:
        print(f"エラー: {error or '迷路を処理できませんでした。'}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n中断しました。", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
