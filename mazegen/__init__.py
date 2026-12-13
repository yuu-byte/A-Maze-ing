"""迷路生成と最短経路を提供する、標準ライブラリだけのパッケージ。"""

from collections import deque
from random import Random
from typing import Iterator

Point = tuple[int, int]
DIRECTIONS = (
    (0, -1, "N", 1, 4),
    (1, 0, "E", 2, 8),
    (0, 1, "S", 4, 1),
    (-1, 0, "W", 8, 2),
)
ALL_WALLS = 15
PATTERN = (
    "#.#.###",
    "#.#...#",
    "###.#.#",
    "..#.#..",
    "..#.###",
)


class MazeGenerator:
    """指定サイズと設定から迷路を作る。

    entry と exit は左上を (0, 0) とする (x, y)。
    同じ seed のインスタンスは同じ順番で迷路を生成する。
    generate() 後は grid、solution、pattern で結果を参照できる。
    """

    def __init__(
        self,
        width: int,
        height: int,
        entry: Point = (0, 0),
        exit: Point | None = None,
        *,
        perfect: bool = False,
        seed: int | None = None,
    ) -> None:
        """サイズと出入口を検証し、乱数生成器を初期化する。"""
        if width < 1 or height < 1:
            raise ValueError("WIDTH と HEIGHT は正の整数にしてください。")
        self.width = width
        self.height = height
        self.entry = entry
        self.exit = (width - 1, height - 1) if exit is None else exit
        if not all(self._inside(point) for point in (self.entry, self.exit)):
            raise ValueError("ENTRY と EXIT は迷路の範囲内にしてください。")
        if self.entry == self.exit:
            raise ValueError("ENTRY と EXIT は別のマスにしてください。")
        # 長方形の全ての壁を開けたときの独立したループ数。
        if not perfect and (width - 1) * (height - 1) < 2:
            raise ValueError("PERFECT=False には独立したループが2つ必要です。")

        self.perfect = perfect
        self._random = Random(seed)
        self.grid: list[list[int]] = []
        self.solution = ""
        self.pattern: frozenset[Point] = self._place_pattern()

    def _inside(self, point: Point) -> bool:
        """座標が盤面の内側なら True を返す。"""
        x, y = point
        return 0 <= x < self.width and 0 <= y < self.height

    def _place_pattern(self) -> frozenset[Point]:
        """出入口と中央をふさがない位置に 42 を置く。"""
        pattern_width, pattern_height = len(PATTERN[0]), len(PATTERN)
        last_col = self.width - pattern_width
        last_row = self.height - pattern_height
        if last_col < 0 or last_row < 0:
            return frozenset()
        protected = {self.entry, self.exit}
        if not self.perfect:
            protected.update({
                (self.width // 2, self.height // 2),
                (0, 0), (0, self.height - 1),
                (self.width - 1, 0), (self.width - 1, self.height - 1),
            })
        # 42 の周囲を一周できる位置を優先し、狭い盤面では端も試す。
        origins = sorted(
            ((x, y) for y in range(last_row + 1) for x in range(last_col + 1)),
            key=lambda p: (
                p[0] in (0, last_col) or p[1] in (0, last_row),
                abs(p[0] - last_col // 2) + abs(p[1] - last_row // 2),
            ),
        )
        for left, top in origins:
            cells = frozenset(
                (left + x, top + y)
                for y, row in enumerate(PATTERN)
                for x, mark in enumerate(row)
                if mark == "#"
            )
            if not cells.isdisjoint(protected):
                continue
            has_margin = 0 < left < last_col and 0 < top < last_row
            if has_margin or self._pattern_fits(cells):
                return cells
        return frozenset()

    def _pattern_fits(self, blocked: frozenset[Point]) -> bool:
        """端に寄せた 42 が通路を分断しないか、壁を開ける前に調べる。"""
        visited = {self.entry}
        stack = [self.entry]
        degree_sum = 0
        forced_dead_ends = 0
        while stack:
            x, y = stack.pop()
            degree = 0
            for dx, dy, _, _, _ in DIRECTIONS:
                neighbor = x + dx, y + dy
                if not self._inside(neighbor) or neighbor in blocked:
                    continue
                degree += 1
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
            degree_sum += degree
            forced_dead_ends += degree == 1
        if len(visited) != self.width * self.height - len(blocked):
            return False
        # 全ての共有壁を開けても要件を満たせない配置は使えない。
        possible_loops = degree_sum // 2 - len(visited) + 1
        return self.perfect or (possible_loops >= 2 and forced_dead_ends <= 2)

    def _neighbors(
        self, point: Point
    ) -> Iterator[tuple[Point, str, int, int]]:
        """盤面内にあり、42 を構成しない隣のマスを列挙する。"""
        x, y = point
        for dx, dy, letter, wall, opposite in DIRECTIONS:
            neighbor = x + dx, y + dy
            if self._inside(neighbor) and neighbor not in self.pattern:
                yield neighbor, letter, wall, opposite

    def _carve(self, point: Point, neighbor: Point, a: int, b: int) -> None:
        """共有する壁を両側のマスから同時に取り除く。"""
        x, y = point
        nx, ny = neighbor
        self.grid[y][x] &= ~a
        self.grid[ny][nx] &= ~b

    def _make_tree(self) -> None:
        """スタックを使ったランダムな深さ優先探索で通路を作る。"""
        visited = {self.entry}
        stack = [self.entry]
        while stack:
            point = stack[-1]
            choices = [
                (other, a, b)
                for other, _, a, b in self._neighbors(point)
                if other not in visited
            ]
            if not choices:
                stack.pop()
                continue
            # 未訪問マスへの壁だけ開けると、ループはできない。
            other, a, b = self._random.choice(choices)
            self._carve(point, other, a, b)
            visited.add(other)
            stack.append(other)

    def _opens_square(self, point: Point, other: Point) -> bool:
        """共有壁を開けると内部に壁のない 3×3 ができるか調べる。"""
        x, y = point
        nx, ny = other
        # 変化し得るのは、開けた壁の両側を含む 3×3 だけ。
        first_col = max(0, max(x, nx) - 2)
        last_col = min(x, nx, self.width - 3)
        for left in range(first_col, last_col + 1):
            for top in range(
                max(0, max(y, ny) - 2), min(y, ny, self.height - 3) + 1
            ):
                if all(
                    (
                        col == left + 2
                        or not self.grid[row][col] & 2
                    ) and (
                        row == top + 2
                        or not self.grid[row][col] & 4
                    )
                    for row in range(top, top + 3)
                    for col in range(left, left + 3)
                ):
                    return True
        return False

    def _add_loops(self) -> tuple[int, int]:
        """行き止まりを優先して壁を開け、ループ数と行き止まり数を返す。"""
        cells = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in self.pattern
        ]
        self._random.shuffle(cells)
        loops = 0
        # 壁が3枚あるマスは行き止まり。先にその出口を増やす。
        for dead_ends_only in (True, False):
            if not dead_ends_only and loops >= 2:
                break
            for x, y in cells:
                if dead_ends_only and self.grid[y][x].bit_count() != 3:
                    continue
                choices = list(self._neighbors((x, y)))
                self._random.shuffle(choices)
                for (nx, ny), _, a, b in choices:
                    if not self.grid[y][x] & a:
                        continue
                    self._carve((x, y), (nx, ny), a, b)
                    if self._opens_square((x, y), (nx, ny)):
                        self.grid[y][x] |= a
                        self.grid[ny][nx] |= b
                        continue
                    # 全マスがつながっているので、壁1枚で1ループ増える。
                    loops += 1
                    if dead_ends_only or loops >= 2:
                        break
                if not dead_ends_only and loops >= 2:
                    break
        return loops, sum(self.grid[y][x].bit_count() == 3 for x, y in cells)

    def _shortest_path(self) -> str:
        """幅優先探索で見つかった最短経路を方角の文字列で返す。"""
        queue = deque([self.entry])
        parents: dict[Point, tuple[Point, str] | None] = {self.entry: None}
        while queue:
            point = queue.popleft()
            if point == self.exit:
                break
            x, y = point
            for neighbor, letter, wall, _ in self._neighbors(point):
                if self.grid[y][x] & wall or neighbor in parents:
                    continue
                parents[neighbor] = point, letter
                queue.append(neighbor)
        # 出口から親をたどると逆順になるので、入口からの順に直す。
        steps = []
        point = self.exit
        parent = parents[point]
        while parent is not None:
            point, letter = parent
            steps.append(letter)
            parent = parents[point]
        return "".join(reversed(steps))

    def generate(self) -> None:
        """新しい迷路を生成し、grid と solution を更新する。"""
        previous_grid = self.grid
        best_grid = None
        fewest_dead_ends = 3
        # 非完全迷路は、行き止まりの少ない盤面を得るために作り直せる。
        for _ in range(1 if self.perfect else 20):
            self.grid = [[ALL_WALLS] * self.width for _ in range(self.height)]
            self._make_tree()
            if self.perfect:
                best_grid = self.grid
                break
            loops, dead_ends = self._add_loops()
            if loops >= 2 and dead_ends < fewest_dead_ends:
                best_grid = self.grid
                fewest_dead_ends = dead_ends
                if dead_ends == 0:
                    break
        if best_grid is None:
            self.grid = previous_grid
            raise ValueError("指定のサイズで遊べる迷路を生成できませんでした。")
        self.grid = best_grid
        self.solution = self._shortest_path()
