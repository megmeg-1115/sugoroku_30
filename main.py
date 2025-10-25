import pygame
import random
import math

# -----------------------------
# 基本設定
# -----------------------------
WIDTH, HEIGHT = 820, 540
FPS = 60

# パステル系カラー
BG = (240, 248, 255)
BOARD = (255, 255, 255)
GRID = (220, 230, 245)
PLAYER = (120, 190, 255)
GOAL = (255, 170, 170)
TEXT = (30, 40, 55)
PLUS = (200, 210, 255)
MINUS = (255, 210, 230)
BACK = (210, 210, 210)
WARP = (210, 245, 210)
EXTRA = (215, 210, 245)

# 盤面構成（3段×12列＝36マス）
TILE_COUNT = 36
ROWS = 3
COLS = TILE_COUNT // ROWS
TILE_W = 56
TILE_H = 56
ROW_GAP = 26
BOARD_MARGIN_X = (WIDTH - COLS * TILE_W) // 2
BOARD_MARGIN_Y = 100  # 少し下げて文字かぶり防止

# イベント設定
EVENTS = {
    2:  ("plus", 2),
    5:  ("minus", 1),
    7:  ("warp", 12),
    11: ("extra", 1),
    16: ("plus", 3),
    19: ("minus", 2),
    20: ("back", 0),  # ← スタートに戻るマスを20番に移動
    21: ("warp", 4),
    26: ("plus", 3),
    33: ("extra", 1),
    34: ("plus", 2),
}
GOAL_INDEX = TILE_COUNT - 1

# -----------------------------
# 初期化
# -----------------------------
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("すごろく")
clock = pygame.time.Clock()

def jp_font(size):
    path = pygame.font.match_font('meiryo,ms gothic,arial unicode ms,arial')
    return pygame.font.Font(path, size) if path else pygame.font.SysFont(None, size)

FONT = jp_font(18)
SMALL = jp_font(15)
BIG = jp_font(32)

# -----------------------------
# 便利関数
# -----------------------------
def tile_pos(index: int):
    row = index // COLS
    col = index % COLS
    if row % 2 == 1:
        col = COLS - 1 - col
    x = BOARD_MARGIN_X + col * TILE_W + TILE_W // 2
    y = BOARD_MARGIN_Y + row * (TILE_H + ROW_GAP) + TILE_H // 2
    return x, y

def draw_board():
    board_rect = pygame.Rect(
        BOARD_MARGIN_X - 18,
        BOARD_MARGIN_Y - 18,
        COLS * TILE_W + 36,
        ROWS * TILE_H + ROW_GAP * (ROWS - 1) + 36
    )
    pygame.draw.rect(screen, BOARD, board_rect, border_radius=18)

    for i in range(TILE_COUNT):
        cx, cy = tile_pos(i)
        rect = pygame.Rect(cx - TILE_W//2, cy - TILE_H//2, TILE_W, TILE_H)
        pygame.draw.rect(screen, GRID, rect, width=2, border_radius=12)

        if i in EVENTS:
            kind, val = EVENTS[i]
            if kind == "plus":
                color, mark = PLUS, f"+{val}"
            elif kind == "minus":
                color, mark = MINUS, f"-{val}"
            elif kind == "back":
                color, mark = BACK, "↩"
            elif kind == "warp":
                color, mark = WARP, "W"
            elif kind == "extra":
                color, mark = EXTRA, "↻"
            else:
                color, mark = (230, 230, 230), "?"

            pygame.draw.circle(screen, color, (cx, cy), 12)
            txt = SMALL.render(mark, True, TEXT)
            screen.blit(txt, txt.get_rect(center=(cx, cy - 20)))

    gx, gy = tile_pos(GOAL_INDEX)
    pygame.draw.circle(screen, GOAL, (gx, gy), 18)
    gtxt = SMALL.render("GOAL", True, TEXT)
    screen.blit(gtxt, gtxt.get_rect(center=(gx, gy - 28)))

def draw_player(px, py):
    pygame.draw.circle(screen, PLAYER, (int(px), int(py)), 14)
    pygame.draw.circle(screen, (255, 255, 255), (int(px)-4, int(py)-4), 3)

def roll_dice_once():
    return random.randint(1, 6)

# -----------------------------
# ゲーム状態
# -----------------------------
class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.index = 0
        self.px, self.py = tile_pos(self.index)
        self.moving = False
        self.move_waypoints = []
        self.move_dir = 0
        self.dice_value = 0
        self.message = "スペースでサイコロ"
        self.finished = False
        self.apply_delay = 0.0
        self.apply_next = None
        self.rolling = False
        self.roll_anim_time = 0.0
        self.roll_face = 0

    # --- ダイス演出 ---
    def start_roll_animation(self):
        if self.finished or self.moving or self.apply_delay > 0 or self.rolling:
            return
        self.rolling = True
        self.roll_anim_time = 0.6
        self.roll_face = 0
        self.message = "サイコロを振っています…"

    def update_roll_animation(self, dt):
        if not self.rolling:
            return
        self.roll_anim_time -= dt
        if self.roll_anim_time > 0:
            if int(self.roll_anim_time * 1000) % 80 < 40:
                self.roll_face = roll_dice_once()
        else:
            self.rolling = False
            self.dice_value = roll_dice_once()
            self.message = f"出目: {self.dice_value}"
            self.start_move_forward(self.dice_value)

    # --- 移動 ---
    def start_move_forward(self, steps):
        if steps <= 0:
            self.after_landing()
            return
        steps = min(steps, GOAL_INDEX - self.index)
        if steps == 0:
            self.after_landing()
            return
        self.move_waypoints = [tile_pos(i) for i in range(self.index + 1, self.index + steps + 1)]
        self.move_dir = +1
        self.moving = True

    def start_move_back(self, steps):
        if steps <= 0:
            self.after_landing()
            return
        steps = min(steps, self.index)
        if steps == 0:
            self.after_landing()
            return
        self.move_waypoints = [tile_pos(i) for i in range(self.index - 1, self.index - steps - 1, -1)]
        self.move_dir = -1
        self.moving = True

    def update_move(self, dt):
        if not self.moving or not self.move_waypoints:
            return
        tx, ty = self.move_waypoints[0]
        dx, dy = tx - self.px, ty - self.py
        dist = math.hypot(dx, dy)
        speed = min(420, dist * 10)  # 減速して止まる
        if dist < 0.5:
            self.px, self.py = tx, ty
            self.move_waypoints.pop(0)
            self.index += self.move_dir
            if not self.move_waypoints:
                self.moving = False
                self.after_landing()
        else:
            self.px += dx / dist * speed * dt
            self.py += dy / dist * speed * dt

    # --- 着地後 ---
    def after_landing(self):
        if self.index == GOAL_INDEX:
            self.finished = True
            self.message = "ゴール！おめでとう  Rでリスタート"
            return

        if self.index in EVENTS:
            kind, val = EVENTS[self.index]
            if kind == "plus":
                self.message = f"イベント: {val}マス進む"
                self.apply_next = ("plus", val)
            elif kind == "minus":
                self.message = f"イベント: {val}マス戻る"
                self.apply_next = ("minus", val)
            elif kind == "back":
                self.message = "イベント: スタートに戻る"
                self.apply_next = ("back", 0)
            elif kind == "warp":
                self.message = f"イベント: {val}へワープ"
                self.apply_next = ("warp", val)
            elif kind == "extra":
                self.message = "イベント: もう一回！"
                self.apply_next = ("extra", val)
            self.apply_delay = 0.45
        else:
            self.message = "スペースでサイコロ"

    def apply_event_now(self):
        if not self.apply_next:
            return
        kind, val = self.apply_next
        self.apply_next = None
        if kind == "plus":
            self.start_move_forward(val)
        elif kind == "minus":
            self.start_move_back(val)
        elif kind == "back":
            self.index = 0
            self.px, self.py = tile_pos(self.index)
            self.message = "スペースでサイコロ"
        elif kind == "warp":
            self.index = max(0, min(GOAL_INDEX, val))
            self.px, self.py = tile_pos(self.index)
            self.after_landing()
        elif kind == "extra":
            self.start_roll_animation()

    def update(self, dt):
        self.update_roll_animation(dt)
        self.update_move(dt)
        if self.apply_delay > 0:
            self.apply_delay -= dt
            if self.apply_delay <= 0:
                self.apply_event_now()

    def on_space(self):
        if self.finished or self.moving or self.apply_delay > 0 or self.rolling:
            return
        self.start_roll_animation()

    def on_reset(self):
        self.reset()

# -----------------------------
# 描画
# -----------------------------
def draw_ui(game: Game):
    title = BIG.render("すごろく", True, TEXT)
    screen.blit(title, title.get_rect(center=(WIDTH//2, 36)))

    dice_rect = pygame.Rect(WIDTH - 120, HEIGHT - 100, 90, 56)
    pygame.draw.rect(screen, (255, 255, 255), dice_rect, border_radius=12)
    pygame.draw.rect(screen, GRID, dice_rect, 2, border_radius=12)
    label = SMALL.render("DICE", True, TEXT)
    screen.blit(label, label.get_rect(center=(dice_rect.centerx, dice_rect.top + 14)))

    face = game.roll_face if game.rolling else (game.dice_value if game.dice_value else 0)
    face_str = "-" if face == 0 else str(face)
    val = BIG.render(face_str, True, TEXT)
    screen.blit(val, val.get_rect(center=(dice_rect.centerx, dice_rect.centery + 8)))

    msg = FONT.render(game.message, True, TEXT)
    screen.blit(msg, msg.get_rect(center=(WIDTH//2, HEIGHT - 40)))

    hint = SMALL.render("Space: サイコロ / R: リスタート", True, TEXT)
    screen.blit(hint, hint.get_rect(center=(WIDTH//2, HEIGHT - 20)))

# -----------------------------
# メインループ
# -----------------------------
def main():
    game = Game()
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    game.on_space()
                elif event.key == pygame.K_r:
                    game.on_reset()

        game.update(dt)
        screen.fill(BG)
        draw_board()
        draw_player(game.px, game.py)
        draw_ui(game)
        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
