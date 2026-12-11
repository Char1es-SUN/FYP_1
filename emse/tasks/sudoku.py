"""Sudoku task: randomized generation with uniqueness check, rule verifier.

Difficulty knobs: board size (4 / 6 / 9) and the number of given cells.
Every generated puzzle is checked to have a unique solution, so the reference
grid is the only correct answer and the verifier can compare grids exactly.

The model must output the completed grid as one concatenated digit string after
an "Answer:" line; feedback on failures reports how many cells are correct.
"""

import random
import re
from dataclasses import dataclass

_DIMS = {4: (2, 2), 6: (2, 3), 9: (3, 3)}

SYSTEM_PROMPT_TEMPLATE = (
    "You are a careful Sudoku solver. The puzzle below uses digits 1-{n}; 0 marks an "
    "empty cell. Solve it so that every row, every column and every {br}x{bc} box "
    "contains each digit exactly once. Keep your reasoning brief, then end with a "
    "final line exactly in the form:\n"
    "Answer: <digits>\n"
    "where <digits> is all {n} rows concatenated into a single string of "
    "{nn} digits (no spaces)."
)

ANSWER_RE = re.compile(r"answer\s*[:：]\s*([\d\s]+)", re.IGNORECASE)


@dataclass
class SudokuTask:
    task_id: str
    puzzle: list
    solution: list
    size: int
    system: str

    def prompt_block(self) -> str:
        lines = ["Puzzle (0 = empty):"]
        for row in self.puzzle:
            lines.append(" ".join(str(x) for x in row))
        return "\n".join(lines)

    @property
    def solution_str(self) -> str:
        return "".join(str(d) for row in self.solution for d in row)


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def _box_index(i, j, br, bc, size):
    return (i // br) * (size // bc) + (j // bc)


def _full_grid(rng, size):
    br, bc = _DIMS[size]
    grid = [[0] * size for _ in range(size)]
    rows = [0] * size
    cols = [0] * size
    boxes = [0] * size

    def bt(pos):
        if pos == size * size:
            return True
        i, j = divmod(pos, size)
        b = _box_index(i, j, br, bc, size)
        digits = list(range(1, size + 1))
        rng.shuffle(digits)
        for d in digits:
            bit = 1 << d
            if rows[i] & bit or cols[j] & bit or boxes[b] & bit:
                continue
            grid[i][j] = d
            rows[i] |= bit
            cols[j] |= bit
            boxes[b] |= bit
            if bt(pos + 1):
                return True
            grid[i][j] = 0
            rows[i] &= ~bit
            cols[j] &= ~bit
            boxes[b] &= ~bit
        return False

    bt(0)
    return grid


def _count_solutions(grid, size, limit=2):
    br, bc = _DIMS[size]
    rows = [0] * size
    cols = [0] * size
    boxes = [0] * size
    empties = []
    for i in range(size):
        for j in range(size):
            d = grid[i][j]
            if d:
                bit = 1 << d
                b = _box_index(i, j, br, bc, size)
                if rows[i] & bit or cols[j] & bit or boxes[b] & bit:
                    return 0
                rows[i] |= bit
                cols[j] |= bit
                boxes[b] |= bit
            else:
                empties.append((i, j))
    count = 0

    def bt(k):
        nonlocal count
        if k == len(empties):
            count += 1
            return count >= limit
        i, j = empties[k]
        b = _box_index(i, j, br, bc, size)
        for d in range(1, size + 1):
            bit = 1 << d
            if rows[i] & bit or cols[j] & bit or boxes[b] & bit:
                continue
            rows[i] |= bit
            cols[j] |= bit
            boxes[b] |= bit
            stop = bt(k + 1)
            rows[i] &= ~bit
            cols[j] &= ~bit
            boxes[b] &= ~bit
            if stop:
                return True
        return False

    bt(0)
    return count


def _units(size):
    br, bc = _DIMS[size]
    units = []
    for i in range(size):
        units.append([(i, j) for j in range(size)])          # row
    for j in range(size):
        units.append([(i, j) for i in range(size)])          # column
    for bi in range(0, size, br):
        for bj in range(0, size, bc):
            units.append([(a, b) for a in range(bi, bi + br)
                          for b in range(bj, bj + bc)])
    return units


def grade(puzzle, size):
    """Logical difficulty: can the puzzle be solved by naked/hidden singles alone?"""
    grid = [row[:] for row in puzzle]
    br, bc = _DIMS[size]
    filled = sum(1 for row in grid for d in row if d)
    units = _units(size)

    def candidates(i, j):
        used = set(grid[i])
        used.update(grid[k][j] for k in range(size))
        bi, bj = (i // br) * br, (j // bc) * bc
        for a in range(bi, bi + br):
            for b in range(bj, bj + bc):
                used.add(grid[a][b])
        return set(range(1, size + 1)) - used

    progress = True
    while progress:
        progress = False
        for i in range(size):
            for j in range(size):
                if grid[i][j] == 0:
                    c = candidates(i, j)
                    if len(c) == 1:
                        grid[i][j] = next(iter(c))
                        filled += 1
                        progress = True
        for unit in units:
            for d in range(1, size + 1):
                places = [cell for cell in unit
                          if grid[cell[0]][cell[1]] == 0 and d in candidates(*cell)]
                if len(places) == 1:
                    i, j = places[0]
                    grid[i][j] = d
                    filled += 1
                    progress = True
    return {"solved": filled == size * size, "filled": filled}


def _make_puzzle(rng, size, givens):
    solution = _full_grid(rng, size)
    puzzle = [row[:] for row in solution]
    cells = [(i, j) for i in range(size) for j in range(size)]
    rng.shuffle(cells)
    filled = size * size
    for i, j in cells:
        if filled <= givens:
            break
        saved = puzzle[i][j]
        puzzle[i][j] = 0
        if _count_solutions(puzzle, size, limit=2) != 1:
            puzzle[i][j] = saved
        else:
            filled -= 1
    return puzzle, solution


def generate_task(seed_key, idx, size=9, givens=40, grade_filter=None, easy_ratio=0.0,
                  easy_givens=None, hard_givens=None):
    """Deterministic puzzle for episode #idx; unique solution guaranteed.

    Difficulty mixture: if easy_givens/hard_givens are set, each instance is drawn
    from the easy tier with probability `easy_ratio` (the rest from the hard tier),
    which is the only reliable way to place a strong model in the mid-range zone
    (the givens->difficulty curve is a cliff, not a slope).

    grade_filter="singles": prefer puzzles solvable by singles alone.
    grade_filter="needs_guess": prefer puzzles that cannot be solved by singles
    alone (with probability `easy_ratio` still drawing a singles puzzle).
    """
    size = int(size)
    givens = int(givens)
    if easy_givens is not None and hard_givens is not None:
        r = random.Random(f"mix:{seed_key}:{idx}").random()
        givens = int(easy_givens) if r < float(easy_ratio) else int(hard_givens)
    rng = random.Random(f"sudoku:{seed_key}:{idx}")
    target = None
    if grade_filter:
        r = random.Random(f"gfilter:{seed_key}:{idx}").random()
        want_easy = r < float(easy_ratio)
        target = "singles" if want_easy else "needs_guess"
        if grade_filter == "singles":
            target = "singles"
    puzzle = solution = None
    for _attempt in range(60):
        puzzle, solution = _make_puzzle(rng, size, givens)
        if target is None:
            break
        g = grade(puzzle, size)
        if (target == "singles" and g["solved"]) or \
           (target == "needs_guess" and not g["solved"]):
            break
    br, bc = _DIMS[size]
    system = SYSTEM_PROMPT_TEMPLATE.format(n=size, nn=size * size, br=br, bc=bc)
    return SudokuTask(task_id=f"su-{seed_key}-{idx}", puzzle=puzzle,
                      solution=solution, size=size, system=system)


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def extract_grid(text, n):
    text = text or ""
    candidates = []
    m = ANSWER_RE.findall(text)
    if m:
        candidates.append(m[-1])
    lines = [re.sub(r"\D", "", ln) for ln in text.splitlines()]
    good = [ln for ln in lines if len(ln) == n]
    if len(good) >= n:
        candidates.append("".join(good[-n:]))
    total = re.sub(r"\D", "", text)
    if len(total) >= n * n:
        candidates.append(total)
    for cand in candidates:
        digits = re.sub(r"\D", "", cand)
        if len(digits) == n * n:
            return digits
    return None


def verify(task, output_text):
    pred = extract_grid(output_text, task.size)
    if pred is None:
        return False, "format_error: expected a line 'Answer: <digits>'", None
    target = task.solution_str
    if pred == target:
        return True, "correct", pred
    matches = sum(1 for a, b in zip(pred, target) if a == b)
    return False, f"wrong_grid: {matches}/{task.size * task.size} cells correct", pred
