"""Project-wide constants extracted from the monolithic bot logic."""

# ---------------------------------------------------------------------------
# Roles (mirror the ``Role`` / ``Authorization.role_id`` values)
# ---------------------------------------------------------------------------
ROLE_ADMIN = 1
ROLE_DIRECTOR = 2
ROLE_PARTICIPANT = 3

# ---------------------------------------------------------------------------
# Points calculation (type 1 — place in rating)
# ---------------------------------------------------------------------------
PLACE_BASE_POINTS = 100  # points for 1st place
PLACE_STEP = 5  # decrement per place
MAX_PLACE = 30  # places covered by the default points table

# ---------------------------------------------------------------------------
# Points calculation (type 2 — POT/РОТ)
# ---------------------------------------------------------------------------
POT_DIVISOR = 50  # "цифра / 50"

# ---------------------------------------------------------------------------
# Points modes (quiz vs tournament)
# ---------------------------------------------------------------------------
MODE_QUIZ = "quiz"
MODE_TOURNAMENT = "tournament"

# ---------------------------------------------------------------------------
# Points types (director's 1..4 menu)
# ---------------------------------------------------------------------------
POINTS_TYPE_PLACE = "1"
POINTS_TYPE_POT = "2"
POINTS_TYPE_BONUS = "3"
POINTS_TYPE_TRANSFER = "4"
