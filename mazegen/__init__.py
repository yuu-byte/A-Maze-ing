"""迷路生成と最短経路を提供する、標準ライブラリだけのパッケージ。"""

from collections import deque
from random import Random
from typing import Iterator

Point = tuple[int, int]
NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8
ALL_WALLS = NORTH | EAST | SOUTH | WEST

# x の変化量、y の変化量、経路の文字、自分の壁、隣の壁
DIRECTIONS = (
    (0, -1, "N", NORTH, SOUTH),
    (1, 0, "E", EAST, WEST),
    (0, 1, "S", SOUTH, NORTH),
    (-1, 0, "W", WEST, EAST),
)

# 課題書の表示例と同じ形。# は四方を閉じるマス、. は通路。
PATTERN = (
    "#...###",
    "#.....#",
    "###.###",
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
        # 中央に置ければ、他の候補を全て並べる必要はない。
        center = (last_col // 2, last_row // 2)
        if last_col >= 2 and last_row >= 2:
            cells = self._pattern_at(*center)
            if cells.isdisjoint(protected):
                return cells
        # 42 の周囲を一周できる位置を優先し、狭い盤面では端も試す。
        origins = sorted(
            ((x, y) for y in range(last_row + 1) for x in range(last_col + 1)),
            key=lambda p: (
                p[0] in (0, last_col) or p[1] in (0, last_row),
                abs(p[0] - last_col // 2) + abs(p[1] - last_row // 2),
            ),
        )
        for left, top in origins:
            cells = self._pattern_at(left, top)
            if not cells.isdisjoint(protected):
                continue
            has_margin = 0 < left < last_col and 0 < top < last_row
            if has_margin or self._pattern_fits(cells):
                return cells
        return frozenset()

    def _pattern_at(self, left: int, top: int) -> frozenset[Point]:
        """図形の左上を (left, top) に合わせ、閉鎖マスの座標を返す。"""
        return frozenset(
            (left + x, top + y)
            for y, row in enumerate(PATTERN)
            for x, mark in enumerate(row)
            if mark == "#"
        )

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

    def _carve(
        self, point: Point, neighbor: Point, wall: int, opposite: int
    ) -> None:
        """共有する壁を両側のマスから同時に取り除く。"""
        x, y = point
        nx, ny = neighbor
        self.grid[y][x] &= ~wall
        self.grid[ny][nx] &= ~opposite

    def _make_tree(self) -> None:
        """スタックを使ったランダムな深さ優先探索で通路を作る。"""
        visited = {self.entry}
        stack = [self.entry]
        while stack:
            point = stack[-1]
            choices = [
                (other, wall, opposite)
                for other, _, wall, opposite in self._neighbors(point)
                if other not in visited
            ]
            if not choices:
                stack.pop()
                continue
            # 未訪問マスへの壁だけ開けると、ループはできない。
            other, wall, opposite = self._random.choice(choices)
            self._carve(point, other, wall, opposite)
            visited.add(other)
            stack.append(other)

    def _is_empty_3x3(self, left: int, top: int) -> bool:
        """3×3 の中に東向き6枚、南向き6枚の壁が1枚もないか調べる。"""
        for y in range(top, top + 3):
            for x in range(left, left + 3):
                walls = self.grid[y][x]
                if x < left + 2 and walls & EAST:
                    return False
                if y < top + 2 and walls & SOUTH:
                    return False
        return True

    def _creates_open_area(self, x: int, y: int) -> bool:
        """壁を開けたマスを含む 3×3 だけ調べる。"""
        for top in range(max(0, y - 2), min(y, self.height - 3) + 1):
            for left in range(max(0, x - 2), min(x, self.width - 3) + 1):
                if self._is_empty_3x3(left, top):
                    return True
        return False

    def _add_loop(self, point: Point) -> bool:
        """壁を1枚開ける。広すぎる空間ができたら元に戻して別の壁を試す。"""
        x, y = point
        choices = list(self._neighbors(point))
        self._random.shuffle(choices)
        for neighbor, _, wall, opposite in choices:
            if not self.grid[y][x] & wall:
                continue
            self._carve(point, neighbor, wall, opposite)
            if not self._creates_open_area(x, y):
                return True
            nx, ny = neighbor
            self.grid[y][x] |= wall
            self.grid[ny][nx] |= opposite
        return False

    def _make_playable(self) -> bool:
        """行き止まりを減らし、独立したループを2つ以上作る。"""
        cells = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in self.pattern
        ]
        self._random.shuffle(cells)
        loops = 0
        # 壁が3枚あるマスには出口が1つしかない。
        for x, y in cells:
            if self.grid[y][x].bit_count() == 3 and self._add_loop((x, y)):
                loops += 1

        # 小さい迷路では、行き止まり以外の壁も開ける必要がある。
        for point in cells:
            if loops >= 2:
                break
            if self._add_loop(point):
                loops += 1

        dead_ends = sum(self.grid[y][x].bit_count() == 3 for x, y in cells)
        return loops >= 2 and dead_ends <= 2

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
        # ループ追加で条件を満たせない場合だけ、別の木でやり直す。
        for _ in range(20):
            self.grid = [[ALL_WALLS] * self.width for _ in range(self.height)]
            self._make_tree()
            if not self.perfect and not self._make_playable():
                continue
            self.solution = self._shortest_path()
            return
        self.grid = previous_grid
        raise ValueError("指定のサイズで遊べる迷路を生成できませんでした。")
