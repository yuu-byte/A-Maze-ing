"""設定ファイルを読み、迷路の保存とターミナル表示を行う。"""

import argparse
from pathlib import Path
from shutil import get_terminal_size
import sys
from tempfile import NamedTemporaryFile

from mazegen import DIRECTIONS, EAST, NORTH, SOUTH, WEST, MazeGenerator, Point

REQUIRED_KEYS = {"WIDTH", "HEIGHT", "ENTRY", "EXIT", "OUTPUT_FILE", "PERFECT"}
WALL_COLORS = (106, 107, 104)  # ANSI 背景色（水色、白、青）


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


def draw_walls(maze: MazeGenerator) -> list[list[str]]:
    """マスの中心を奇数行・奇数列に置き、その上下左右に壁を描く。"""
    canvas = [
        [" "] * (2 * maze.width + 1) for _ in range(2 * maze.height + 1)
    ]
    for y, row in enumerate(maze.grid):
        for x, walls in enumerate(row):
            col, line = 2 * x + 1, 2 * y + 1
            if walls & NORTH:
                canvas[line - 1][col - 1:col + 2] = "+-+"
            if walls & SOUTH:
                canvas[line + 1][col - 1:col + 2] = "+-+"
            if walls & WEST:
                canvas[line - 1][col - 1] = "+"
                canvas[line][col - 1] = "|"
                canvas[line + 1][col - 1] = "+"
            if walls & EAST:
                canvas[line - 1][col + 1] = "+"
                canvas[line][col + 1] = "|"
                canvas[line + 1][col + 1] = "+"
    return canvas


def draw_path(maze: MazeGenerator, canvas: list[list[str]]) -> None:
    """1歩ごとに、壁の開口と次のマスの中心に点を打つ。"""
    steps = {letter: (dx, dy) for dx, dy, letter, _, _ in DIRECTIONS}
    x, y = maze.entry
    col, line = 2 * x + 1, 2 * y + 1
    for step in maze.solution:
        dx, dy = steps[step]
        canvas[line + dy][col + dx] = "."
        col += 2 * dx
        line += 2 * dy
        canvas[line][col] = "."


def render(maze: MazeGenerator, show_path: bool) -> str:
    """壁に 42、最短経路、出入口を重ねて ASCII の盤面を返す。"""
    canvas = draw_walls(maze)
    # 閉鎖マスは壁まで塗り、隣り合う # がつながるようにする。
    for x, y in maze.pattern:
        for row in range(2 * y, 2 * y + 3):
            canvas[row][2 * x:2 * x + 3] = "###"
    if show_path:
        draw_path(maze, canvas)
    for (x, y), marker in ((maze.entry, "S"), (maze.exit, "E")):
        canvas[2 * y + 1][2 * x + 1] = marker
    return "\n".join("".join(line) for line in canvas)


def colorize(board: str, wall_color: int, width: int) -> str:
    """盤面の各記号を、背景色を付けた幅 1 列または 2 列の表示に変える。"""
    space = " " * width
    wall = f"\033[{wall_color}m{space}"
    tiles = str.maketrans({
        "+": wall, "-": wall, "|": wall,
        " ": f"\033[40m{space}",
        "#": f"\033[105m{space}",
        "S": "\033[30;102m" + "S".ljust(width),
        "E": "\033[30;101m" + "E".ljust(width),
        ".": "\033[30;103m" + ".".ljust(width),
        "\n": "\033[0m\n",
    })
    return board.translate(tiles) + "\033[0m"


def display(maze: MazeGenerator, show_path: bool, wall_color: int) -> None:
    """端末では同じ位置に再描画し、リダイレクト時は ASCII のまま出力する。"""
    board = render(maze, show_path)
    if sys.stdout.isatty():
        columns = get_terminal_size().columns
        minimum = 2 * maze.width + 1
        # 端末の文字は縦長なので、余裕があれば横 2 列で正方形に近づける。
        width = 2 if columns >= 2 * minimum else 1
        board = colorize(board, wall_color, width)
        print("\033[2J\033[H", end="", flush=True)
        if columns < minimum:
            print(f"警告: 迷路の表示には横 {minimum} 列が必要です。", file=sys.stderr)
    if not maze.pattern:
        print("警告: 42 を配置できる領域がないため省略します。", file=sys.stderr)
    print(board)
    print("S 入口  E 出口  . 最短経路  42 閉鎖マス")


def read_command() -> str:
    """有効な操作を1つ読み取る。入力が終わったら終了する。"""
    while True:
        try:
            choice = input("[R]再生成 [P]経路 [C]壁色 [Q]終了 > ")
        except EOFError:
            return "q"
        choice = choice.strip().lower()
        if choice in ("r", "p", "c", "q"):
            return choice
        print("R、P、C、Q のいずれかを入力してください。")


def run(maze: MazeGenerator, output: Path) -> None:
    """生成時だけ保存し、経路と色の変更時は同じ迷路を描き直す。"""
    maze.generate()
    save_maze(maze, output)
    show_path = False
    color_index = 0
    while True:
        display(maze, show_path, WALL_COLORS[color_index])
        choice = read_command()
        if choice == "q":
            return
        if choice == "r":
            maze.generate()
            save_maze(maze, output)
        elif choice == "p":
            show_path = not show_path
        elif choice == "c":
            color_index = (color_index + 1) % len(WALL_COLORS)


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
