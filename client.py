from pygame import *
import socket
import json
import math
import array
from threading import Thread


WIDTH, HEIGHT = 800, 600
mixer.pre_init(22050, -16, 1, 512)
init()
screen = display.set_mode((WIDTH, HEIGHT))
clock = time.Clock()
display.set_caption("NEON PONG")

# --- КОЛЬОРИ ---
BG_TOP = (5, 8, 25)
BG_BOTTOM = (15, 20, 55)
BLUE = (0, 220, 255)
PURPLE = (190, 70, 255)
WHITE = (240, 245, 255)
GOLD = (255, 210, 80)
GRID = (25, 40, 75)


settings = {
    "sfx": True,
    "music": True,
    "controls": "WS",
    "difficulty": "СЕРЕДНЯ"
}


def make_tone(freq, duration, volume=0.25, wave="sine"):
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    buf = array.array("h")
    for i in range(n_samples):
        t = i / sample_rate
        env = max(0.0, 1.0 - (i / n_samples))  # Плавне затухання
        val = math.sin(2 * math.pi * freq * t)
        if wave == "square":
            val = 1.0 if val >= 0 else -1.0
        buf.append(int(val * 32767 * volume * env))
    return mixer.Sound(buffer=buf)


def make_music_loop():
    sample_rate = 22050
    # Простий синтвейв-бас (ноти в Гц)
    notes = [110.0, 110.0, 130.81, 146.83, 98.0, 98.0, 130.81, 123.47]
    step_dur = 0.25
    buf = array.array("h")
    for freq in notes:
        n_samples = int(sample_rate * step_dur)
        for i in range(n_samples):
            t = i / sample_rate
            env = 0.4 + 0.6 * max(0.0, 1.0 - (i / n_samples))
            s1 = math.sin(2 * math.pi * freq * t)
            s2 = 0.3 * math.sin(2 * math.pi * (freq * 2) * t)
            buf.append(int((s1 + s2) * 32767 * 0.08 * env))
    return mixer.Sound(buffer=buf)


snd_hit = make_tone(520, 0.08, 0.3, "square")
snd_wall = make_tone(300, 0.06, 0.2, "sine")
snd_score = make_tone(740, 0.25, 0.35, "sine")
snd_win = make_tone(880, 0.4, 0.35, "sine")
snd_click = make_tone(620, 0.05, 0.2, "sine")
bg_music = make_music_loop()
music_channel = mixer.Channel(0)


def update_music():
    if settings["music"]:
        if not music_channel.get_busy():
            music_channel.play(bg_music, loops=-1)
    else:
        music_channel.stop()


def play_sfx(snd):
    if settings["sfx"]:
        snd.play()


def draw_background():
    for y in range(HEIGHT):
        t = y / HEIGHT
        color_bg = (
            int(BG_TOP[0] * (1 - t) + BG_BOTTOM[0] * t),
            int(BG_TOP[1] * (1 - t) + BG_BOTTOM[1] * t),
            int(BG_TOP[2] * (1 - t) + BG_BOTTOM[2] * t)
        )
        draw.line(screen, color_bg, (0, y), (WIDTH, y))


    for x in range(0, WIDTH, 50):
        draw.line(screen, GRID, (x, 0), (x, HEIGHT), 1)

    for y in range(0, HEIGHT, 50):
        draw.line(screen, GRID, (0, y), (WIDTH, y), 1)


    for i in range(35):
        x = (i * 137 + 43) % WIDTH
        y = (i * 83 + 29) % HEIGHT
        draw.circle(screen, (75, 100, 160), (x, y), 1)


    for y in range(0, HEIGHT, 25):
        draw.line(screen, (60, 75, 125),
                  (WIDTH // 2, y), (WIDTH // 2, y + 12), 2)


def draw_paddle(x, y, color):
    # Зовнішнє світіння
    glow = Surface((36, 116), SRCALPHA)
    draw.rect(glow, (*color, 35), (0, 0, 36, 116), border_radius=14)
    screen.blit(glow, (x - 8, y - 8))

    # Основна платформа
    draw.rect(screen, color, (x, y, 20, 100), border_radius=9)


    inner = tuple(max(0, c - 110) for c in color)
    draw.rect(screen, inner, (x + 4, y + 4, 12, 92), border_radius=6)

    # Світлова смуга
    draw.rect(screen, WHITE, (x + 8, y + 12, 4, 76), border_radius=3)


def draw_button(rect_obj, text, color, mouse_pos):
    hovered = rect_obj.collidepoint(mouse_pos)
    bg_color = (25, 35, 75) if hovered else (12, 18, 45)
    border_color = WHITE if hovered else color

    draw.rect(screen, bg_color, rect_obj, border_radius=12)
    draw.rect(screen, border_color, rect_obj, 2, border_radius=12)

    txt = font_small.render(text, True, WHITE if hovered else color)
    screen.blit(txt, txt.get_rect(center=rect_obj.center))
    return hovered



def connect_to_server():
    while True:
        for e in event.get():
            if e.type == QUIT:
                quit()
                raise SystemExit
        try:
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.connect(('localhost', 8080))
            buffer = ""
            state = {}
            my_id = int(client_socket.recv(24).decode())
            return my_id, state, buffer, client_socket
        except OSError:
            draw_background()
            wait_srv = font_small.render("ПІДКЛЮЧЕННЯ ДО СЕРВЕРА...", True, BLUE)
            screen.blit(wait_srv, wait_srv.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
            display.update()
            time.wait(300)


def receive():
    global buffer, game_state, game_over
    while not game_over:
        try:
            data = client.recv(1024).decode()
            if not data:
                break

            buffer += data
            while "\n" in buffer:
                packet, buffer = buffer.split("\n", 1)
                if packet.strip():
                    game_state = json.loads(packet)

        except (OSError, json.JSONDecodeError):
            game_state["winner"] = -1
            break


# --- ШРИФТИ ---
font_win = font.SysFont("arial", 52, bold=True)
font_main = font.SysFont("arial", 34, bold=True)
font_small = font.SysFont("arial", 22, bold=True)


screen_mode = "MENU"  # "MENU", "SETTINGS", "GAME"
prev_mode = "MENU"

btn_play = Rect(WIDTH // 2 - 140, 240, 280, 50)
btn_settings = Rect(WIDTH // 2 - 140, 310, 280, 50)
btn_exit = Rect(WIDTH // 2 - 140, 380, 280, 50)

btn_sfx = Rect(WIDTH // 2 - 160, 210, 320, 48)
btn_music = Rect(WIDTH // 2 - 160, 275, 320, 48)
btn_ctrl = Rect(WIDTH // 2 - 160, 340, 320, 48)
btn_difficulty = Rect(WIDTH // 2 - 160, 405, 320, 48)
btn_back = Rect(WIDTH // 2 - 140, 475, 280, 48)

update_music()

while screen_mode != "GAME":
    mouse_pos = mouse.get_pos()
    for e in event.get():
        if e.type == QUIT:
            quit()
            raise SystemExit
        if e.type == MOUSEBUTTONDOWN and e.button == 1:
            if screen_mode == "MENU":
                if btn_play.collidepoint(mouse_pos):
                    play_sfx(snd_click)
                    screen_mode = "GAME"
                elif btn_settings.collidepoint(mouse_pos):
                    play_sfx(snd_click)
                    screen_mode = "SETTINGS"
                elif btn_exit.collidepoint(mouse_pos):
                    quit()
                    raise SystemExit
            elif screen_mode == "SETTINGS":
                if btn_sfx.collidepoint(mouse_pos):
                    settings["sfx"] = not settings["sfx"]
                    play_sfx(snd_click)
                elif btn_music.collidepoint(mouse_pos):
                    settings["music"] = not settings["music"]
                    update_music()
                    play_sfx(snd_click)
                elif btn_ctrl.collidepoint(mouse_pos):
                    settings["controls"] = "ARROWS" if settings["controls"] == "WS" else "WS"
                    play_sfx(snd_click)
                elif btn_difficulty.collidepoint(mouse_pos):
                    levels = ["ЛЕГКА", "СЕРЕДНЯ", "СКЛАДНА"]
                    settings["difficulty"] = levels[(levels.index(settings["difficulty"]) + 1) % len(levels)]
                    play_sfx(snd_click)
                elif btn_back.collidepoint(mouse_pos):
                    play_sfx(snd_click)
                    screen_mode = "MENU"

    draw_background()
    title = font_win.render("NEON PONG", True, BLUE)
    screen.blit(title, title.get_rect(center=(WIDTH // 2, 130)))

    if screen_mode == "MENU":
        draw_button(btn_play, "ГРАТИ", BLUE, mouse_pos)
        draw_button(btn_settings, "НАЛАШТУВАННЯ", PURPLE, mouse_pos)
        draw_button(btn_exit, "ВИХІД", WHITE, mouse_pos)
    elif screen_mode == "SETTINGS":
        sfx_label = f"ЗВУКИ: {'УВІМК' if settings['sfx'] else 'ВИМК'}"
        mus_label = f"МУЗИКА: {'УВІМК' if settings['music'] else 'ВИМК'}"
        ctrl_label = f"КЕРУВАННЯ: {'W / S' if settings['controls'] == 'WS' else 'СТРІЛКИ'}"
        draw_button(btn_sfx, sfx_label, BLUE, mouse_pos)
        draw_button(btn_music, mus_label, PURPLE, mouse_pos)
        draw_button(btn_ctrl, ctrl_label, GOLD, mouse_pos)
        draw_button(btn_difficulty, f"СКЛАДНІСТЬ: {settings['difficulty']}", PURPLE, mouse_pos)
        draw_button(btn_back, "НАЗАД", WHITE, mouse_pos)

    display.update()
    clock.tick(60)


game_over = False
you_winner = None
in_game_settings = False


prev_scores = [0, 0]
prev_countdown = 0
last_hit_time = 0
last_wall_time = 0
next_input_time = 0

my_id, game_state, buffer, client = connect_to_server()
Thread(target=receive, daemon=True).start()

while True:
    mouse_pos = mouse.get_pos()
    for e in event.get():
        if e.type == QUIT:
            game_over = True
            client.close()
            quit()
            raise SystemExit
        if e.type == KEYDOWN and e.key == K_ESCAPE:
            in_game_settings = not in_game_settings
            play_sfx(snd_click)
        if in_game_settings and e.type == MOUSEBUTTONDOWN and e.button == 1:
            if btn_sfx.collidepoint(mouse_pos):
                settings["sfx"] = not settings["sfx"]
                play_sfx(snd_click)
            elif btn_music.collidepoint(mouse_pos):
                settings["music"] = not settings["music"]
                update_music()
                play_sfx(snd_click)
            elif btn_ctrl.collidepoint(mouse_pos):
                settings["controls"] = "ARROWS" if settings["controls"] == "WS" else "WS"
                play_sfx(snd_click)
            elif btn_difficulty.collidepoint(mouse_pos):
                levels = ["ЛЕГКА", "СЕРЕДНЯ", "СКЛАДНА"]
                settings["difficulty"] = levels[(levels.index(settings["difficulty"]) + 1) % len(levels)]
                play_sfx(snd_click)
            elif btn_back.collidepoint(mouse_pos):
                play_sfx(snd_click)
                in_game_settings = False

    draw_background()

    if "countdown" in game_state and game_state["countdown"] > 0:
        if game_state["countdown"] != prev_countdown:
            play_sfx(snd_wall)
            prev_countdown = game_state["countdown"]

        countdown_text = font_win.render(
            str(game_state["countdown"]), True, WHITE
        )
        screen.blit(
            countdown_text,
            countdown_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        )
        display.update()
        clock.tick(60)
        continue
    else:
        prev_countdown = 0

    if "winner" in game_state and game_state["winner"] is not None:
        if you_winner is None:
            you_winner = game_state["winner"] == my_id
            play_sfx(snd_win if you_winner else snd_score)

        if you_winner:
            result_text = "ТИ ПЕРЕМІГ!"
            result_color = GOLD
        else:
            result_text = "НАСТУПНОГО РАЗУ!"
            result_color = PURPLE

        win_text = font_win.render(result_text, True, result_color)
        screen.blit(
            win_text,
            win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40))
        )

        restart_text = font_small.render("K - РЕСТАРТ", True, WHITE)
        screen.blit(
            restart_text,
            restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 60))
        )

        display.update()
        clock.tick(60)
        continue

    if game_state:
        paddles = game_state['paddles']
        draw_paddle(20, int(paddles['0']), BLUE)
        draw_paddle(WIDTH - 40, int(paddles['1']), PURPLE)

        ball_x = int(game_state['ball']['x'])
        ball_y = int(game_state['ball']['y'])
        draw.circle(screen, BLUE, (ball_x, ball_y), 15)
        draw.circle(screen, WHITE, (ball_x, ball_y), 9)


        now = time.get_ticks()
        if (ball_x <= 55 or ball_x >= WIDTH - 55) and now - last_hit_time > 250:
            play_sfx(snd_hit)
            last_hit_time = now
        if (ball_y <= 20 or ball_y >= HEIGHT - 20) and now - last_wall_time > 200:
            play_sfx(snd_wall)
            last_wall_time = now

        scores = game_state['scores']
        if scores != prev_scores:
            play_sfx(snd_score)
            prev_scores = list(scores)

        score_text = font_main.render(
            f"{scores[0]} : {scores[1]}",
            True, WHITE
        )
        screen.blit(
            score_text,
            score_text.get_rect(center=(WIDTH // 2, 35))
        )

        hint_text = font.SysFont("arial", 15).render("ESC - НАЛАШТУВАННЯ", True, (120, 140, 190))
        screen.blit(hint_text, (15, HEIGHT - 25))
    else:
        waiting_text = font_main.render(
            "ОЧІКУВАННЯ ГРАВЦІВ...", True, BLUE
        )
        screen.blit(
            waiting_text,
            waiting_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        )


    if in_game_settings:
        overlay = Surface((WIDTH, HEIGHT), SRCALPHA)
        overlay.fill((5, 8, 25, 200))
        screen.blit(overlay, (0, 0))

        pause_title = font_main.render("НАЛАШТУВАННЯ", True, WHITE)
        screen.blit(pause_title, pause_title.get_rect(center=(WIDTH // 2, 150)))

        sfx_label = f"ЗВУКИ: {'УВІМК' if settings['sfx'] else 'ВИМК'}"
        mus_label = f"МУЗИКА: {'УВІМК' if settings['music'] else 'ВИМК'}"
        ctrl_label = f"КЕРУВАННЯ: {'W / S' if settings['controls'] == 'WS' else 'СТРІЛКИ'}"
        draw_button(btn_sfx, sfx_label, BLUE, mouse_pos)
        draw_button(btn_music, mus_label, PURPLE, mouse_pos)
        draw_button(btn_ctrl, ctrl_label, GOLD, mouse_pos)
        draw_button(btn_difficulty, f"СКЛАДНІСТЬ: {settings['difficulty']}", PURPLE, mouse_pos)
        draw_button(btn_back, "ПРОДОВЖИТИ", WHITE, mouse_pos)

    display.update()
    clock.tick(60)

    if not in_game_settings:
        keys = key.get_pressed()
        up_pressed = keys[K_w] if settings["controls"] == "WS" else keys[K_UP]
        down_pressed = keys[K_s] if settings["controls"] == "WS" else keys[K_DOWN]
        try:
            now = time.get_ticks()
            input_delay = {"ЛЕГКА": 0, "СЕРЕДНЯ": 25, "СКЛАДНА": 55}[settings["difficulty"]]
            if now >= next_input_time:
                if up_pressed:
                    client.sendall(b"UP")
                    next_input_time = now + input_delay
                elif down_pressed:
                    client.sendall(b"DOWN")
                    next_input_time = now + input_delay
        except OSError:
            game_state["winner"] = -1